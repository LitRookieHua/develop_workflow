"""DEM 阶段 3（report dem-run）：执行 01_dem_items.yaml 并输出 HTML/Excel/Markdown 三格式报告。"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from can_driver import CanFrame
from isotp import IsoTpTransport
from recorder import Recorder
from security import UnlockError, perform_unlock
from uds import UdsClient, UdsResult

from .dem_cfg import (
    DEM_MODULE_LABELS,
    DEM_MODULE_ORDER,
    _build_j02_bdu_tiinfo,
    _build_j02_diagnose01,
    _check_event_bit,
    _ec_payload,
    _ec_payload_except,
    _parse_19_04_snapshot,
    _parse_19_06_extdata,
    _parse_19_dtcs,
    compute_expected_snapshot_fields,
    crc8_h1d,
    parse_hms,
    resolve_extdata_records,
    resolve_field_record,
    resolve_snapshot_did_spec,
    resolve_snapshot_dids,
)
from .renderer import render_reports
from .runner import _ECU_INFO_DIDS, _new_run_subdir


def _scenario_label(scenario: dict[str, Any]) -> str:
    name = scenario.get("name")
    if name:
        return str(name)
    return f"里程 {scenario.get('odo_km')} km / 引擎运行 {scenario.get('engine_on')}"


def _signal_values(msg_cfg: dict[str, Any], scenario: dict[str, Any]) -> dict[str, float]:
    h, m, s = parse_hms(scenario.get("engine_on", "0:0:0"))
    odo_km = float(scenario.get("odo_km", 0.0))
    vals: dict[str, float] = {}
    for sig in msg_cfg.get("signals") or []:
        name = str(sig["name"])
        role = str(sig.get("role", ""))
        if role == "odo":
            vals[name] = odo_km
        elif role == "eng_hour":
            vals[name] = float(h)
        elif role == "eng_minute":
            vals[name] = float(m)
        elif role == "eng_second":
            vals[name] = float(s)
        elif role == "amb_temp":
            vals[name] = float(scenario.get("amb_temp_c", 0.0))
        elif role == "speed":
            vals[name] = float(scenario.get("speed_kmh", 0.0))
        elif role in ("static", "odo_scale"):
            vals[name] = float(sig.get("value", sig.get("default", 0.0)))
        else:
            vals[name] = float(sig.get("default", 0.0))
    return vals


def _apply_crc8_h1d(frame: CanFrame, e2e_cfg: dict[str, Any], counters: dict[int, int]) -> CanFrame:
    cid = frame.can_id
    mask = int(e2e_cfg.get("counter_mask", 0x0F))
    shift = int(e2e_cfg.get("counter_shift", 0))
    cnt_mask = (mask >> shift) if shift else mask
    cnt = counters.get(cid, int(e2e_cfg.get("counter_start", 1))) & cnt_mask
    buf = bytearray(frame.data)
    off = int(e2e_cfg.get("counter_offset", 6))
    buf[off] = (buf[off] & (~mask & 0xFF)) | ((cnt << shift) & mask)
    crc_idx = int(e2e_cfg.get("crc_index", 7))
    data_off = int(e2e_cfg.get("data_offset", 0))
    data_len = e2e_cfg.get("data_length")
    window = buf if data_len is None else buf[data_off:data_off + int(data_len)]
    buf[crc_idx] = crc8_h1d(window, int(e2e_cfg.get("data_id", cid)),
                            init=int(e2e_cfg.get("init", 0x77)), crc_index=crc_idx - data_off)
    counters[cid] = (cnt + 1) & cnt_mask
    return CanFrame(
        can_id=frame.can_id, data=bytes(buf), is_fd=frame.is_fd,
        bitrate_switch=frame.bitrate_switch, is_extended=frame.is_extended,
    )


def _build_inject_frame(
    msg: dict[str, Any],
    scenario: dict[str, Any],
    counters: dict[int, int],
) -> CanFrame:
    """按单条 dem.snapshot_inject.messages 定义构造一帧激励（含可选 E2E，counter 递增）。"""
    import can_sim as generic

    sigs = []
    for s in msg.get("signals") or []:
        sigs.append(generic.CanSimSignal(
            name=str(s["name"]), label=str(s.get("label", s["name"])),
            start_bit=int(s["start_bit"]), length=int(s["length"]),
            byte_order=str(s.get("byte_order", "intel")),
            factor=float(s.get("factor", 1.0)), offset=float(s.get("offset", 0.0)),
            min_val=float(s.get("min", 0.0)), max_val=float(s.get("max", 0.0)),
            default=float(s.get("default", 0.0)),
        ))
    raw_id = msg["can_id"]
    can_id = int(raw_id, 0) if isinstance(raw_id, str) else int(raw_id)
    gmsg = generic.CanSimMessage(
        name=str(msg.get("name", f"inject_0x{can_id:X}")),
        can_id=can_id,
        length=int(msg.get("length", 8)),
        cycle_ms=int(msg.get("period_ms", 10)),
        is_fd=bool(msg.get("is_fd", True)),
        bitrate_switch=bool(msg.get("bitrate_switch", msg.get("is_fd", True))),
        is_extended=bool(msg.get("is_extended", can_id > 0x7FF)),
        signals=tuple(sigs),
    )
    frame = generic.build_frame(gmsg, _signal_values(msg, scenario))
    e2e = msg.get("e2e")
    if isinstance(e2e, dict) and str(e2e.get("type", "")).lower() == "crc8_h1d":
        frame = _apply_crc8_h1d(frame, e2e, counters)
    return frame


def _build_inject_frames(
    inject_spec: dict[str, Any],
    scenario: dict[str, Any],
    counters: dict[int, int],
) -> list[CanFrame]:
    """按 dem.snapshot_inject.messages 定义构造一轮快照激励帧（含可选 E2E）。"""
    return [_build_inject_frame(msg, scenario, counters)
            for msg in inject_spec.get("messages") or []]


def run_dem_report(
    report_dir: str | Path,
    cfg: dict[str, Any],
    driver: Any,
    sw_version: str | None = None,
    only_modules: set[str] | None = None,
) -> tuple[Path, dict[str, Any]]:
    """执行 <report_dir>/01_dem_items.yaml，落盘到 <report_dir>/runs/<时间戳>/ 并渲染三格式报告。"""
    base = Path(report_dir).resolve()
    items_path = base / "01_dem_items.yaml"
    if not items_path.is_file():
        raise FileNotFoundError(f"未找到 DEM 测试清单：{items_path}（请先运行 report dem-plan）")

    plan = yaml.safe_load(items_path.read_text(encoding="utf-8"))
    out = _new_run_subdir(base)

    diag = cfg["diagnostic"]
    timing = cfg["timing"]
    can_cfg = cfg["can"]
    levels = cfg["security_levels"]
    dem_cfg = cfg.get("dem") or {}
    snap_dids = resolve_snapshot_dids(cfg)
    snap_did_spec = resolve_snapshot_did_spec(cfg)
    ext_records = resolve_extdata_records(cfg)
    can_odo_id = int(dem_cfg.get("can_odo_id", 0x6B2))
    can_time_id = int(dem_cfg.get("can_time_id", 0x630))

    started_at = datetime.now()
    t0 = time.perf_counter()
    ecu_info: dict[str, str] = {}
    case_results: list[dict[str, Any]] = []
    seq_no = 0
    consecutive_timeouts = 0
    aborted_reason = ""

    class _EcuLostError(RuntimeError):
        pass

    def tx(uds: UdsClient, rec: Recorder, name: str, req_hex: str, timeout_ms: int = 500) -> UdsResult:
        nonlocal seq_no, consecutive_timeouts
        seq_no += 1
        rec.event(f"[{seq_no}] {name} TX: {req_hex}")
        res = uds.request(bytes.fromhex(req_hex), timeout_ms=timeout_ms)
        rx_s = res.response.hex().upper() if res.response else "(timeout)"
        rec.event(f"[{seq_no}] RX: {rx_s}")
        rec.step(seq_no, name, "physical", req_hex, res, "PASS" if res.ok else ("TIMEOUT" if res.timeout else "FAIL"))
        if res.timeout:
            consecutive_timeouts += 1
            if consecutive_timeouts >= 3:
                raise _EcuLostError(f"连续 {consecutive_timeouts} 步超时（最后一步：{name}），疑似 ECU 失联/挂死，已熔断中止")
        else:
            consecutive_timeouts = 0
        return res

    with Recorder(out) as rec:
        transport = IsoTpTransport(
            driver, tx_id=diag["request_id"], rx_id=diag["response_id"],
            is_fd=can_cfg["fd"], tap=rec.frame, log=rec.event,
        )
        transport.start()
        try:
            uds = UdsClient(transport, p2_ms=timing["p2_ms"], p2star_ms=timing["p2star_ms"], log=rec.event)
            rec.event(f"=== DEM Test Report Start: {plan['meta'].get('project', '')} ===")

            # 预检 + 读取 ECU 版本信息（含 0xF289 MCU 编译时间）
            if can_cfg["device"] != "mock":
                alive = False
                for _ in range(2):
                    r = uds.request(bytes.fromhex("1001"), timeout_ms=500)
                    if r.response is not None:
                        alive = True
                        break
                    time.sleep(0.2)
                if not alive:
                    raise RuntimeError("ECU 连通性预检失败（10 01 无响应）")
                for did_h, label in _ECU_INFO_DIDS.items():
                    vr = uds.request(bytes.fromhex(f"22{did_h}"), timeout_ms=300)
                    if vr.response is not None and vr.response.hex().upper().startswith(f"62{did_h}"):
                        raw_p = vr.response[3:]
                        txt = "".join(chr(b) if 32 <= b < 127 else "." for b in raw_p).rstrip("\x00 ")
                        ecu_info[f"0x{did_h} {label}"] = txt or raw_p.hex().upper()

            # 进入扩展会话 + develop 解锁（2A80/2A81/2A82 均要求扩展会话 + develop 解锁）
            tx(uds, rec, "进入扩展会话", "1003")
            if "develop" in levels:
                try:
                    perform_unlock(uds, levels["develop"], log=rec.event)
                except UnlockError as e:
                    raise RuntimeError(f"Develop 级安全解锁失败：{e}")

            # 若通过 --modules 跳过了 dem_debug_gate，自动开启 Debug Mode 并放开全部 EC
            if only_modules is not None and "dem_debug_gate" not in only_modules:
                tx(uds, rec, "[前置] 开启 Dem Debug Mode (2E 2A80 01)", "2E2A8001")
                tx(uds, rec, "[前置] 放开全部 EC (2E 2A82 全 01)", "2E2A82" + _ec_payload(1))
                tx(uds, rec, "[前置] 清空历史故障", "14FFFFFF")
                time.sleep(0.1)

            try:
                for it in plan.get("items", []):
                    cid = it["id"]
                    mod = it["module"]
                    kind = it["kind"]
                    p = it.get("params") or {}
                    c_t0 = time.perf_counter()

                    if aborted_reason:
                        case_results.append({
                            "id": cid, "module": mod, "category": it.get("category", "positive"), "title": it["title"],
                            "ref": it.get("ref", ""), "verdict": "SKIP",
                            "skip_reason": aborted_reason,
                            "elapsed_ms": 0.0, "summary_req": "", "summary_expect": "",
                            "summary_resp": "", "summary_nrc": "", "summary_decoded": "",
                            "summary_note": aborted_reason, "steps": [],
                        })
                        continue

                    if only_modules is not None and mod not in only_modules:
                        case_results.append({
                            "id": cid, "module": mod, "category": it.get("category", "positive"), "title": it["title"],
                            "ref": it.get("ref", ""), "verdict": "SKIP",
                            "skip_reason": "未在 --modules 过滤范围内",
                            "elapsed_ms": 0.0, "summary_req": "", "summary_expect": "",
                            "summary_resp": "", "summary_nrc": "", "summary_decoded": "",
                            "summary_note": "未在 --modules 过滤范围内", "steps": [],
                        })
                        continue

                    if not it.get("enabled", True):
                        case_results.append({
                            "id": cid, "module": mod, "category": it.get("category", "positive"), "title": it["title"],
                            "ref": it.get("ref", ""), "verdict": "SKIP",
                            "skip_reason": it.get("skip_reason", "已禁用"),
                            "elapsed_ms": 0.0, "summary_req": "", "summary_expect": "",
                            "summary_resp": "", "summary_nrc": "", "summary_decoded": "",
                            "summary_note": it.get("skip_reason", ""), "steps": [],
                        })
                        continue

                    verdict = "PASS"
                    note = ""
                    case_steps: list[dict[str, Any]] = []

                    def rec_step(req_hex: str, exp_hex: str, res: UdsResult, is_check: bool = True):
                        rx = res.response.hex().upper() if res.response else "(timeout)"
                        case_steps.append({
                            "request": req_hex,
                            "expect": exp_hex,
                            "response": rx,
                            "is_check": is_check,
                        })

                    try:
                        if kind == "debug_mode_gate":
                            tx(uds, rec, "确保 2A80=00", "2E2A8000")
                            r1 = tx(uds, rec, "2A80=00 发 31 01 2A81 -> NRC 0x22", "31012A81000101")
                            rec_step("31012A81000101", "7F3122", r1)
                            ec_on = "2E2A82" + _ec_payload(1)
                            r2 = tx(uds, rec, "2A80=00 发 2E 2A82 -> NRC 0x22", ec_on)
                            rec_step(ec_on, "7F2E22", r2)
                            s1 = r1.response.hex().upper() if r1.response else "(timeout)"
                            s2 = r2.response.hex().upper() if r2.response else "(timeout)"
                            if not (s1.startswith("7F3122") and s2.startswith("7F2E22")):
                                verdict = "FAIL"
                                note = f"期望 7F3122 & 7F2E22，实际 {s1} / {s2}"
                            else:
                                note = "2A80=00 时已正确拦截 2A81/2A82 (NRC 0x22)"

                        elif kind == "debug_mode_enable":
                            r1 = tx(uds, rec, "开启 Dem Debug Mode (2E 2A80 01)", "2E2A8001")
                            rec_step("2E2A8001", "6E2A80", r1)
                            r2 = tx(uds, rec, "回读 22 2A80 确认 01", "222A80")
                            rec_step("222A80", "622A8001", r2)
                            ec_on = "2E2A82" + _ec_payload(1)
                            r3 = tx(uds, rec, "放开全部 EC (2E 2A82 全 01)", ec_on)
                            rec_step(ec_on, "6E2A82", r3)
                            r4 = tx(uds, rec, "清空历史故障 14 FF FF FF", "14FFFFFF")
                            rec_step("14FFFFFF", "54", r4)
                            time.sleep(0.15)
                            s2 = r2.response.hex().upper() if r2.response else "(timeout)"
                            if not (r1.ok and s2 == "622A8001" and r3.ok):
                                verdict = "FAIL"
                                note = f"开启失败: 2A80={s2}"
                            else:
                                note = "Dem Debug Mode 已开启并放开全部 Enable Condition"

                        elif kind == "static_19_0a":
                            r = tx(uds, rec, "读取支持 DTC 列表 19 0A", "190A", timeout_ms=1000)
                            rec_step("190A", f"590AFF ({len(p['expected_dtcs'])} DTCs)", r)
                            actual_dtcs = set(_parse_19_dtcs(r.response).keys())
                            exp_dtcs = set(p["expected_dtcs"])
                            missing = sorted(exp_dtcs - actual_dtcs)
                            extra = sorted(actual_dtcs - exp_dtcs)
                            if missing or extra:
                                verdict = "FAIL"
                                note = f"缺失 {missing[:5]}({len(missing)}) / 多余 {extra[:5]}({len(extra)})"
                            else:
                                note = f"全部 {len(exp_dtcs)} 个 DTC 与 dtc_map.yaml 100% 一致"

                        elif kind == "debounce_counter":
                            ev_id = int(p["event_id"])
                            dtc_code = p["dtc_code"]
                            deb_max = int(p["deb_max"])
                            req_pre = f"31012A81{ev_id:04X}03"
                            req_p = f"31012A81{ev_id:04X}00"
                            tx(uds, rec, f"清故障前准备 ({dtc_code})", "14FFFFFF")
                            time.sleep(0.05)
                            pre_ok = True
                            for idx in range(deb_max - 1):
                                r_pre_i = tx(uds, rec, f"PREFAILED {idx + 1}/{deb_max - 1}", req_pre)
                                rec_step(req_pre, "71012A81", r_pre_i)
                                pre_ok = pre_ok and r_pre_i.ok
                                time.sleep(0.02)
                            r_mid = tx(uds, rec, f"第 {deb_max - 1} 次后查 19 02 09 确认未置位", "190209")
                            rec_step("190209", "590209 (无DTC)", r_mid)
                            not_set_early = dtc_code not in _parse_19_dtcs(r_mid.response)

                            r_hit = tx(uds, rec, f"第 {deb_max} 次 PREFAILED 触发阈值", req_pre)
                            rec_step(req_pre, "71012A81", r_hit)
                            time.sleep(0.08)
                            r_after = tx(uds, rec, f"第 {deb_max} 次后查 19 02 09 确认精准置位", "190209")
                            rec_step("190209", f"590209{dtc_code} (bit0=1)", r_after)
                            st_hit = _parse_19_dtcs(r_after.response).get(dtc_code)
                            set_on_thr = st_hit is not None and (st_hit & 0x01) != 0

                            tx(uds, rec, "恢复 PASSED", req_p)
                            tx(uds, rec, "清故障", "14FFFFFF")
                            if not (pre_ok and r_hit.ok and not_set_early and set_on_thr):
                                verdict = "FAIL"
                                note = f"去抖边界异常 (thr={deb_max}, early_clear={not_set_early}, hit_st={f'0x{st_hit:02X}' if st_hit is not None else 'NONE'})"
                            else:
                                note = f"Counter 去抖阈值={deb_max} 边界精准 ({deb_max - 1}次未置位, 第{deb_max}次置位 0x{st_hit:02X})"

                        elif kind == "dtc_inject_cycle":
                            ev_id = int(p["event_id"])
                            dtc_code = p["dtc_code"]
                            tx(uds, rec, f"清故障前准备 ({dtc_code})", "14FFFFFF")
                            time.sleep(0.05)
                            req_f = f"31012A81{ev_id:04X}01"
                            r_fail = tx(uds, rec, f"注入 Event {ev_id} FAILED", req_f)
                            rec_step(req_f, "71012A81", r_fail)
                            time.sleep(0.08)
                            r_19_f = tx(uds, rec, f"查 19 02 09 确认 0x{dtc_code} 置位", "190209")
                            rec_step("190209", f"590209{dtc_code} (bit0=1)", r_19_f)
                            dtcs_f = _parse_19_dtcs(r_19_f.response)
                            st_f = dtcs_f.get(dtc_code)

                            req_p = f"31012A81{ev_id:04X}00"
                            r_pass = tx(uds, rec, f"注入 Event {ev_id} PASSED", req_p)
                            rec_step(req_p, "71012A81", r_pass)
                            time.sleep(0.08)
                            r_19_p = tx(uds, rec, f"查 19 02 09 确认 0x{dtc_code} 恢复", "190209")
                            rec_step("190209", f"590209{dtc_code} (bit0=0)", r_19_p)
                            dtcs_p = _parse_19_dtcs(r_19_p.response)
                            st_p = dtcs_p.get(dtc_code)

                            r_clr = tx(uds, rec, f"清除 0x{dtc_code}", "14FFFFFF")
                            rec_step("14FFFFFF", "54", r_clr)
                            time.sleep(0.05)
                            r_19_c = tx(uds, rec, "查 19 02 09 确认已清除", "190209")
                            rec_step("190209", "590209", r_19_c)
                            dtcs_c = _parse_19_dtcs(r_19_c.response)

                            ok_f = st_f is not None and (st_f & 0x01) != 0
                            ok_p = st_p is not None and (st_p & 0x01) == 0
                            ok_c = dtc_code not in dtcs_c
                            st_summary = (f"F:{f'0x{st_f:02X}' if st_f is not None else 'NONE'} / "
                                          f"P:{f'0x{st_p:02X}' if st_p is not None else 'NONE'} / "
                                          f"C:{'NONE' if ok_c else 'REMAIN'}")
                            if not (r_fail.ok and r_pass.ok and ok_f and ok_p and ok_c):
                                verdict = "FAIL"
                                note = f"状态异常: {st_summary}"
                            else:
                                note = f"置位/恢复/清除闭环通过 ({st_summary})"

                        elif kind == "snapshot_19_04":
                            ev_id, dtc_code = int(p["event_id"]), p["dtc_code"]
                            req_f = f"31012A81{ev_id:04X}01"
                            req_p = f"31012A81{ev_id:04X}00"
                            req_s4 = f"1904{dtc_code}FF"
                            inject_spec = dem_cfg.get("snapshot_inject") or {}

                            if inject_spec.get("scenarios") and inject_spec.get("messages"):
                                scenarios = inject_spec["scenarios"]
                                repeat = max(1, int(inject_spec.get("repeat", 4)))
                                gap_ms = max(1, int(inject_spec.get("gap_ms", 40)))
                                counters: dict[int, int] = {}
                                observations: list[tuple[dict[str, Any], bool, dict[str, str], dict[str, list[tuple[int, str, str]]]]] = []
                                for idx, scen in enumerate(scenarios, start=1):
                                    if idx > 1:
                                        tx(uds, rec, f"场景{idx - 1}恢复 PASSED", req_p)
                                    tx(uds, rec, f"场景{idx}清故障", "14FFFFFF")
                                    time.sleep(0.05)
                                    for _ in range(repeat):
                                        for fr in _build_inject_frames(inject_spec, scen, counters):
                                            driver.send(fr)
                                            rec.frame(fr, "TX")
                                        time.sleep(gap_ms / 1000.0)
                                    r_f = tx(uds, rec, f"[场景{idx}] 注入 Event {ev_id} FAILED", req_f)
                                    rec_step(req_f, "71012A81", r_f)
                                    time.sleep(0.1)
                                    r_s = tx(uds, rec, f"[场景{idx}] 读快照 19 04 {dtc_code} FF", req_s4)
                                    dids = _parse_19_04_snapshot(r_s.response, snap_did_spec)["dids"]
                                    exp_fields = compute_expected_snapshot_fields(snap_dids, scen)
                                    rec_step(req_s4, f"5904{dtc_code} ({_scenario_label(scen)})", r_s)
                                    observations.append((scen, r_s.ok, dids, exp_fields))
                                tx(uds, rec, "恢复 PASSED", req_p)
                                tx(uds, rec, "清故障", "14FFFFFF")

                                failures: list[str] = []
                                summary: list[str] = []
                                for scen, rok, dids, exp_fields in observations:
                                    label = _scenario_label(scen)
                                    if not rok:
                                        failures.append(f"{label}: 19 04 无响应")
                                    missing = [d for d in snap_dids if d not in dids]
                                    if missing:
                                        failures.append(f"{label}: 缺 DID {missing}")
                                    for did, checks in exp_fields.items():
                                        val = dids.get(did, "")
                                        for off, exp_hex, role in checks:
                                            act = val[off * 2:off * 2 + len(exp_hex)]
                                            if act != exp_hex:
                                                failures.append(f"{label}: {did}.{role}={act or 'NA'}(期望 {exp_hex})")
                                    summary.append(label + " → " + ", ".join(f"{d}={dids.get(d, 'NA')}" for d in snap_dids))
                                if failures:
                                    verdict = "FAIL"
                                    note = "快照字段不匹配: " + "; ".join(failures)
                                else:
                                    note = "双场景快照字段精准匹配: " + " | ".join(summary)
                            else:
                                # 旧 J02 专用激励路径（配置未提供 dem.snapshot_inject 时）

                                def _inject_snap_can(km_val: int, dt_tuple: tuple[int, int, int, int, int, int]) -> tuple[str, str]:
                                    f_odo, exp_odo = _build_j02_diagnose01(km_val)
                                    f_ti, exp_ti = _build_j02_bdu_tiinfo(*dt_tuple)
                                    for _ in range(3):
                                        fr1 = CanFrame(can_id=can_odo_id, data=f_odo, is_fd=can_cfg["fd"], bitrate_switch=can_cfg["fd"])
                                        fr2 = CanFrame(can_id=can_time_id, data=f_ti, is_fd=can_cfg["fd"], bitrate_switch=can_cfg["fd"])
                                        driver.send(fr1)
                                        driver.send(fr2)
                                        rec.frame(fr1, "TX")
                                        rec.frame(fr2, "TX")
                                        time.sleep(0.03)
                                    return exp_odo, exp_ti

                                # 场景 1：模拟快照数据 1 (里程=74565 km, 时间=2026-12-03 10:20:30)
                                tx(uds, rec, "场景1清故障", "14FFFFFF")
                                time.sleep(0.05)
                                exp_odo1, exp_ti1 = _inject_snap_can(0x012345, (2026, 12, 3, 10, 20, 30))
                                r_f1 = tx(uds, rec, f"[场景1] 注入 Event {ev_id} FAILED", req_f)
                                rec_step(req_f, "71012A81 (场景1造故障)", r_f1)
                                time.sleep(0.1)
                                r1 = tx(uds, rec, f"[场景1] 读快照 19 04 {dtc_code} FF", req_s4)
                                rec_step(req_s4, f"5904{dtc_code} (2B52={exp_odo1},2B53={exp_ti1})", r1)
                                dids1 = _parse_19_04_snapshot(r1.response, snap_did_spec)["dids"]

                                # 场景 2：清故障后模拟快照数据 2 (里程=344865 km, 时间=2027-06-15 14:35:45)
                                tx(uds, rec, "恢复 PASSED", req_p)
                                tx(uds, rec, "场景2清故障", "14FFFFFF")
                                time.sleep(0.05)
                                exp_odo2, exp_ti2 = _inject_snap_can(0x054321, (2027, 6, 15, 14, 35, 45))
                                r_f2 = tx(uds, rec, f"[场景2] 注入 Event {ev_id} FAILED", req_f)
                                rec_step(req_f, "71012A81 (场景2造故障)", r_f2)
                                time.sleep(0.1)
                                r2 = tx(uds, rec, f"[场景2] 读快照 19 04 {dtc_code} FF", req_s4)
                                rec_step(req_s4, f"5904{dtc_code} (2B52={exp_odo2},2B53={exp_ti2})", r2)
                                dids2 = _parse_19_04_snapshot(r2.response, snap_did_spec)["dids"]

                                tx(uds, rec, "恢复 PASSED", req_p)
                                tx(uds, rec, "清故障", "14FFFFFF")

                                ok1 = (
                                    r1.ok
                                    and all(d in dids1 for d in snap_did_spec)
                                    and dids1.get("2B52") == exp_odo1
                                    and dids1.get("2B53") == exp_ti1
                                )
                                ok2 = (
                                    r2.ok
                                    and all(d in dids2 for d in snap_did_spec)
                                    and dids2.get("2B52") == exp_odo2
                                    and dids2.get("2B53") == exp_ti2
                                )
                                if not (ok1 and ok2):
                                    verdict = "FAIL"
                                    note = (
                                        f"双场景快照不匹配: "
                                        f"S1(2B52={dids1.get('2B52')}/exp={exp_odo1}, 2B53={dids1.get('2B53')}/exp={exp_ti1}); "
                                        f"S2(2B52={dids2.get('2B52')}/exp={exp_odo2}, 2B53={dids2.get('2B53')}/exp={exp_ti2})"
                                    )
                                else:
                                    note = (
                                        f"双场景快照精准匹配: "
                                        f"S1(2B50={dids1['2B50']}, 2B52={dids1['2B52']}, 2B53={dids1['2B53']}) → "
                                        f"S2(2B50={dids2['2B50']}, 2B52={dids2['2B52']}, 2B53={dids2['2B53']})"
                                    )

                        elif kind == "extdata_19_06":
                            ev_id, dtc_code = int(p["event_id"]), p["dtc_code"]
                            occ_rec = resolve_field_record(ext_records, "occurrence") or 1
                            ag_rec = resolve_field_record(ext_records, "aging") or 2
                            tx(uds, rec, "清故障", "14FFFFFF")
                            time.sleep(0.05)
                            req_f = f"31012A81{ev_id:04X}01"
                            req_p = f"31012A81{ev_id:04X}00"
                            req_r1 = f"1906{dtc_code}{occ_rec:02X}"
                            r_f1 = tx(uds, rec, "第 1 次注入 FAILED", req_f)
                            rec_step(req_f, "71012A81", r_f1)
                            time.sleep(0.08)
                            r1 = tx(uds, rec, f"读 Rec{occ_rec:02X} 验 Occ=1 ({req_r1})", req_r1)
                            rec_step(req_r1, f"5906{dtc_code} (Occ=01)", r1)
                            p1 = _parse_19_06_extdata(r1.response, ext_records)

                            r_dup = tx(uds, rec, "未恢复态重复注入 FAILED", req_f)
                            rec_step(req_f, "71012A81", r_dup)
                            time.sleep(0.05)
                            r_d1 = tx(uds, rec, f"读 Rec{occ_rec:02X} 验重复 FAILED 仍 Occ=1", req_r1)
                            rec_step(req_r1, f"5906{dtc_code} (Occ=01)", r_d1)
                            pd = _parse_19_06_extdata(r_d1.response, ext_records)

                            r_p1 = tx(uds, rec, "恢复 PASSED", req_p)
                            rec_step(req_p, "71012A81", r_p1)
                            time.sleep(0.05)
                            r_f2 = tx(uds, rec, "第 2 次注入 FAILED (复发)", req_f)
                            rec_step(req_f, "71012A81", r_f2)
                            time.sleep(0.08)
                            r2 = tx(uds, rec, f"读 Rec{occ_rec:02X} 验复发 Occ=2", req_r1)
                            rec_step(req_r1, f"5906{dtc_code} (Occ=02)", r2)
                            p2 = _parse_19_06_extdata(r2.response, ext_records)

                            r_ag_ok = r2.ok
                            if ag_rec == occ_rec:
                                aging_val = p2["aging"]
                            else:
                                req_r2 = f"1906{dtc_code}{ag_rec:02X}"
                                r_ag = tx(uds, rec, f"读 Rec{ag_rec:02X} 验 Aging 结构 ({req_r2})", req_r2)
                                rec_step(req_r2, f"5906{dtc_code}{ag_rec:02X}", r_ag)
                                pag = _parse_19_06_extdata(r_ag.response, ext_records)
                                aging_val = pag["aging"]
                                r_ag_ok = r_ag.ok

                            tx(uds, rec, "恢复 PASSED", req_p)
                            tx(uds, rec, "清故障", "14FFFFFF")
                            ok_occ = (p1["occurrence"] == 1 and pd["occurrence"] == 1 and p2["occurrence"] == 2)
                            ok_ag = (aging_val is not None)
                            prio = p2.get("priority")
                            prio_txt = f", Priority=0x{prio:02X}" if prio is not None else ""
                            if not (r1.ok and r_d1.ok and p1["occurrence"] is not None
                                    and r2.ok and r_ag_ok and ok_occ and ok_ag):
                                verdict = "FAIL"
                                note = (f"扩展数据异常: Occ={p1['occurrence']}->{pd['occurrence']}->{p2['occurrence']}, "
                                        f"Aging={aging_val} (Rec{ag_rec:02X})")
                            else:
                                note = (f"Occurrence 精准递增 (1→重复仍1→复发2){prio_txt}, "
                                        f"Aging={aging_val} (Rec{ag_rec:02X})")

                        elif kind == "aging_reset_cycle":
                            ev_id, dtc_code = int(p["event_id"]), p["dtc_code"]
                            aging_thr = int(p.get("aging_threshold", 40))
                            min_wait_s = max(0.8, float(p.get("wait_ms", 1500)) / 1000.0)
                            ag_rec = resolve_field_record(ext_records, "aging") or 2
                            req_f = f"31012A81{ev_id:04X}01"
                            req_p = f"31012A81{ev_id:04X}00"
                            req_r2 = f"1906{dtc_code}{ag_rec:02X}"
                            unlock_lvl = levels.get("develop") or levels.get("app")
                            need_pass_in_cycle = False

                            tx(uds, rec, "清故障", "14FFFFFF")
                            time.sleep(0.05)
                            r_f = tx(uds, rec, f"注入 Event {ev_id} FAILED", req_f)
                            rec_step(req_f, "71012A81", r_f)
                            time.sleep(0.1)
                            r_p = tx(uds, rec, f"恢复 Event {ev_id} PASSED", req_p)
                            rec_step(req_p, "71012A81", r_p)
                            time.sleep(0.1)
                            r_a0 = tx(uds, rec, f"复位前读 Rec{ag_rec:02X} 初始 Aging ({req_r2})", req_r2)
                            rec_step(req_r2, f"5906{dtc_code}{ag_rec:02X}", r_a0)
                            a0 = _parse_19_06_extdata(r_a0.response, ext_records)["aging"]

                            r_exit = tx(uds, rec, "退出 Dem Debug Mode 准备循环复位", "2E2A8000")
                            rec_step("2E2A8000", "6E2A80", r_exit)
                            time.sleep(0.05)

                            def _wait_ecu_boot() -> UdsResult:
                                time.sleep(min_wait_s)
                                deadline = time.perf_counter() + 5.0
                                last_r = UdsResult(timeout=True)
                                while time.perf_counter() < deadline:
                                    last_r = uds.request(bytes.fromhex("1001"), timeout_ms=400)
                                    if last_r.response is not None:
                                        return last_r
                                    time.sleep(0.25)
                                return tx(uds, rec, "复位后探测 10 01 超时兜底", "1001", timeout_ms=1000)

                            aging_trace: list[int] = [a0] if a0 is not None else []
                            aged_out_cycle: int | None = None
                            aged_ext_cleared = False
                            aged_ext_resp_hex = ""
                            first_st: int | None = None
                            first_bit1_cleared = False
                            monotonic_ok = True
                            fail_reason = ""
                            last_alive_snap: tuple[int, UdsResult, UdsResult, UdsResult, int] | None = None
                            max_cycles = aging_thr + 2

                            for cyc in range(1, max_cycles + 1):
                                if cyc > 1:
                                    tx(uds, rec, f"[Cyc {cyc}] 进扩展会话 10 03", "1003")
                                    if unlock_lvl is not None:
                                        perform_unlock(uds, unlock_lvl, log=rec.event)
                                    if need_pass_in_cycle:
                                        tx(uds, rec, f"[Cyc {cyc}] 临时开 Debug Mode 补报 PASSED", "2E2A8001")
                                        tx(uds, rec, f"[Cyc {cyc}] 放开 EC", "2E2A82" + _ec_payload(1))
                                        tx(uds, rec, f"[Cyc {cyc}] 上报 Event {ev_id} PASSED (清 bit6)", req_p)
                                        time.sleep(0.05)
                                        tx(uds, rec, f"[Cyc {cyc}] 退出 Debug Mode", "2E2A8000")
                                        time.sleep(0.03)
                                r_rst = tx(uds, rec, f"[Cyc {cyc}/{aging_thr}] 11 01 硬件复位", "1101")
                                if r_rst.nrc == 0x33 and unlock_lvl is not None:
                                    perform_unlock(uds, unlock_lvl, log=rec.event)
                                    r_rst = tx(uds, rec, f"[Cyc {cyc}/{aging_thr}] 解锁后重发 11 01", "1101")
                                if not r_rst.ok:
                                    fail_reason = f"第 {cyc} 次 11 01 失败 ({r_rst.response.hex().upper() if r_rst.response else 'timeout'})"
                                    rec_step("1101", "5101", r_rst)
                                    break

                                r_alive = _wait_ecu_boot()
                                if not r_alive.ok:
                                    fail_reason = f"第 {cyc} 次复位后 ECU 未恢复响应"
                                    rec_step("1001", "5001", r_alive)
                                    break

                                r_st = tx(uds, rec, f"[Cyc {cyc}] 查 19 02 09", "190209")
                                dtcs_now = _parse_19_dtcs(r_st.response)
                                st_now = dtcs_now.get(dtc_code)

                                if st_now is None:
                                    req_ext_ff = f"1906{dtc_code}FF"
                                    r_aged_ext = tx(uds, rec, f"[Cyc {cyc}] Aged 清除后读 {req_ext_ff} 验扩展数据已清", req_ext_ff)
                                    parsed_aged_ext = _parse_19_06_extdata(r_aged_ext.response, ext_records)
                                    aged_ext_resp_hex = r_aged_ext.response.hex().upper() if r_aged_ext.response else "(timeout)"
                                    aged_ext_cleared = (
                                        r_aged_ext.ok
                                        and parsed_aged_ext["dtc"] == dtc_code
                                        and len(parsed_aged_ext["records"]) == 0
                                    )
                                    if last_alive_snap is not None and last_alive_snap[0] > 1:
                                        l_cyc, l_rst, l_st, l_a, l_val = last_alive_snap
                                        rec_step("1101", f"5101 (第{l_cyc}次复位)", l_rst)
                                        rec_step("190209", f"590209{dtc_code} (bit3=1)", l_st)
                                        rec_step(req_r2, f"5906{dtc_code}{ag_rec:02X} (Aging={l_val})", l_a)
                                    rec_step("1101", f"5101 (第{cyc}次复位->Aged清除)", r_rst)
                                    rec_step("190209", "590209 (无DTC,已老化清除)", r_st)
                                    rec_step(req_ext_ff, f"5906{dtc_code} (无扩展数据,6B)", r_aged_ext)
                                    aged_out_cycle = cyc
                                    if not aged_ext_cleared:
                                        fail_reason = f"第 {cyc} 次复位 DTC 已老化清除，但 19 06 仍残留扩展数据 ({aged_ext_resp_hex})"
                                    break

                                r_ak = tx(uds, rec, f"[Cyc {cyc}] 读 Rec{ag_rec:02X} Aging", req_r2)
                                ak = _parse_19_06_extdata(r_ak.response, ext_records)["aging"]
                                need_pass_in_cycle = bool(st_now & 0x40)

                                if cyc == 1:
                                    first_st = st_now
                                    first_bit1_cleared = ((st_now & 0x08) != 0 and (st_now & 0x02) == 0)
                                    rec_step("1101", "5101 (第1次复位)", r_rst)
                                    rec_step("190209", f"590209{dtc_code} (bit3=1,bit1=0)", r_st)
                                    rec_step(req_r2, f"5906{dtc_code}{ag_rec:02X} (Aging步进)", r_ak)
                                    if not first_bit1_cleared:
                                        fail_reason = f"第 1 次 11 01 后 bit1 未清零或未持久 (st=0x{st_now:02X}, Aging={a0}->{ak})"
                                        break

                                if ak is not None:
                                    prev_a = aging_trace[-1] if aging_trace else None
                                    if prev_a is not None:
                                        if cyc >= 2 and ak <= prev_a:
                                            monotonic_ok = False
                                            fail_reason = f"第 {cyc} 次复位 Aging 未递增 ({prev_a}->{ak})"
                                            rec_step(req_r2, f"5906{dtc_code}{ag_rec:02X} (Aging={prev_a + 1})", r_ak)
                                            break
                                        if ak > prev_a + 1:
                                            monotonic_ok = False
                                            fail_reason = f"第 {cyc} 次复位 Aging 跳变异常 ({prev_a}->{ak})"
                                            rec_step(req_r2, f"5906{dtc_code}{ag_rec:02X} (Aging={prev_a + 1})", r_ak)
                                            break
                                    aging_trace.append(ak)
                                    last_alive_snap = (cyc, r_rst, r_st, r_ak, ak)

                            tx(uds, rec, "重进扩展会话 10 03", "1003")
                            if "develop" in levels:
                                perform_unlock(uds, levels["develop"], log=rec.event)
                            tx(uds, rec, "重开 Dem Debug Mode", "2E2A8001")
                            tx(uds, rec, "重新放开全部 EC", "2E2A82" + _ec_payload(1))
                            tx(uds, rec, "清故障", "14FFFFFF")
                            time.sleep(0.1)

                            max_seen = max(aging_trace) if aging_trace else None
                            reached_aged = (
                                aged_out_cycle is not None
                                and aged_ext_cleared
                                and max_seen is not None
                                and max_seen >= aging_thr - 1
                            )
                            if fail_reason or not (first_bit1_cleared and monotonic_ok and reached_aged):
                                verdict = "FAIL"
                                note = fail_reason or (
                                    f"Aging 未在 {max_cycles} 次复位内完成老化清除 "
                                    f"(st1={f'0x{first_st:02X}' if first_st is not None else 'NONE'}, "
                                    f"Aging轨迹={aging_trace[:3]}..{aging_trace[-3:]}, aged_cyc={aged_out_cycle})"
                                )
                            else:
                                note = (
                                    f"Aging 全周期闭环通过 (st1=0x{first_st:02X} bit1=0; "
                                    f"Aging {aging_trace[0]}->{aging_trace[1]}->…->{max_seen}, "
                                    f"第 {aged_out_cycle} 次 11 01 复位自动 Aged 清除, 19 06 扩展数据已清={aged_ext_resp_hex})"
                                )

                        elif kind == "ec_gating":
                            ev_id, dtc_code = int(p["event_id"]), p["dtc_code"]
                            ec_id = p.get("ec_id")
                            ec_name = p.get("ec_name", "ALL")
                            ec_off = "2E2A82" + (_ec_payload_except(int(ec_id)) if ec_id is not None else _ec_payload(0))
                            ec_on = "2E2A82" + _ec_payload(1)
                            req_f = f"31012A81{ev_id:04X}01"
                            tx(uds, rec, "清故障", "14FFFFFF")
                            r_ec0 = tx(uds, rec, f"置 EC[{ec_id}]({ec_name})=false 其余 true", ec_off)
                            rec_step(ec_off, "6E2A82", r_ec0)
                            time.sleep(0.05)
                            r_i0 = tx(uds, rec, f"EC[{ec_id}]=false 时注入 Event {ev_id} FAILED", req_f)
                            rec_step(req_f, "71012A81", r_i0)
                            time.sleep(0.08)
                            r_off = tx(uds, rec, "查 19 02 09 确认被拦截", "190209")
                            rec_step("190209", "590209 (无DTC)", r_off)
                            blocked = dtc_code not in _parse_19_dtcs(r_off.response)

                            r_ec1 = tx(uds, rec, f"置 EC[{ec_id}]({ec_name})=true (全 01)", ec_on)
                            rec_step(ec_on, "6E2A82", r_ec1)
                            time.sleep(0.05)
                            r_i1 = tx(uds, rec, f"EC[{ec_id}]=true 时注入 Event {ev_id} FAILED", req_f)
                            rec_step(req_f, "71012A81", r_i1)
                            time.sleep(0.08)
                            r_on = tx(uds, rec, "查 19 02 09 确认正常报出", "190209")
                            rec_step("190209", f"590209{dtc_code}", r_on)
                            reported = dtc_code in _parse_19_dtcs(r_on.response)

                            tx(uds, rec, "恢复 PASSED", f"31012A81{ev_id:04X}00")
                            tx(uds, rec, "清故障", "14FFFFFF")
                            if not (blocked and reported):
                                verdict = "FAIL"
                                note = f"EC[{ec_id}]({ec_name}) 门控异常: blocked={blocked}, reported={reported}"
                            else:
                                note = f"EC[{ec_id}]({ec_name}) 单项置 false 拦截、置 true 放行均正常"

                        elif kind == "ctrl_85_gating":
                            ev_id, dtc_code = int(p["event_id"]), p["dtc_code"]
                            req_f = f"31012A81{ev_id:04X}01"
                            tx(uds, rec, "清故障", "14FFFFFF")
                            r_8502 = tx(uds, rec, "85 02 关闭 DTC 设置", "8502")
                            rec_step("8502", "C502", r_8502)
                            time.sleep(0.05)
                            r_i0 = tx(uds, rec, f"85 02 下注入 Event {ev_id} FAILED", req_f)
                            rec_step(req_f, "71012A81", r_i0)
                            time.sleep(0.08)
                            r_off = tx(uds, rec, "查 19 02 09 确认被拦截", "190209")
                            rec_step("190209", "590209 (无DTC)", r_off)
                            blocked = dtc_code not in _parse_19_dtcs(r_off.response)

                            r_8501 = tx(uds, rec, "85 01 开启 DTC 设置", "8501")
                            rec_step("8501", "C501", r_8501)
                            time.sleep(0.05)
                            r_i1 = tx(uds, rec, f"85 01 下注入 Event {ev_id} FAILED", req_f)
                            rec_step(req_f, "71012A81", r_i1)
                            time.sleep(0.08)
                            r_on = tx(uds, rec, "查 19 02 09 确认正常报出", "190209")
                            rec_step("190209", f"590209{dtc_code}", r_on)
                            reported = dtc_code in _parse_19_dtcs(r_on.response)

                            tx(uds, rec, "恢复 PASSED", f"31012A81{ev_id:04X}00")
                            tx(uds, rec, "清故障", "14FFFFFF")
                            if not (blocked and reported):
                                verdict = "FAIL"
                                note = f"0x85 门控异常: blocked={blocked}, reported={reported}"
                            else:
                                note = "0x85 02 拦截与 0x85 01 恢复均正常"

                        elif kind == "fim_event_check":
                            ev_id, dtc_code = int(p["event_id"]), p["dtc_code"]
                            exp_fim_prefix = str(p.get("expected_fim_prefix_hex", "")).upper()
                            req_f = f"31012A81{ev_id:04X}01"
                            req_p = f"31012A81{ev_id:04X}00"

                            r_clr = tx(uds, rec, "[1] 清空全部故障 14 FF FF FF", "14FFFFFF")
                            rec_step("14FFFFFF", "54", r_clr)
                            time.sleep(0.08)

                            r_ev0 = tx(uds, rec, "[2] 读基线 Event 位图 (22 2A0D)", "222A0D")
                            rec_step("222A0D", "622A0D (全0)", r_ev0)
                            r_fim0 = tx(uds, rec, "[2] 读基线 FiM (22 2A1D)", "222A1D")
                            rec_step("222A1D", "622A1D (全0)", r_fim0)

                            r_f = tx(uds, rec, f"[3] 注入 Event {ev_id} FAILED", req_f)
                            rec_step(req_f, "71012A81", r_f)
                            time.sleep(0.1)

                            r_ev1 = tx(uds, rec, "[4] 读故障态 Event 位图 (22 2A0D)", "222A0D")
                            rec_step("222A0D", f"622A0D (bit{ev_id}=1)", r_ev1)
                            r_fim1 = tx(uds, rec, "[4] 读故障态 FiM (22 2A1D)", "222A1D")
                            exp_fim_lbl = f"622A1D ({exp_fim_prefix or '全0'}...)"
                            rec_step("222A1D", exp_fim_lbl, r_fim1)

                            tx(uds, rec, "恢复 PASSED", req_p)
                            tx(uds, rec, "清故障", "14FFFFFF")

                            ev0_clean = bool(r_ev0.ok and r_ev0.response and all(b == 0 for b in r_ev0.response[3:]))
                            fim0_clean = bool(r_fim0.ok and r_fim0.response and all(b == 0 for b in r_fim0.response[3:]))
                            b1 = _check_event_bit(r_ev1.response, ev_id)
                            fim1_payload = r_fim1.response[3:].hex().upper() if (r_fim1.ok and r_fim1.response) else ""
                            if exp_fim_prefix:
                                fim1_match = fim1_payload.startswith(exp_fim_prefix)
                            else:
                                fim1_match = bool(r_fim1.ok and r_fim1.response and len(r_fim1.response) > 3)

                            if not (ev0_clean and fim0_clean and b1 is True and fim1_match):
                                verdict = "FAIL"
                                note = (
                                    f"FiM/Event 校验异常: clean(ev={ev0_clean},fim={fim0_clean}), "
                                    f"ev_bit={b1}, fim_match={fim1_match}"
                                )
                            else:
                                note = (
                                    f"4步闭环通过: 基线2A0D/2A1D全0 → Event{ev_id}置1 → "
                                    f"FiM={fim1_payload[:8]}... 符合配置({exp_fim_prefix or 'Group0全0'})"
                                )
                    except _EcuLostError as exc:
                        aborted_reason = str(exc)
                        rec.event(f"[ABORT] {aborted_reason}")
                        verdict = "TIMEOUT"
                        note = aborted_reason

                    req_s = "\n".join(s["request"] for s in case_steps)
                    exp_s = "\n".join(s["expect"] for s in case_steps)
                    resp_s = "\n".join(s["response"] for s in case_steps)
                    case_ms = round((time.perf_counter() - c_t0) * 1000.0, 1)
                    case_results.append({
                        "id": cid, "module": mod, "category": it.get("category", "positive"), "title": it["title"],
                        "ref": it.get("ref", ""), "verdict": verdict, "skip_reason": "",
                        "elapsed_ms": case_ms, "summary_req": req_s, "summary_expect": exp_s,
                        "summary_resp": resp_s, "summary_nrc": "", "summary_decoded": "",
                        "summary_note": note, "steps": case_steps,
                    })
            finally:
                if not aborted_reason:
                    try:
                        tx(uds, rec, "[收尾] 退出 Dem Debug Mode (2E 2A80 00)", "2E2A8000")
                        tx(uds, rec, "[收尾] 清空测试残留故障 (14 FF FF FF)", "14FFFFFF")
                        tx(uds, rec, "[收尾] 切回默认会话 (10 01)", "1001")
                    except Exception:
                        pass
        finally:
            transport.stop()

    total_s = round(time.perf_counter() - t0, 2)
    counts = {"total": len(case_results), "pass": 0, "fail": 0, "timeout": 0, "skip": 0}
    mod_stats: dict[str, dict[str, int]] = {}
    for cr in case_results:
        v = cr["verdict"].lower()
        if v in counts:
            counts[v] += 1
        ms = mod_stats.setdefault(cr["module"], {"total": 0, "pass": 0, "fail": 0, "timeout": 0, "skip": 0})
        ms["total"] += 1
        if v in ms:
            ms[v] += 1

    executed = counts["total"] - counts["skip"]
    pass_rate = round((counts["pass"] / executed) * 100.0, 1) if executed > 0 else 0.0

    report_data = {
        "meta": {
            **plan.get("meta", {}),
            "sw_version": sw_version or "",
            "executed_at": started_at.strftime("%Y-%m-%d %H:%M:%S"),
            "duration_s": total_s,
            "report_dir": str(out),
            "environment": {
                "device": can_cfg["device"],
                "channel": can_cfg["channel"],
                "fd": can_cfg["fd"],
                "baudrate": can_cfg["baudrate"],
                "data_baudrate": can_cfg.get("data_baudrate", 2000000),
                "request_id": f"0x{diag['request_id']:X}",
                "response_id": f"0x{diag['response_id']:X}",
                "functional_id": f"0x{diag['functional_id']:X}" if diag.get("functional_id") else "N/A",
            },
            "ecu_info": ecu_info,
        },
        "summary": {
            **counts,
            "executed": executed,
            "pass_rate": pass_rate,
            "modules": [
                {"module": m, "label": DEM_MODULE_LABELS.get(m, m), **mod_stats[m]}
                for m in DEM_MODULE_ORDER if m in mod_stats
            ],
        },
        "cases": case_results,
    }

    res_path = out / "03_results.json"
    res_path.write_text(json.dumps(report_data, ensure_ascii=False, indent=2), encoding="utf-8")
    render_reports(out)
    return res_path, report_data
