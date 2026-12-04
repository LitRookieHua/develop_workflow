"""阶段 3a（report run）：执行 02_testcases.yaml，落盘三路原始日志与 03_results.json，并自动渲染三格式报告。"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from can_driver import CanFrame
from isotp import IsoTpTransport, encode
from recorder import Recorder
from security import UnlockError, perform_unlock
from uds import UdsClient, UdsResult

from .can_sim import SpeedInjector
from .planner import MODULE_LABELS, service_sort_key
from .renderer import render_reports

NRC_NAMES = {
    0x10: "generalReject",
    0x11: "serviceNotSupported",
    0x12: "subFunctionNotSupported",
    0x13: "incorrectMessageLengthOrInvalidFormat",
    0x14: "responseTooLong",
    0x21: "busyRepeatRequest",
    0x22: "conditionsNotCorrect",
    0x24: "requestSequenceError",
    0x31: "requestOutOfRange",
    0x33: "securityAccessDenied",
    0x35: "invalidKey",
    0x36: "exceededNumberOfAttempts",
    0x37: "requiredTimeDelayNotExpired",
    0x70: "uploadDownloadNotAccepted",
    0x71: "transferDataSuspended",
    0x72: "generalProgrammingFailure",
    0x73: "wrongBlockSequenceCounter",
    0x78: "responsePending",
    0x7E: "subFunctionNotSupportedInActiveSession",
    0x7F: "serviceNotSupportedInActiveSession",
}

_ECU_INFO_DIDS = {
    "F289": "MCU 编译时间 (Build Time)",
    "F195": "供应商软件版本 (Supplier SW)",
    "F189": "客户应用软件版本 (App SW)",
    "F180": "Boot 软件版本 (Boot SW)",
    "F1A3": "硬件版本 (HW Version)",
    "F187": "零件号 (Spare Part No.)",
    "F191": "硬件号 (ECU HW No.)",
    "F190": "VIN",
}


def _load_dtc_map(config_path: str | Path | None) -> dict[str, str]:
    if not config_path:
        return {}
    p = Path(config_path).resolve().parent / "dtc_map.yaml"
    if not p.is_file():
        return {}
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if isinstance(raw, dict):
            return {str(k).upper().replace("0X", "").zfill(6): str(v) for k, v in raw.items()}
    except Exception:
        pass
    return {}


def _decode_value(resp: bytes | None, did_hex: str | None, data_type: str | None,
                  dtc_map: dict[str, str]) -> str:
    if not resp:
        return ""
    if resp[0] == 0x7F and len(resp) >= 3:
        nrc = resp[2]
        return f"NRC 0x{nrc:02X} ({NRC_NAMES.get(nrc, 'Unknown')})"
    if data_type == "DTC_LIST" and len(resp) >= 3 and resp[0] == 0x59:
        body = resp[3:]
        count = len(body) // 4
        if count == 0:
            return "0 个 DTC"
        entries = []
        for i in range(0, count * 4, 4):
            dtc_code = body[i:i + 3].hex().upper()
            st = body[i + 3]
            name = dtc_map.get(dtc_code, "")
            entries.append(f"{dtc_code}(0x{st:02X}{':' + name if name else ''})")
        preview = ", ".join(entries[:6])
        if count > 6:
            preview += f" ... (+{count - 6})"
        return f"共 {count} 个 DTC: {preview}"
    if did_hex and resp[0] == 0x62 and len(resp) >= 3:
        payload = resp[3:]
        if (data_type or "").upper() == "ASCII":
            text = "".join(chr(b) if 32 <= b < 127 else "." for b in payload).rstrip("\x00 ")
            return f'ASCII "{text}" ({len(payload)}B)'
        return f"{len(payload)}B"
    return f"{len(resp)}B"


def _make_modified_payload(orig: bytes, data_type: str | None) -> bytes:
    if not orig:
        return b"\x01"
    arr = bytearray(orig)
    if (data_type or "").upper() == "ASCII":
        arr[-1] = ord("B") if arr[-1] == ord("A") else ord("A")
    else:
        arr[-1] ^= 0x01
    return bytes(arr)


def _judge_step(step: dict[str, Any], result: UdsResult,
                saved_vars: dict[str, bytes]) -> tuple[str, str]:
    """返回 (verdict, detail_note)。"""
    if step.get("expect_no_response"):
        req_hex = (step.get("request") or "").replace(" ", "")
        is_sprmib = len(req_hex) >= 4 and (int(req_hex[2:4], 16) & 0x80) != 0
        if is_sprmib and result.pendings > 0:
            # ISO 14229-1 §7.5.5: 已发送过 NRC 0x78 时，即使 SPRMIB=1 也必须发送最终肯定响应
            sid = int(req_hex[0:2], 16)
            sub = int(req_hex[2:4], 16) & 0x7F
            pos_prefix = f"{sid + 0x40:02X}{sub:02X}"
            if result.timeout or result.response is None:
                return "FAIL", f"已收到 {result.pendings} 次 NRC 0x78，按 ISO 14229 须返回肯定响应 {pos_prefix}，实际超时"
            resp_hex = result.response.hex().upper()
            if resp_hex.startswith(pos_prefix):
                return "PASS", f"经 {result.pendings} 次 NRC 0x78 后按 ISO 14229 返回肯定响应 {resp_hex}"
            return "FAIL", f"经 {result.pendings} 次 NRC 0x78 后期望肯定响应 {pos_prefix}，实际 {resp_hex}"
        if result.timeout or result.response is None:
            return "PASS", "按预期无响应"
        return "FAIL", f"预期无响应，实际收到 {result.response.hex().upper()}"

    if result.timeout or result.response is None:
        return "TIMEOUT", "超时无响应"

    resp = result.response
    resp_hex = resp.hex().upper()

    # 1. 前缀校验
    exp = step.get("expect")
    exp_any = step.get("expect_any")
    if exp is not None:
        if not resp_hex.startswith(exp.upper()):
            return "FAIL", f"期望前缀 {exp.upper()}，实际 {resp_hex}"
    elif exp_any:
        if not any(resp_hex.startswith(e.upper()) for e in exp_any):
            return "FAIL", f"期望前缀之一 {exp_any}，实际 {resp_hex}"

    # 2. 精确长度校验
    exp_len = step.get("expect_len")
    if exp_len is not None and len(resp) != int(exp_len):
        return "FAIL", f"期望长度 {exp_len}B，实际 {len(resp)}B"

    # 3. 负载一致性校验（DID 回读比对）
    eq_var = step.get("verify_equals_var")
    if eq_var is not None:
        if eq_var not in saved_vars:
            return "FAIL", f"比对变量 {eq_var} 未记录"
        actual_payload = resp[3:] if resp[0] == 0x62 and len(resp) >= 3 else resp
        if actual_payload != saved_vars[eq_var]:
            return "FAIL", (f"回读值不一致：期望 {saved_vars[eq_var].hex().upper()}，"
                            f"实际 {actual_payload.hex().upper()}")

    return "PASS", ""


def _exec_single_step(
    step: dict[str, Any],
    seq_no: int,
    uds: UdsClient,
    transport: IsoTpTransport,
    driver: Any,
    cfg: dict[str, Any],
    rec: Recorder,
    saved_vars: dict[str, bytes],
    dtc_map: dict[str, str],
) -> dict[str, Any]:
    diag = cfg["diagnostic"]
    levels = cfg["security_levels"]
    timing = cfg["timing"]
    name = step["name"]
    addressing = step.get("addressing", "physical")
    timeout_ms = step.get("timeout_ms")
    did_hex = step.get("did_hex")
    data_type = step.get("data_type")

    # 动态构造请求（写测试值 / 恢复原值）
    req_hex = step.get("request", "")
    if step.get("write_modified_from"):
        src_var = step["write_modified_from"]
        if src_var not in saved_vars:
            rec.event(f"[{seq_no}] {name} -> SKIP/FAIL (缺少原值变量 {src_var})")
            return {
                "seq": seq_no, "name": name, "addressing": addressing,
                "request": "", "expect": step.get("expect", ""),
                "response": "", "nrc": "", "decoded": "",
                "verdict": "FAIL", "note": f"缺少原值变量 {src_var}，无法生成安全写入数据",
                "elapsed_ms": 0.0, "is_check": step.get("is_check", True),
            }
        mod_bytes = _make_modified_payload(saved_vars[src_var], data_type)
        if step.get("save_payload_var"):
            saved_vars[step["save_payload_var"]] = mod_bytes
        req_hex = f"2E{did_hex}{mod_bytes.hex().upper()}"
    elif step.get("restore_from_var"):
        src_var = step["restore_from_var"]
        if src_var not in saved_vars:
            return {
                "seq": seq_no, "name": name, "addressing": addressing,
                "request": "", "expect": step.get("expect", ""),
                "response": "", "nrc": "", "decoded": "",
                "verdict": "FAIL", "note": f"缺少原值变量 {src_var}，无法恢复",
                "elapsed_ms": 0.0, "is_check": step.get("is_check", True),
            }
        req_hex = f"2E{did_hex}{saved_vars[src_var].hex().upper()}"

    rec.blank()
    if step.get("security_access"):
        lvl_name = step["security_access"]
        if lvl_name not in levels:
            verdict, note = "FAIL", f"配置缺少安全等级 '{lvl_name}'"
            result = UdsResult()
            req_disp = f"27({lvl_name})"
        else:
            lvl = levels[lvl_name]
            req_disp = f"27{lvl.seed_sub:02X}+27{lvl.key_sub:02X}"
            rec.event(f"[{seq_no}] {name} (security_access={lvl_name})")
            try:
                _seed, _key, result = perform_unlock(uds, lvl, timeout_ms=timeout_ms, log=rec.event)
                ok = (result.response is not None
                      and result.response.startswith(bytes([0x67, lvl.key_sub])))
                verdict = "PASS" if ok else ("TIMEOUT" if result.timeout else "FAIL")
                note = "" if ok else (f"解锁失败 NRC 0x{result.nrc:02X}" if result.nrc is not None else "解锁失败")
            except UnlockError as e:
                result = UdsResult()
                verdict, note = "FAIL", str(e)
        rec.step(seq_no, name, "physical", req_disp, result, verdict)
        req_hex = req_disp
    elif addressing == "functional":
        req_bytes = bytes.fromhex(req_hex)
        rec.event(f"[{seq_no}] {name} (functional) TX: {req_hex}")
        if step.get("expect") or step.get("expect_any") or step.get("expect_no_response"):
            saved_tx = transport.tx_id
            transport.tx_id = diag["functional_id"]
            try:
                result = uds.request(req_bytes, timeout_ms=timeout_ms)
            finally:
                transport.tx_id = saved_tx
            verdict, note = _judge_step(step, result, saved_vars)
            rec.step(seq_no, name, addressing, req_hex, result, verdict)
        else:
            frames = encode(req_bytes, cfg["can"]["fd"])
            for f in frames:
                frame = CanFrame(diag["functional_id"], f,
                                 is_fd=cfg["can"]["fd"],
                                 bitrate_switch=cfg["can"]["fd"],
                                 is_extended=diag["functional_id"] > 0x7FF)
                driver.send(frame)
                rec.frame(frame, False)
            result = UdsResult()
            verdict, note = "PASS", "功能寻址已发送"
            rec.step(seq_no, name, addressing, req_hex, result, "SENT")
    else:
        req_bytes = bytes.fromhex(req_hex)
        rec.event(f"[{seq_no}] {name} TX: {req_hex}")
        result = uds.request(req_bytes, timeout_ms=timeout_ms)
        verdict, note = _judge_step(step, result, saved_vars)
        if (step.get("save_payload_var") and not step.get("write_modified_from")
                and result.response is not None and len(result.response) >= 3
                and result.response[0] == 0x62):
            saved_vars[step["save_payload_var"]] = result.response[3:]
        rec.step(seq_no, name, addressing, req_hex, result, verdict)

    resp_hex = result.response.hex().upper() if result.response else ""
    nrc_str = f"0x{result.nrc:02X}" if result.nrc is not None else ""
    decoded = _decode_value(result.response, did_hex, data_type, dtc_map)
    rec.event(f"[{seq_no}] RX: {resp_hex or '(timeout)'} | {verdict}" + (f" ({note})" if note else ""))

    delay_ms = step.get("delay_after_ms")
    if delay_ms is None:
        delay_ms = timing["step_delay_ms"]
    # 真实 ECU 复位（11 xx 收到 51 xx 正响应）后需要约 2s 重启，避免后续步骤过早发送导致误 TIMEOUT
    if result.response and result.response[0] == 0x51:
        delay_ms = max(delay_ms, 2000)
    if delay_ms > 0:
        time.sleep(delay_ms / 1000.0)

    exp_disp = step.get("expect") or (" / ".join(step["expect_any"]) if step.get("expect_any") else "")
    if not exp_disp and step.get("security_access") and step["security_access"] in levels:
        exp_disp = f"67{levels[step['security_access']].key_sub:02X}"
    if step.get("expect_no_response"):
        exp_disp = "(无响应)"
    elif step.get("expect_len") is not None:
        exp_disp = f"{exp_disp} ({step['expect_len']}B)"

    return {
        "seq": seq_no,
        "name": name,
        "addressing": addressing,
        "request": req_hex,
        "expect": exp_disp,
        "response": resp_hex,
        "nrc": nrc_str,
        "decoded": decoded,
        "verdict": verdict,
        "note": note,
        "elapsed_ms": round(result.elapsed_ms, 1),
        "is_check": step.get("is_check", True),
        "did_hex": did_hex or "",
    }


def _new_run_subdir(report_dir: Path) -> Path:
    """在 <report_dir>/runs/<YYYYMMDD_HHMMSS>/ 建独立运行目录，每次运行往后追加不覆盖历史。"""
    runs_root = report_dir / "runs"
    runs_root.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    for i in range(100):
        name = ts if i == 0 else f"{ts}_{i}"
        d = runs_root / name
        try:
            d.mkdir(parents=False, exist_ok=False)
            return d
        except FileExistsError:
            continue
    raise RuntimeError(f"运行目录碰撞超过 100 个候选：{runs_root}")


def run_report(
    report_dir: str | Path,
    cfg: dict[str, Any],
    driver: Any,
    config_path: str | Path | None = None,
    modules: list[str] | None = None,
    sw_version: str | None = None,
) -> tuple[Path, dict[str, Any]]:
    """阶段 3a 入口：执行 <report_dir>/02_testcases.yaml，产物追加落盘到 <report_dir>/runs/<时间戳>/ 并生成三格式报告。"""
    base = Path(report_dir).resolve()
    tc_path = base / "02_testcases.yaml"
    if not tc_path.is_file():
        raise FileNotFoundError(f"未找到阶段 2 测试用例：{tc_path}（请先运行 report gen）")

    out = _new_run_subdir(base)

    with open(tc_path, "r", encoding="utf-8") as f:
        suite = yaml.safe_load(f)

    dtc_map = _load_dtc_map(config_path)
    mod_filter = set(modules) if modules else None

    diag = cfg["diagnostic"]
    timing = cfg["timing"]
    can_cfg = cfg["can"]

    started_at = datetime.now()
    t0 = time.perf_counter()
    case_results: list[dict[str, Any]] = []
    ecu_info: dict[str, str] = {}
    saved_vars: dict[str, bytes] = {}
    global_seq = 0

    with Recorder(out) as rec:
        transport = IsoTpTransport(
            driver, tx_id=diag["request_id"], rx_id=diag["response_id"],
            is_fd=can_cfg["fd"], tap=rec.frame, log=rec.event,
        )
        transport.start()
        try:
            uds = UdsClient(transport, p2_ms=timing["p2_ms"],
                            p2star_ms=timing["p2star_ms"], log=rec.event)
            rec.event(f"=== Diagnostic Test Report Start: {suite['meta'].get('project', '')} ===")

            # 实车/台架连通性预检：避免 ECU 未上电或接线错误时白跑几百步并误判无响应项
            if can_cfg["device"] != "mock":
                alive = False
                for attempt in range(2):
                    probe_res = uds.request(bytes.fromhex("1001"), timeout_ms=500)
                    if probe_res.response is not None:
                        alive = True
                        rec.event(f"[Preflight] ECU 在线确认: 1001 -> {probe_res.response.hex().upper()}")
                        break
                    time.sleep(0.2)
                if not alive:
                    raise RuntimeError(
                        f"ECU 连通性预检失败（10 01 无响应，Req=0x{diag['request_id']:X} / "
                        f"Resp=0x{diag['response_id']:X}，设备={can_cfg['device']} ch{can_cfg['channel']}）。"
                        f"请检查台架上电、CAN 接线与通道配置。"
                    )
                # 主动读取 ECU 核心软硬件版本 DID，确保即使用 --modules 只跑单个服务也有完整版本头
                for did_h, label in _ECU_INFO_DIDS.items():
                    v_res = uds.request(bytes.fromhex(f"22{did_h}"), timeout_ms=300)
                    if (v_res.response is not None
                            and v_res.response.hex().upper().startswith(f"62{did_h}")):
                        raw_p = v_res.response[3:]
                        txt = "".join(chr(b) if 32 <= b < 127 else "." for b in raw_p).rstrip("\x00 ")
                        ecu_info[f"0x{did_h} {label}"] = txt or raw_p.hex().upper()
                if ecu_info:
                    rec.event("[Preflight] ECU 版本信息：" + " | ".join(f"{k}={v}" for k, v in ecu_info.items()))

            # 按 (exec_order, 原顺序) 执行：确保 0x11 复位与 0x10 02 编程会话在最后执行
            indexed_cases = list(enumerate(suite.get("cases", [])))
            exec_queue = sorted(indexed_cases, key=lambda pair: (int(pair[1].get("exec_order", 100)), pair[0]))
            results_by_idx: dict[int, dict[str, Any]] = {}

            for orig_idx, case in exec_queue:
                cid = case["id"]
                mod = case["module"]
                enabled = bool(case.get("enabled", True))
                if mod_filter is not None and mod not in mod_filter:
                    enabled = False
                    skip_reason = f"未包含在 --modules 过滤条件中"
                else:
                    skip_reason = case.get("skip_reason", "")

                if not enabled:
                    results_by_idx[orig_idx] = {
                        "id": cid, "module": mod, "category": case.get("category", "positive"),
                        "title": case["title"],
                        "ref": case.get("ref", ""), "verdict": "SKIP",
                        "skip_reason": skip_reason or "已禁用",
                        "elapsed_ms": 0.0, "summary_req": "", "summary_resp": "",
                        "summary_expect": "", "summary_nrc": "", "summary_decoded": "",
                        "summary_note": skip_reason,
                        "steps": [],
                    }
                    continue

                step_results = []
                case_t0 = time.perf_counter()
                case_verdict = "PASS"
                sim_spd = case.get("sim_speed_kmh")
                spd_ctx = (
                    SpeedInjector(driver, cfg, kmh=float(sim_spd))
                    if (sim_spd is not None and can_cfg["device"] != "mock")
                    else None
                )
                if spd_ctx is not None:
                    rec.event(f"[{cid}] 启动车速 CAN 激励: {float(sim_spd):.1f} km/h")
                    spd_ctx.__enter__()
                try:
                    for st in case.get("steps", []):
                        global_seq += 1
                        sr = _exec_single_step(
                            st, global_seq, uds, transport, driver, cfg, rec, saved_vars, dtc_map
                        )
                        step_results.append(sr)
                        # 捕获 ECU 识别信息用于报告头
                        did_h = sr.get("did_hex", "")
                        if did_h in _ECU_INFO_DIDS and sr["verdict"] == "PASS" and sr["response"].startswith(f"62{did_h}"):
                            raw_p = bytes.fromhex(sr["response"][6:])
                            txt = "".join(chr(b) if 32 <= b < 127 else "." for b in raw_p).rstrip("\x00 ")
                            ecu_info[f"0x{did_h} {_ECU_INFO_DIDS[did_h]}"] = txt or sr["response"][6:]

                        if sr["verdict"] != "PASS" and not st.get("optional"):
                            if case_verdict == "PASS":
                                case_verdict = sr["verdict"]
                            # 若写入测试中途失败，仍继续执行 restore_from_var 步骤以恢复原值
                            if not st.get("restore_from_var"):
                                continue
                finally:
                    if spd_ctx is not None:
                        spd_ctx.__exit__(None, None, None)
                        rec.event(f"[{cid}] 停止车速 CAN 激励并回零")

                case_ms = round((time.perf_counter() - case_t0) * 1000.0, 1)
                check_steps = [s for s in step_results if s.get("is_check", True)] or step_results
                # 汇总代表行：优先取第一个失败步，否则取最后一个检查步
                key_step = next((s for s in check_steps if s["verdict"] != "PASS"), check_steps[-1] if check_steps else None)
                results_by_idx[orig_idx] = {
                    "id": cid,
                    "module": mod,
                    "category": case.get("category", "positive"),
                    "title": case["title"],
                    "ref": case.get("ref", ""),
                    "verdict": case_verdict,
                    "skip_reason": "",
                    "elapsed_ms": case_ms,
                    "summary_req": key_step["request"] if key_step else "",
                    "summary_expect": key_step["expect"] if key_step else "",
                    "summary_resp": key_step["response"] if key_step else "",
                    "summary_nrc": key_step["nrc"] if key_step else "",
                    "summary_decoded": key_step["decoded"] if key_step else "",
                    "summary_note": key_step["note"] if key_step else "",
                    "steps": step_results,
                }
            # 恢复按服务号/原清单顺序落盘，保证报告按服务展示
            case_results = [results_by_idx[i] for i in range(len(indexed_cases))]
        finally:
            transport.stop()

    total_s = round(time.perf_counter() - t0, 2)

    # 汇总统计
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
            **suite.get("meta", {}),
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
                {"module": m, "label": MODULE_LABELS.get(m, m), **mod_stats[m]}
                for m in sorted(mod_stats.keys(), key=service_sort_key)
            ],
        },
        "cases": case_results,
    }

    res_path = out / "03_results.json"
    res_path.write_text(json.dumps(report_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # 自动渲染三格式报告
    render_reports(out)
    return res_path, report_data
