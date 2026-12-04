"""阶段 2（report gen）：根据 01_test_items.yaml 生成可执行测试用例（02_testcases.yaml）。"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import yaml


def _step(
    name: str,
    request: str | None = None,
    expect: str | None = None,
    expect_any: list[str] | None = None,
    expect_len: int | None = None,
    expect_no_response: bool = False,
    addressing: str = "physical",
    security_access: str | None = None,
    timeout_ms: int | None = None,
    delay_after_ms: int | None = None,
    save_payload_var: str | None = None,
    write_modified_from: str | None = None,
    restore_from_var: str | None = None,
    verify_equals_var: str | None = None,
    did_hex: str | None = None,
    data_type: str | None = None,
    is_check: bool = True,
    optional: bool = False,
) -> dict[str, Any]:
    s: dict[str, Any] = {"name": name, "is_check": is_check}
    if optional:
        s["optional"] = True
    if security_access is not None:
        s["security_access"] = security_access
    if request is not None:
        s["request"] = request
    if expect is not None:
        s["expect"] = expect
    if expect_any:
        s["expect_any"] = expect_any
    if expect_len is not None:
        s["expect_len"] = expect_len
    if expect_no_response:
        s["expect_no_response"] = True
    if addressing != "physical":
        s["addressing"] = addressing
    if timeout_ms is not None:
        s["timeout_ms"] = timeout_ms
    if delay_after_ms is not None:
        s["delay_after_ms"] = delay_after_ms
    if save_payload_var is not None:
        s["save_payload_var"] = save_payload_var
    if write_modified_from is not None:
        s["write_modified_from"] = write_modified_from
    if restore_from_var is not None:
        s["restore_from_var"] = restore_from_var
    if verify_equals_var is not None:
        s["verify_equals_var"] = verify_equals_var
    if did_hex is not None:
        s["did_hex"] = did_hex
    if data_type is not None:
        s["data_type"] = data_type
    return s


def _build_steps_for_item(item: dict[str, Any]) -> list[dict[str, Any]]:
    kind = item["kind"]
    p = item.get("params") or {}

    if kind == "nrc22_speed":
        req = p["request"]
        exp = p["expect"]
        spd = p.get("speed_kmh", 50.0)
        steps = [_step("切扩展会话", request="1003", expect="5003", is_check=False)]
        if p.get("unlock"):
            # 车速超限窗口内 27 种子同样会被 NRC 0x22 拒绝，解锁仅作尽力（安全优先的项目才需要）
            steps.append(_step(f"{p['unlock']} 级解锁", security_access=p["unlock"],
                               is_check=False, optional=True))
        steps.append(_step(
            f"车速 {spd:.0f} km/h 下发 {req} -> {exp}",
            request=req,
            expect=exp,
            delay_after_ms=3000 if p.get("may_reset") else None,
        ))
        if p.get("restore_request"):
            steps.append(_step("防御性恢复", request=p["restore_request"], is_check=False))
        steps.append(_step("切回默认会话", request="1001", expect="5001", timeout_ms=1000, is_check=False))
        return steps

    if kind == "raw_nrc":
        return [_step(item["title"], request=p["request"],
                      expect=p.get("expect"), expect_any=p.get("expect_any"))]

    if kind == "raw_steps":
        return [_step(**s) for s in p.get("steps", [])]

    if kind == "session_default":
        return [_step("进入默认会话 10 01", request="1001", expect="5001", expect_len=6)]

    if kind == "session_extended":
        return [
            _step("进入扩展会话 10 03", request="1003", expect="5003", expect_len=6),
            _step("切回默认会话 10 01", request="1001", expect="5001", is_check=False),
        ]

    if kind == "active_session_f186":
        return [
            _step("切默认会话", request="1001", expect="5001", is_check=False),
            _step("默认会话读 0xF186 = 01", request="22F186", expect="62F18601", expect_len=4),
            _step("切扩展会话", request="1003", expect="5003", is_check=False),
            _step("扩展会话读 0xF186 = 03", request="22F186", expect="62F18603", expect_len=4),
            _step("切回默认会话", request="1001", expect="5001", is_check=False),
        ]

    if kind == "tester_present_pos":
        return [_step("TesterPresent 3E 00 -> 7E 00", request="3E00", expect="7E00", expect_len=2)]

    if kind == "tester_present_sprmib":
        return [_step("TesterPresent 3E 80 抑制正响应（无回复）",
                      request="3E80", expect_no_response=True, timeout_ms=250)]

    if kind == "sec_default_rejected":
        seed_sub = p.get("seed_sub", "03")
        return [
            _step("切默认会话", request="1001", expect="5001", is_check=False),
            _step(f"默认会话发 27 {seed_sub} -> NRC 0x7F",
                  request=f"27{seed_sub}", expect="7F277F"),
        ]

    if kind == "sec_unlock_verify":
        level = p.get("level", "app")
        seed_sub = p.get("seed_sub", "03")
        seed_size = int(p.get("seed_size", 12))
        zero_seed = "00" * seed_size
        steps = [
            _step("切扩展会话", request="1003", expect="5003", is_check=False),
            _step(f"执行 {level} 级安全解锁", security_access=level),
        ]
        if level != "develop":
            steps.append(_step(
                f"{level} 已解锁再取种子 (27 {seed_sub}) 返回全 0 ({seed_size}B)",
                request=f"27{seed_sub}", expect=f"67{seed_sub}{zero_seed}",
                expect_len=2 + seed_size,
            ))
        steps.append(_step("切回默认会话重新上锁", request="1001", expect="5001", is_check=False))
        return steps

    if kind == "sec_boot_in_ext_rejected":
        return [
            _step("切扩展会话", request="1003", expect="5003", is_check=False),
            _step("扩展会话发 Boot 取种子 27 11 -> NRC 0x7E",
                  request="2711", expect="7F277E"),
            _step("切回默认会话", request="1001", expect="5001", is_check=False),
        ]

    if kind == "sec_wrong_key_lockout":
        seed_sub = p.get("seed_sub", "03")
        key_sub = p.get("key_sub", "04")
        num_att = int(p.get("num_att_delay", 3))
        bad_key = "00" * 12
        steps = [_step("切扩展会话", request="1003", expect="5003", is_check=False)]
        for i in range(1, num_att + 1):
            steps.append(_step(f"第 {i} 次取种子 27 {seed_sub}", request=f"27{seed_sub}", expect=f"67{seed_sub}"))
            exp_nrc = "7F2736" if i == num_att else "7F2735"
            steps.append(_step(f"第 {i} 次错密钥 27 {key_sub} -> {exp_nrc}",
                               request=f"27{key_sub}{bad_key}", expect=exp_nrc))
        steps.append(_step(f"锁定延时内再取种子 27 {seed_sub} -> NRC 0x37",
                           request=f"27{seed_sub}", expect="7F2737"))
        return steps

    if kind == "service_28_comm_ctrl":
        # 按问卷支持的子功能生成步骤：先逐个下发支持的禁用类子功能，再用 28 00 恢复
        subs = p.get("subs") or ["01", "03", "00"]
        name_map = {"00": "恢复收发", "01": "禁止发送", "02": "禁止接收", "03": "禁止收发"}
        steps = [_step("切扩展会话", request="1003", expect="5003", is_check=False)]
        for sub in subs:
            if sub == "00":
                continue
            steps.append(_step(f"扩展会话{name_map.get(sub, '通讯控制')} 28 {sub} 01 -> 68 {sub}",
                               request=f"28{sub}01", expect=f"68{sub}"))
        if "00" in subs:
            steps.append(_step("扩展会话恢复收发 28 00 01 -> 68 00", request="280001", expect="6800"))
        steps.append(_step("切回默认会话", request="1001", expect="5001", is_check=False))
        return steps

    if kind == "service_85_dtc_setting":
        return [
            _step("切扩展会话", request="1003", expect="5003", is_check=False),
            _step("扩展会话关闭 DTC 设置 85 02 -> C5 02", request="8502", expect="C502"),
            _step("扩展会话开启 DTC 设置 85 01 -> C5 01", request="8501", expect="C501"),
            _step("切回默认会话", request="1001", expect="5001", is_check=False),
        ]

    if kind == "service_prog_only_rejected":
        sids = p.get("sids", ["36", "37", "38"])
        steps = [_step("切扩展会话", request="1003", expect="5003", is_check=False)]
        payloads = {"36": "360100", "37": "37", "38": "3801"}
        for sid in sids:
            req = payloads.get(sid, f"{sid}00")
            steps.append(_step(
                f"DoCAN 扩展会话发 0x{sid} -> NRC 0x11",
                request=req, expect=f"7F{sid}11",
            ))
        steps.append(_step("切回默认会话", request="1001", expect="5001", is_check=False))
        return steps

    if kind == "did_read":
        did = p["did"]
        length = int(p.get("length", 0))
        data_type = p.get("data_type", "Hex")
        steps = []
        if p.get("need_ext"):
            steps.append(_step("切扩展会话", request="1003", expect="5003", is_check=False))
        if p.get("unlock"):
            steps.append(_step(f"安全解锁 ({p['unlock']})", security_access=p["unlock"], is_check=False))
        steps.append(_step(
            f"读取 DID 0x{did} ({p.get('name', '')})",
            request=f"22{did}",
            expect=f"62{did}",
            expect_len=(3 + length) if length > 0 else None,
            did_hex=did,
            data_type=data_type,
        ))
        return steps

    if kind == "did_read_unsupported":
        did = p["did"]
        return [
            _step(f"读取不支持 $22 的 DID 0x{did} -> NRC 0x31",
                  request=f"22{did}", expect="7F2231"),
        ]

    if kind == "did_write_readonly_rejected":
        did = p["did"]
        length = max(1, int(p.get("length", 1)))
        dummy = "00" * length
        return [
            _step("切扩展会话", request="1003", expect="5003", is_check=False),
            _step("App 级解锁", security_access="app", is_check=False),
            _step(f"尝试写只读 DID 0x{did} -> NRC 0x31",
                  request=f"2E{did}{dummy}", expect="7F2E31"),
            _step("切回默认会话", request="1001", expect="5001", is_check=False),
        ]

    if kind == "did_write_session_rejected":
        did = p["did"]
        length = max(1, int(p.get("length", 1)))
        dummy = "00" * length
        return [
            _step("切扩展会话", request="1003", expect="5003", is_check=False),
            _step("App 级解锁", security_access="app", is_check=False),
            _step(f"扩展会话写编程专用 DID 0x{did} -> NRC 0x31",
                  request=f"2E{did}{dummy}", expect="7F2E31"),
            _step("切回默认会话", request="1001", expect="5001", is_check=False),
        ]

    if kind == "did_write_restore":
        did = p["did"]
        length = int(p.get("length", 1))
        data_type = p.get("data_type", "Hex")
        unlock = p.get("unlock") or "app"
        var_orig = f"orig_{did}"
        var_mod = f"mod_{did}"
        dummy = "00" * max(1, length)
        # 读 DID 在锁态被拒时，备份必须放在解锁之后，否则备份步骤本身会拿到 NRC 0x33
        read_needs_unlock = (not p.get("r_locked", True)) and bool(p.get("r_app") or p.get("r_imotion"))
        steps = [_step("切扩展会话", request="1003", expect="5003", is_check=False)]
        if read_needs_unlock and unlock:
            if not p.get("w_locked", False):
                steps.append(_step(f"未解锁写 DID 0x{did} -> NRC 0x33",
                                   request=f"2E{did}{dummy}", expect="7F2E33"))
            steps.append(_step(f"{unlock} 级解锁", security_access=unlock, is_check=False))
            steps.append(_step(f"备份 DID 0x{did} 原值", request=f"22{did}", expect=f"62{did}",
                               expect_len=3 + length, save_payload_var=var_orig, did_hex=did, data_type=data_type))
            need_unlock_before_write = False
        else:
            steps.append(_step(f"备份 DID 0x{did} 原值", request=f"22{did}", expect=f"62{did}",
                               expect_len=3 + length, save_payload_var=var_orig, did_hex=did, data_type=data_type))
            if not p.get("w_locked", False):
                steps.append(_step(f"未解锁写 DID 0x{did} -> NRC 0x33",
                                   request=f"2E{did}{dummy}", expect="7F2E33"))
            need_unlock_before_write = bool(unlock)
        if need_unlock_before_write:
            steps.append(_step(f"{unlock} 级解锁", security_access=unlock, is_check=False))
        steps.extend([
            _step(f"写入 DID 0x{did} 测试值", expect=f"6E{did}",
                  write_modified_from=var_orig, save_payload_var=var_mod,
                  did_hex=did, data_type=data_type),
            _step(f"回读 DID 0x{did} 核对写入值一致", request=f"22{did}",
                  expect=f"62{did}", expect_len=3 + length,
                  verify_equals_var=var_mod, did_hex=did, data_type=data_type),
            _step(f"恢复 DID 0x{did} 原值", expect=f"6E{did}",
                  restore_from_var=var_orig, did_hex=did, data_type=data_type),
            _step(f"回读 DID 0x{did} 确认原值已恢复", request=f"22{did}",
                  expect=f"62{did}", expect_len=3 + length,
                  verify_equals_var=var_orig, did_hex=did, data_type=data_type),
            _step("切回默认会话重新上锁", request="1001", expect="5001", is_check=False),
        ])
        return steps

    if kind == "rid_default_rejected":
        rid = p["rid"]
        sub = p.get("control_type", "01")
        req_tail = "00" * int(p.get("req_size", 0))
        return [
            _step("切默认会话", request="1001", expect="5001", is_check=False),
            _step(f"默认会话执行 RID 0x{rid} -> NRC 0x7F",
                  request=f"31{sub}{rid}{req_tail}",
                  expect="7F317F"),
        ]

    if kind == "rid_execute":
        rid = p["rid"]
        sub = p.get("control_type", "01")
        req_tail = "00" * int(p.get("req_size", 0))
        steps = [_step("切扩展会话", request="1003", expect="5003", is_check=False)]
        if p.get("unlock"):
            steps.append(_step(f"{p['unlock']} 级解锁", security_access=p["unlock"], is_check=False))
        steps.append(_step(f"执行 RID 0x{rid} (31 {sub} {rid})",
                           request=f"31{sub}{rid}{req_tail}", expect=f"71{sub}{rid}"))
        steps.append(_step("切回默认会话", request="1001", expect="5001", is_check=False))
        return steps

    if kind == "dem_19_01":
        return [_step("读取 DTC 数量 (19 01 FF)", request="1901FF", expect="5901", expect_len=6)]

    if kind == "dem_19_02":
        return [_step("读取 DTC 列表 (19 02 09)", request="190209", expect="5902", data_type="DTC_LIST")]

    if kind == "dem_19_0a":
        return [_step("读取支持的 DTC 列表 (19 0A)", request="190A", expect="590A", data_type="DTC_LIST")]

    if kind == "dem_14_clear":
        return [_step("清除诊断故障信息 (14 FF FF FF)", request="14FFFFFF", expect="54", delay_after_ms=300)]

    if kind == "ecu_reset":
        sub = p.get("sub", "01")
        wait_ms = int(p.get("wait_ms", 4000))
        return [
            _step("切扩展会话", request="1003", expect="5003", is_check=False),
            _step("App 级解锁", security_access="app", is_check=False),
            _step(f"执行 ECU Reset 11 {sub} -> 51 {sub}（等待 {wait_ms}ms 重启）",
                  request=f"11{sub}", expect=f"51{sub}", delay_after_ms=wait_ms),
            _step("重启后通讯恢复确认 (10 01 -> 50 01)", request="1001", expect="5001", timeout_ms=1000),
        ]

    if kind == "prog_session_check":
        wait_ms = int(p.get("wait_ms", 3000))
        return [
            _step("切扩展会话", request="1003", expect="5003", is_check=False),
            _step("扩展会话发 10 02 -> 50 02",
                  request="1002", expect="5002", delay_after_ms=500),
            _step("切回默认会话（确保退出编程会话回到 App）",
                  request="1001", expect="5001", timeout_ms=1000, delay_after_ms=wait_ms, is_check=False),
        ]

    if kind == "s3_timeout_check":
        wait_ms = int(p.get("wait_ms", 5500))
        steps = [
            _step("切扩展会话", request="1003", expect="5003", is_check=False),
            _step(f"App 级解锁后静默等待 {wait_ms}ms（超 S3Server=5000ms）",
                  security_access="app", delay_after_ms=wait_ms, is_check=False),
        ]
        if p.get("has_f186", True):
            steps.append(_step("S3 超时后读 0xF186 应自动回退默认会话 (01)",
                               request="22F186", expect="62F18601", expect_len=4))
        seed_sub = str(p.get("seed_sub") or "03").upper().zfill(2)
        steps.append(_step(f"S3 超时后发 27 {seed_sub} 应拒绝 (NRC 0x7F，确认已回默认会话并重新上锁)",
                           request=f"27{seed_sub}", expect="7F277F"))
        return steps

    if kind == "nvm_reset_persistence":
        did = p["did"]
        length = int(p.get("length", 1))
        data_type = p.get("data_type", "Hex")
        wait_ms = int(p.get("wait_ms", 4000))
        var_orig = f"persist_orig_{did}"
        var_mod = f"persist_mod_{did}"
        return [
            _step("切扩展会话", request="1003", expect="5003", is_check=False),
            _step(f"备份 DID 0x{did} 原值", request=f"22{did}", expect=f"62{did}",
                  expect_len=3 + length, save_payload_var=var_orig, did_hex=did, data_type=data_type),
            _step("App 级解锁", security_access="app", is_check=False),
            _step(f"写入 DID 0x{did} 持久性测试值", expect=f"6E{did}",
                  write_modified_from=var_orig, save_payload_var=var_mod,
                  did_hex=did, data_type=data_type),
            _step(f"执行硬件复位 11 01（等待 {wait_ms}ms 重启）",
                  request="1101", expect="5101", delay_after_ms=wait_ms),
            _step(f"重启后回读 DID 0x{did} 核对数据未丢失", request=f"22{did}",
                  expect=f"62{did}", expect_len=3 + length,
                  verify_equals_var=var_mod, did_hex=did, data_type=data_type, timeout_ms=1000),
            _step("切扩展会话准备恢复原值", request="1003", expect="5003", is_check=False),
            _step("App 级解锁准备恢复原值", security_access="app", is_check=False),
            _step(f"恢复 DID 0x{did} 原值", expect=f"6E{did}",
                  restore_from_var=var_orig, did_hex=did, data_type=data_type),
            _step(f"回读 DID 0x{did} 确认原值已恢复", request=f"22{did}",
                  expect=f"62{did}", expect_len=3 + length,
                  verify_equals_var=var_orig, did_hex=did, data_type=data_type),
            _step("切回默认会话", request="1001", expect="5001", is_check=False),
        ]

    raise ValueError(f"未知测试项类型：{kind}")


def generate_testcases(
    report_dir: str | Path,
    config_path: str | Path | None = None,
) -> tuple[Path, dict[str, Any]]:
    """阶段 2 入口：读取 <report_dir>/01_test_items.yaml -> 生成 02_testcases.yaml。"""
    out = Path(report_dir).resolve()
    items_path = out / "01_test_items.yaml"
    if not items_path.is_file():
        raise FileNotFoundError(f"未找到阶段 1 清单：{items_path}（请先运行 report plan）")

    with open(items_path, "r", encoding="utf-8") as f:
        plan = yaml.safe_load(f)

    cases = []
    for item in plan.get("items", []):
        enabled = bool(item.get("enabled", True))
        steps = _build_steps_for_item(item) if enabled else []
        case_obj = {
            "id": item["id"],
            "module": item["module"],
            "category": item.get("category", "positive"),
            "title": item["title"],
            "ref": item.get("ref", ""),
            "kind": item["kind"],
            "enabled": enabled,
            "skip_reason": item.get("skip_reason", ""),
            "exec_order": int(item.get("exec_order", 100)),
            "steps": steps,
        }
        if item.get("kind") == "nrc22_speed":
            case_obj["sim_speed_kmh"] = float((item.get("params") or {}).get("speed_kmh", 50.0))
        cases.append(case_obj)

    suite = {
        "meta": {
            **plan.get("meta", {}),
            "config_path": str(Path(config_path).resolve()) if config_path else "",
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "case_count": len(cases),
            "enabled_cases": sum(1 for c in cases if c["enabled"]),
            "total_steps": sum(len(c["steps"]) for c in cases),
        },
        "cases": cases,
    }

    tc_path = out / "02_testcases.yaml"
    with open(tc_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(suite, f, allow_unicode=True, sort_keys=False, width=120)

    return tc_path, suite
