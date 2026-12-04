"""阶段 1（report plan）：按 UDS 服务 + ISO 14229-1 NRC 顺序从诊断问卷生成待测项目清单（01_test_items.yaml + 01_test_items.md）。

分类与执行解耦：
- module 按 UDS 服务号分组（0x10 / 0x11 / 0x14 / 0x19 / 0x22 / 0x27 / 0x28 / 0x2E / 0x31 / 0x36_38 / 0x3E / 0x85 / general_nrc）；
- 每个服务单表展示并带「类型」列，行顺序固定：NRC → 功能寻址 → 抑制肯定响应 → 正向 → 时序与持久性；
- 每个服务的 NRC 严格按 ISO 14229-1 判定流程排序：
  11 → 7F → 13(最小长度) → 12 → 7E → 13(总长度) → 14 → 33 → 31 → 24 → 22 → 35 → 36 → 37 → 70 → 71 → 72 → 73；
- 每条 NRC 用例严格期望单一目标 NRC，不使用多选模糊放行；
- exec_order 控制实际执行顺序（普通项=100，持久性复位=890，ECU 复位/编程会话=900~920）。
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from .dem_cfg import DEM_CATEGORY_LABELS, DEM_MODULE_LABELS, DEM_MODULE_ORDER
from .questionnaire import QuestionnaireData, load_questionnaire

SERVICE_ORDER = [
    "0x10", "0x11", "0x14", "0x19", "0x21", "0x22", "0x27", "0x28",
    "0x2E", "0x2F", "0x31", "0x36_38", "0x3E", "0x85", "general_nrc",
    *DEM_MODULE_ORDER,
]

CATEGORY_ORDER = [
    "nrc",
    "functional",
    "sprmib",
    "positive",
    "timing_persistence",
]

CATEGORY_LABELS = {
    "nrc": "NRC",
    "functional": "功能寻址",
    "sprmib": "抑制肯定响应",
    "positive": "正向",
    "timing_persistence": "时序与持久性",
    **DEM_CATEGORY_LABELS,
}

# ISO 14229-1 (§7.5.5 + 各服务章节) 分服务 NRC 判定顺序表
SERVICE_NRC_ORDER: dict[str, list[str]] = {
    "0x10": ["13_MIN", "12", "7E", "13", "22"],
    "0x11": ["7F", "13_MIN", "12", "7E", "13", "33", "22"],
    "0x14": ["7F", "13_MIN", "13", "31", "22", "72"],
    "0x19": ["7F", "13_MIN", "12", "7E", "13", "31"],
    "0x22": ["7F", "13_MIN", "13", "31", "33", "22", "14"],
    "0x27": ["7F", "13_MIN", "12", "7E", "13", "22", "24", "37", "35", "36"],
    "0x28": ["7F", "13_MIN", "12", "7E", "13", "31", "22"],
    "0x2E": ["7F", "13_MIN", "31", "33", "13", "22", "72"],
    "0x31": ["7F", "13_MIN", "12", "7E", "31", "33", "13", "24", "22", "72"],
    "0x36_38": ["7F", "13_MIN", "13", "33", "31", "24", "22", "70", "73", "71", "72"],
    "0x3E": ["13_MIN", "12", "13"],
    "0x85": ["7F", "13_MIN", "12", "7E", "13", "31", "22"],
    "general_nrc": ["11"],
}

_DEFAULT_NRC_ORDER = [
    "11", "7F", "13_MIN", "12", "7E", "13", "31", "33", "24", "22", "14",
    "37", "35", "36", "70", "73", "71", "72",
]

_NRC_CODE_RE = re.compile(r"NRC\s*0?[xX]?([0-9A-Fa-f]{2})")

MODULE_LABELS = {
    "0x10": "0x10 会话控制 (DiagnosticSessionControl)",
    "0x11": "0x11 ECU 复位 (ECUReset)",
    "0x14": "0x14 清除故障信息 (ClearDiagnosticInformation)",
    "0x19": "0x19 读取故障信息 (ReadDTCInformation)",
    "0x21": "0x21 按局部标识读数据 (ReadDataByLocalIdentifier)",
    "0x22": "0x22 按标识读数据 (ReadDataByIdentifier)",
    "0x27": "0x27 安全访问 (SecurityAccess)",
    "0x28": "0x28 通讯控制 (CommunicationControl)",
    "0x2E": "0x2E 按标识写数据 (WriteDataByIdentifier)",
    "0x2F": "0x2F 输入输出控制 (InputOutputControl)",
    "0x31": "0x31 例程控制 (RoutineControl)",
    "0x36_38": "0x36/0x37/0x38 传输服务 (Transfer/FileTransfer)",
    "0x3E": "0x3E 在线保持 (TesterPresent)",
    "0x85": "0x85 控制 DTC 设置 (ControlDTCSetting)",
    "general_nrc": "通用负响应与功能寻址抑制 (General NRC & Functional)",
    **DEM_MODULE_LABELS,
}

_CALIBRATION_KEYWORDS = ("calibration", "标定")


def service_sort_key(module: str) -> tuple[int, str]:
    if module in SERVICE_ORDER:
        return (SERVICE_ORDER.index(module), module)
    return (len(SERVICE_ORDER), module)


def category_sort_key(category: str) -> tuple[int, str]:
    if category in CATEGORY_ORDER:
        return (CATEGORY_ORDER.index(category), category)
    return (len(CATEGORY_ORDER), category)


def nrc_sort_key(item: dict[str, Any]) -> tuple[int, int]:
    """按每个服务各自的 ISO 14229-1 标准 NRC 顺序排序（区分 13_MIN 最小长度 与 13 总长度）。"""
    if item.get("category") != "nrc":
        return (0, 0)
    mod = item.get("module", "")
    order = SERVICE_NRC_ORDER.get(mod, _DEFAULT_NRC_ORDER)
    title = item.get("title", "")
    is_prio = 1 if "优先级" in title else 0
    m = _NRC_CODE_RE.search(title)
    if not m:
        m = _NRC_CODE_RE.search(item.get("ref", ""))
    code = m.group(1).upper() if m else ""
    if code == "13" and "最小长度" in title:
        code = "13_MIN"
    idx = order.index(code) if code in order else len(order)
    return (idx, is_prio)


def _infer_project(q: QuestionnaireData, project: str | None) -> str:
    if project:
        return project.strip().upper()
    m = re.search(r"Questionnaire_([A-Za-z0-9]+)", q.filename, re.IGNORECASE)
    if m:
        return m.group(1).upper()
    return Path(q.path).parent.name.upper()


def build_test_items(q: QuestionnaireData, project: str | None = None) -> dict[str, Any]:
    """根据诊断问卷按 UDS 服务号 + ISO 14229-1 NRC 顺序构建测试项目清单。"""
    proj = _infer_project(q, project)
    raw_items: list[dict[str, Any]] = []
    # J02 确认无车速 NRC 0x22 要求；其他具备车速门限的项目默认启用（需配置 can_sim.speed）
    speed_nrc22_enabled = proj != "J02"
    speed_nrc22_skip = "" if speed_nrc22_enabled else f"{proj} 项目无车速 NRC 0x22 要求"

    def add(
        module: str,
        category: str,
        title: str,
        ref: str,
        kind: str,
        enabled: bool = True,
        skip_reason: str = "",
        exec_order: int = 100,
        params: dict[str, Any] | None = None,
    ):
        raw_items.append({
            "id": "",
            "module": module,
            "category": category,
            "category_label": CATEGORY_LABELS.get(category, category),
            "title": title,
            "ref": ref,
            "kind": kind,
            "enabled": enabled,
            "skip_reason": skip_reason,
            "exec_order": exec_order,
            "params": params or {},
        })

    sids = {s.sid for s in q.services}
    svc_by_sid: dict[str, list] = {}
    for s in q.services:
        svc_by_sid.setdefault(s.sid, []).append(s)

    sess_by_level = {s.level: s for s in q.sessions}
    def_s = sess_by_level.get(1)
    ext_s = sess_by_level.get(3)
    has_f186 = any(d.did == "F186" and d.support_22 for d in q.dids)

    # =========================================================================
    # 0x10 DiagnosticSessionControl
    # ISO 14229-1: 13(最小长度) -> 12 -> 7E -> 13(总长度) -> 22
    # =========================================================================
    if "10" in sids:
        add("0x10", "nrc", "NRC 0x13（最小长度）：短包 10 -> 7F 10 13",
            "0x10 NRC 13 (MinLen)", "raw_nrc",
            params={"request": "10", "expect": "7F1013"})
        add("0x10", "nrc", "NRC 0x12：不支持的子功能 (10 7F -> 7F 10 12)",
            "0x10 NRC 12", "raw_nrc",
            params={"request": "107F", "expect": "7F1012"})
        add("0x10", "nrc", "NRC 0x12 优先级校验：10 7F 00（ISO 14229: 12 > 总长度 13 -> 7F 10 12）",
            "0x10 NRC 12>13", "raw_nrc",
            params={"request": "107F00", "expect": "7F1012"})
        if any(s.sub == "02" and not s.def_sess for s in svc_by_sid["10"]):
            add("0x10", "nrc", "NRC 0x7E：默认会话禁止直接切编程会话 (10 02 -> 7F 10 7E)",
                "0x10 02 (Def=N)", "raw_steps",
                params={"steps": [
                    {"name": "切默认会话", "request": "1001", "expect": "5001", "is_check": False},
                    {"name": "默认会话发 10 02 -> NRC 0x7E", "request": "1002", "expect": "7F107E"},
                ]})
        add("0x10", "nrc", "NRC 0x13（总长度）：长包 10 01 00 -> 7F 10 13",
            "0x10 NRC 13 (TotalLen)", "raw_nrc",
            params={"request": "100100", "expect": "7F1013"})
        add("0x10", "nrc", "NRC 0x22：车速超限 (50 km/h) 拒绝切编程会话 (10 02 -> 7F 10 22)",
            "0x10 NRC 22 (Speed > 3 km/h)", "nrc22_speed",
            enabled=speed_nrc22_enabled, skip_reason=speed_nrc22_skip,
            exec_order=925,
            params={"request": "1002", "expect": "7F1022", "speed_kmh": 50.0, "may_reset": True})

        add("0x10", "functional", "功能寻址 10 01 / 10 03 连通性",
            "0x10 (P/F)", "raw_steps",
            params={"steps": [
                {"name": "功能寻址 10 01 -> 50 01", "request": "1001", "expect": "5001", "addressing": "functional"},
                {"name": "功能寻址 10 03 -> 50 03", "request": "1003", "expect": "5003", "addressing": "functional"},
                {"name": "切回默认会话 10 01", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x10", "sprmib", "SPRMIB 抑制肯定响应 (10 81 / 10 83 -> 无响应)",
            "0x10 (SPRMIB=Y)", "raw_steps",
            params={"steps": [
                {"name": "10 81 抑制肯定响应（无回复）", "request": "1081", "expect_no_response": True, "timeout_ms": 250},
                {"name": "10 83 抑制肯定响应（无回复）", "request": "1083", "expect_no_response": True, "timeout_ms": 250},
                {"name": "切回默认会话 10 01", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x10", "positive", "默认会话切换 (10 01) 与 P2/P2* 参数回显",
            "0x10 01 / DcmDspSession", "session_default",
            params={"p2_ms": def_s.p2_ms if def_s else 50, "p2star_ms": def_s.p2star_ms if def_s else 5000})
        add("0x10", "positive", "扩展会话切换 (10 03) 与 P2/P2* 参数回显",
            "0x10 03 / DcmDspSession", "session_extended",
            params={"p2_ms": ext_s.p2_ms if ext_s else 50, "p2star_ms": ext_s.p2star_ms if ext_s else 5000})
        if has_f186:
            add("0x10", "positive", "活动会话 DID 0xF186 一致性校验（默认=01，扩展=03）",
                "0x10 / DID 0xF186", "active_session_f186")
        if any(s.sub == "02" and s.ext_sess for s in svc_by_sid["10"]):
            add("0x10", "positive", "扩展会话切编程会话 10 02 并切回默认会话（末尾执行）",
                "0x10 02 (Ext=Y)", "prog_session_check",
                exec_order=920, params={"wait_ms": 3000})
        app_seed_sub = "03" if any(s.sub == "03" for s in svc_by_sid.get("27", [])) else "01"
        add("0x10", "timing_persistence", "S3 会话超时校验（扩展+解锁后静默 5.5s 自动回默认会话并重新上锁）",
            "0x10 S3Server=5000ms", "s3_timeout_check",
            params={"wait_ms": 5500, "has_f186": has_f186, "seed_sub": app_seed_sub})

    # =========================================================================
    # 0x11 ECUReset
    # ISO 14229-1: 7F -> 13(最小长度) -> 12 -> 13(总长度) -> 33 -> 22
    # =========================================================================
    if "11" in sids:
        subs_11 = {s.sub for s in svc_by_sid["11"]}
        r11 = next((s for s in svc_by_sid["11"] if s.sub == "01"), svc_by_sid["11"][0])
        if not r11.def_sess:
            add("0x11", "nrc", "NRC 0x7F：默认会话禁止 0x11 复位 (11 01 -> 7F 11 7F)",
                "0x11 (Def=N)", "raw_steps",
                params={"steps": [
                    {"name": "切默认会话", "request": "1001", "expect": "5001", "is_check": False},
                    {"name": "默认会话发 11 01 -> NRC 0x7F", "request": "1101", "expect": "7F117F"},
                ]})
        add("0x11", "nrc", "NRC 0x13（最小长度）：短包 11 -> 7F 11 13",
            "0x11 NRC 13 (MinLen)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "App 级解锁", "security_access": "app", "is_check": False},
                {"name": "短包 11 -> NRC 0x13", "request": "11", "expect": "7F1113"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x11", "nrc", "NRC 0x12：不支持的子功能 (11 7F -> 7F 11 12)",
            "0x11 NRC 12", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "App 级解锁", "security_access": "app", "is_check": False},
                {"name": "发 11 7F -> NRC 0x12", "request": "117F", "expect": "7F1112"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x11", "nrc", "NRC 0x13（总长度）：长包 11 01 00 -> 7F 11 13",
            "0x11 NRC 13 (TotalLen)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "App 级解锁", "security_access": "app", "is_check": False},
                {"name": "长包 11 01 00 -> NRC 0x13", "request": "110100", "expect": "7F1113"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        if not r11.locked:
            add("0x11", "nrc", "NRC 0x33：扩展会话未解锁禁止 0x11 复位 (11 01 -> 7F 11 33)",
                "0x11 (Locked=N)", "raw_steps",
                params={"steps": [
                    {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                    {"name": "未解锁发 11 01 -> NRC 0x33", "request": "1101", "expect": "7F1133"},
                    {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
                ]})
        add("0x11", "nrc", "NRC 0x22：车速超限 (50 km/h) 拒绝 ECU 复位 (11 01 -> 7F 11 22)",
            "0x11 NRC 22 (Speed > 3 km/h)", "nrc22_speed",
            enabled=speed_nrc22_enabled, skip_reason=speed_nrc22_skip,
            exec_order=894,
            params={"request": "1101", "expect": "7F1122", "speed_kmh": 50.0, "unlock": "app", "may_reset": True})
        if "01" in subs_11:
            add("0x11", "sprmib", "SPRMIB 抑制肯定响应 (11 81 无响应复位并恢复通讯，末尾执行)",
                "0x11 01 (SPRMIB=Y)", "raw_steps", exec_order=915,
                params={"steps": [
                    {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                    {"name": "App 级解锁", "security_access": "app", "is_check": False},
                    {"name": "发 11 81 抑制肯定响应（无回复并复位）", "request": "1181",
                     "expect_no_response": True, "timeout_ms": 300, "delay_after_ms": 4000},
                    {"name": "重启后通讯恢复确认 (10 01 -> 50 01)", "request": "1001", "expect": "5001", "timeout_ms": 1000},
                ]})
            add("0x11", "positive", "0x11 01 硬件复位执行与重启恢复通讯（末尾执行）",
                "0x11 01", "ecu_reset", exec_order=900,
                params={"sub": "01", "label": "Hardware Reset", "wait_ms": 4000})
        if "02" in subs_11:
            add("0x11", "positive", "0x11 02 KL15 复位执行与重启恢复通讯（末尾执行）",
                "0x11 02", "ecu_reset", exec_order=910,
                params={"sub": "02", "label": "KL15 Reset", "wait_ms": 4000})

    # =========================================================================
    # 0x14 ClearDiagnosticInformation (无子功能)
    # ISO 14229-1: 13(最小长度) -> 13(总长度) -> 31 -> 22 -> 72
    # =========================================================================
    if "14" in sids:
        add("0x14", "nrc", "NRC 0x13（最小长度）：短包 14 FF -> 7F 14 13",
            "0x14 NRC 13 (MinLen)", "raw_nrc",
            params={"request": "14FF", "expect": "7F1413"})
        # ISO 14229-1:2020 支持 4B 或 5B（可选 MemorySelection），6B 才必报长度错
        add("0x14", "nrc", "NRC 0x13（总长度）：长包 14 FF FF FF 00 00 (6B) -> 7F 14 13",
            "0x14 NRC 13 (TotalLen)", "raw_nrc",
            params={"request": "14FFFFFF0000", "expect": "7F1413"})
        add("0x14", "nrc", "NRC 0x31：不支持的 DTC 组号 (14 12 34 56 -> 7F 14 31)",
            "0x14 NRC 31", "raw_nrc",
            params={"request": "14123456", "expect": "7F1431"})
        add("0x14", "nrc", "NRC 0x22：清故障前提条件不满足",
            "0x14 NRC 22", "raw_nrc",
            enabled=False, skip_reason="需构造不允许清除 DTC 的外部车辆条件",
            params={"request": "14FFFFFF", "expect": "7F1422"})
        add("0x14", "nrc", "NRC 0x72：清故障写 NVM 失败 (GeneralProgrammingFailure)",
            "0x14 NRC 72", "raw_nrc",
            enabled=False, skip_reason="需 NVM 硬件故障注入，常规台架不触发",
            params={"request": "14FFFFFF", "expect": "7F1472"})
        add("0x14", "functional", "功能寻址清除诊断故障信息 (0x7DF 14 FF FF FF -> 54)",
            "0x14 (P/F)", "raw_steps",
            params={"steps": [
                {"name": "功能寻址 14 FF FF FF -> 54", "request": "14FFFFFF", "expect": "54",
                 "addressing": "functional", "delay_after_ms": 300},
            ]})
        add("0x14", "positive", "物理寻址清除全部诊断故障信息 (14 FF FF FF -> 54)",
            "0x14", "dem_14_clear")

    # =========================================================================
    # 0x19 ReadDTCInformation
    # ISO 14229-1: 13(最小长度) -> 12 -> 13(总长度) -> 31
    # =========================================================================
    if "19" in sids:
        subs_19 = {s.sub for s in svc_by_sid["19"]}
        add("0x19", "nrc", "NRC 0x13（最小长度）：短包 19 -> 7F 19 13",
            "0x19 NRC 13 (MinLen)", "raw_nrc",
            params={"request": "19", "expect": "7F1913"})
        add("0x19", "nrc", "NRC 0x12：不支持的子功能 (19 7F -> 7F 19 12)",
            "0x19 NRC 12", "raw_nrc",
            params={"request": "197F", "expect": "7F1912"})
        add("0x19", "nrc", "NRC 0x13（总长度）：缺掩码 19 02 / 长包 19 02 09 00 -> 7F 19 13",
            "0x19 NRC 13 (TotalLen)", "raw_steps",
            params={"steps": [
                {"name": "缺掩码 19 02 -> NRC 0x13", "request": "1902", "expect": "7F1913"},
                {"name": "多字节 19 02 09 00 -> NRC 0x13", "request": "19020900", "expect": "7F1913"},
            ]})
        if "04" in subs_19 or "06" in subs_19:
            add("0x19", "nrc", "NRC 0x31：查询不存在的 DTC 快照/扩展数据 (19 04/06 123456 FF -> 7F 19 31)",
                "0x19 04/06 NRC 31", "raw_steps",
                params={"steps": [
                    {"name": "19 04 不存在 DTC -> NRC 0x31", "request": "1904123456FF", "expect": "7F1931"},
                    {"name": "19 06 不存在 DTC -> NRC 0x31", "request": "1906123456FF", "expect": "7F1931"},
                ]})
        if "01" in subs_19:
            add("0x19", "positive", "0x19 01 读取当前故障数量 (19 01 FF -> 59 01)",
                "0x19 01", "dem_19_01")
        if "02" in subs_19:
            add("0x19", "positive", "0x19 02 读取当前/历史 DTC 列表 (19 02 09，联动 dtc_map)",
                "0x19 02", "dem_19_02")
        if "0A" in subs_19:
            add("0x19", "positive", "0x19 0A 读取支持的所有 DTC 列表 (19 0A -> 59 0A)",
                "0x19 0A", "dem_19_0a")

    # =========================================================================
    # 0x22 ReadDataByIdentifier (无子功能)
    # ISO 14229-1: 13(最小长度) -> 13(总长度/奇数) -> 14 -> 33 -> 31 -> 22
    # =========================================================================
    if "22" in sids or q.dids:
        add("0x22", "nrc", "NRC 0x13（最小长度）：短包 22 / 22 F1 -> 7F 22 13",
            "0x22 NRC 13 (MinLen)", "raw_steps",
            params={"steps": [
                {"name": "短包 22 -> NRC 0x13", "request": "22", "expect": "7F2213"},
                {"name": "奇数长度 22 F1 -> NRC 0x13", "request": "22F1", "expect": "7F2213"},
            ]})
        readable_dids = [d for d in sorted(q.dids, key=lambda x: x.length, reverse=True) if d.support_22]
        if readable_dids:
            max_did_count = 5  # OEM/idia 0x22 单次最大 DID 数（ov_dia_did_lookup_table.cpp）
            over_limit_dids = "".join((d.did for d in (readable_dids * (max_did_count + 1))[:max_did_count + 1]))
            add("0x22", "nrc", f"NRC 0x13（总长度）：单次请求超过 {max_did_count} DID 上限（发 {max_did_count + 1} 个 DID -> 7F 22 13）",
                "0x22 NRC 13 (TotalLen)", "raw_nrc",
                params={"request": f"22{over_limit_dids}", "expect": "7F2213"})
            max_did_len = readable_dids[0].length
            max_resp_bytes = max_did_count * (max_did_len + 2)
            nrc14_reachable = max_resp_bytes > 4094
            combo = "".join((d.did for d in (readable_dids * max_did_count)[:max_did_count]))
            add("0x22", "nrc", "NRC 0x14：多 DID 拼接响应长度超限 (ResponseTooLong -> 7F 22 14)",
                "0x22 NRC 14", "raw_nrc",
                enabled=nrc14_reachable,
                skip_reason="" if nrc14_reachable else (
                    f"单次最多 {max_did_count} DID × 最大 DID({max_did_len}B+2B) = {max_resp_bytes}B < 4094B TX 缓冲区，NRC 0x14 物理不可达"
                ),
                params={"request": f"22{combo}", "expect": "7F2214"})
        add("0x22", "nrc", "NRC 0x33：受安全保护 DID 在锁态读取拒绝",
            "0x22 NRC 33", "raw_nrc",
            enabled=False, skip_reason="当前问卷可读 DID 在 Locked 态均开放读取，暂无锁态拒读 DID",
            params={"request": "22F190", "expect": "7F2233"})
        add("0x22", "nrc", "NRC 0x31：读取不存在的 DID (22 FF FE -> 7F 22 31)",
            "0x22 NRC 31", "raw_nrc",
            params={"request": "22FFFE", "expect": "7F2231"})
        add("0x22", "nrc", "NRC 0x22：读 DID 前提条件不满足",
            "0x22 NRC 22", "raw_nrc",
            enabled=False, skip_reason="需构造特定外部条件不满足场景",
            params={"request": "22F190", "expect": "7F2222"})
        for d in q.dids:
            if d.support_22:
                need_ext = (not d.r_def) and d.r_ext
                unlock_lvl = None
                if not d.r_locked:
                    if d.r_app:
                        unlock_lvl = "app"
                    elif d.r_imotion:
                        unlock_lvl = "develop"
                add("0x22", "positive", f"读 DID 0x{d.did} {d.name} ({d.length}B, {d.data_type})",
                    f"DID 0x{d.did} ({d.data_source})", "did_read",
                    params={
                        "did": d.did, "name": d.name, "length": d.length,
                        "data_type": d.data_type, "data_source": d.data_source,
                        "default_value": d.default_value,
                        "need_ext": need_ext, "unlock": unlock_lvl,
                    })
            else:
                add("0x22", "nrc", f"NRC 0x31：不可读 DID 0x{d.did} {d.name} 读拒绝校验 (22 {d.did} -> 7F 22 31)",
                    f"DID 0x{d.did} (Support $22=No)", "did_read_unsupported",
                    params={"did": d.did, "name": d.name})

    # =========================================================================
    # 0x27 SecurityAccess
    # ISO 14229-1: 7F -> 13(最小长度) -> 12 -> 7E -> 13(总长度) -> 24 -> 22 -> 35 -> 36 -> 37
    # =========================================================================
    if "27" in sids:
        sec_subs = {s.sub for s in svc_by_sid["27"]}
        sec_by_name = {s.name.lower(): s for s in q.securities}
        seed_sub = "03" if "03" in sec_subs else "01"
        key_sub = f"{int(seed_sub, 16) + 1:02X}"
        app_spec = next((s for s in q.securities if "app" in s.name.lower()), None)
        app_seed_sz = app_spec.seed_size if app_spec else 12
        app_key_sz = app_spec.key_size if app_spec else 12

        seed_rows = [s for s in svc_by_sid["27"] if s.sub == seed_sub]
        if not any(s.def_sess for s in seed_rows):
            add("0x27", "nrc", f"NRC 0x7F：默认会话禁止 0x27 安全访问 (27 {seed_sub} -> 7F 27 7F)",
                "0x27 (Default=N)", "sec_default_rejected",
                params={"seed_sub": seed_sub})
        add("0x27", "nrc", "NRC 0x13（最小长度）：短包 27 -> 7F 27 13",
            "0x27 NRC 13 (MinLen)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "短包 27 -> NRC 0x13", "request": "27", "expect": "7F2713"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x27", "nrc", "NRC 0x12：不支持的子功能 (27 7F -> 7F 27 12)",
            "0x27 NRC 12", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "发 27 7F -> NRC 0x12", "request": "277F", "expect": "7F2712"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        if "11" in sec_subs and not any(s.sub == "11" and s.ext_sess for s in svc_by_sid["27"]):
            add("0x27", "nrc", "NRC 0x7E：扩展会话禁止 Boot 级取种子 (27 11 -> 7F 27 7E)",
                "0x27 11 (Ext=N, Prog=Y)", "sec_boot_in_ext_rejected")
        add("0x27", "nrc", f"NRC 0x13（总长度）：长包 27 {seed_sub} 00 与取种子后错长度密钥 27 {key_sub} 00 -> 7F 27 13",
            "0x27 NRC 13 (TotalLen)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": f"长包 27 {seed_sub} 00 -> NRC 0x13", "request": f"27{seed_sub}00", "expect": "7F2713"},
                {"name": f"先取种子 27 {seed_sub}", "request": f"27{seed_sub}", "expect": f"67{seed_sub}", "is_check": False},
                {"name": f"错长度密钥 27 {key_sub} 00 -> NRC 0x13", "request": f"27{key_sub}00", "expect": "7F2713"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x27", "nrc", f"NRC 0x24：未取种子直接发密钥 (27 {key_sub} <{app_key_sz}B> -> 7F 27 24)",
            "0x27 NRC 24", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": f"未取种子直接发 27 {key_sub} -> NRC 0x24",
                 "request": f"27{key_sub}{'00' * app_key_sz}", "expect": "7F2724"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x27", "nrc", "NRC 0x22：安全访问前提条件不满足",
            "0x27 NRC 22", "raw_nrc",
            enabled=False, skip_reason="需构造不允许安全访问的外部前提条件",
            params={"request": f"27{seed_sub}", "expect": "7F2722"})
        if "03" in sec_subs or any("app" in k for k in sec_by_name):
            add("0x27", "nrc", "NRC 0x35：单次错误密钥拒绝 + 立即正常解锁清零计数（无损）",
                "0x27 NRC 35", "raw_steps",
                params={"steps": [
                    {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                    {"name": f"取种子 27 {seed_sub}", "request": f"27{seed_sub}", "expect": f"67{seed_sub}", "is_check": False},
                    {"name": f"发 1 次错密钥 27 {key_sub} -> NRC 0x35",
                     "request": f"27{key_sub}{'00' * app_key_sz}", "expect": "7F2735"},
                    {"name": "立即正常解锁清零错误计数", "security_access": "app"},
                    {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
                ]})
            add("0x27", "positive", f"App 级安全解锁 (27 {seed_sub}/{key_sub}) + 已解锁再取种子返回全 0",
                f"0x27 {seed_sub}/{key_sub}", "sec_unlock_verify",
                params={"level": "app", "seed_sub": seed_sub, "seed_size": app_seed_sz})
        if "61" in sec_subs or any("develop" in k for k in sec_by_name):
            dev_spec = next((s for s in q.securities if "develop" in s.name.lower()), None)
            add("0x27", "positive", "Develop 级安全解锁 (27 61/62)",
                "0x27 61/62", "sec_unlock_verify",
                params={"level": "develop", "seed_sub": "61",
                        "seed_size": dev_spec.seed_size if dev_spec else 16})
        delay_s = app_spec.delay_time_s if app_spec else 600
        num_att = app_spec.num_att_delay if app_spec else 3
        add("0x27", "nrc", f"NRC 0x36/0x37：连续 {num_att} 次错密钥超次锁定验证 (延时 {delay_s}s)",
            "0x27 NRC 36/37", "sec_wrong_key_lockout",
            enabled=False,
            skip_reason=f"连续 {num_att} 次错密钥后 ECU 锁定 {delay_s}s，默认关闭；专门测延时锁时再开启",
            params={"level": "app", "seed_sub": seed_sub, "key_sub": key_sub,
                    "num_att_delay": num_att, "delay_time_s": delay_s})

    # =========================================================================
    # 0x28 CommunicationControl
    # ISO 14229-1: 7F -> 13(最小长度) -> 12 -> 13(总长度) -> 31 -> 22
    # =========================================================================
    if "28" in sids:
        subs_28 = {s.sub for s in svc_by_sid["28"]}
        # 按问卷实际支持的子功能选取请求，不绑定具体项目的子功能组合
        req_sub28 = next((x for x in ("01", "03", "02", "00") if x in subs_28), "00")
        disable_subs28 = [x for x in ("01", "03", "02") if x in subs_28]
        if not any(s.def_sess for s in svc_by_sid["28"]):
            add("0x28", "nrc", f"NRC 0x7F：默认会话禁止 0x28 通讯控制 (28 {req_sub28} 01 -> 7F 28 7F)",
                "0x28 (Def=N)", "raw_steps",
                params={"steps": [
                    {"name": "切默认会话", "request": "1001", "expect": "5001", "is_check": False},
                    {"name": f"默认会话发 28 {req_sub28} 01 -> NRC 0x7F", "request": f"28{req_sub28}01", "expect": "7F287F"},
                ]})
        add("0x28", "nrc", "NRC 0x13（最小长度）：短包 28 -> 7F 28 13",
            "0x28 NRC 13 (MinLen)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "短包 28 -> NRC 0x13", "request": "28", "expect": "7F2813"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x28", "nrc", "NRC 0x12：不支持的子功能 (28 7F 01 -> 7F 28 12)",
            "0x28 NRC 12", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "发 28 7F 01 -> NRC 0x12", "request": "287F01", "expect": "7F2812"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x28", "nrc", "NRC 0x13（总长度）：缺字节 28 00 / 长包 28 00 01 00 -> 7F 28 13",
            "0x28 NRC 13 (TotalLen)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "缺字节 28 00 -> NRC 0x13", "request": "2800", "expect": "7F2813"},
                {"name": "长包 28 00 01 00 -> NRC 0x13", "request": "28000100", "expect": "7F2813"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x28", "nrc", "NRC 0x31：非法通讯类型 (28 00 FF -> 7F 28 31)",
            "0x28 NRC 31", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "非法通讯类型 28 00 FF -> NRC 0x31", "request": "2800FF", "expect": "7F2831"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        nrc22_params = {"request": f"28{req_sub28}01", "expect": "7F2822", "speed_kmh": 50.0}
        if "00" in subs_28:
            nrc22_params["restore_request"] = "280001"
        add("0x28", "nrc", f"NRC 0x22：车速超限 (50 km/h) 拒绝通讯控制 (28 {req_sub28} 01 -> 7F 28 22)",
            "0x28 NRC 22 (Speed > 3 km/h)", "nrc22_speed",
            enabled=speed_nrc22_enabled, skip_reason=speed_nrc22_skip,
            params=nrc22_params)
        func_steps = [{"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                      {"name": f"功能寻址 28 {req_sub28} 01 -> 68 {req_sub28}",
                       "request": f"28{req_sub28}01", "expect": f"68{req_sub28}", "addressing": "functional"}]
        if "00" in subs_28:
            func_steps.append({"name": "功能寻址 28 00 01 -> 68 00",
                               "request": "280001", "expect": "6800", "addressing": "functional"})
        func_steps.append({"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False})
        add("0x28", "functional", f"功能寻址 28 {req_sub28} 01 与 28 00 01 恢复",
            "0x28 (P/F)", "raw_steps", params={"steps": func_steps})
        add("0x28", "sprmib", "SPRMIB 抑制肯定响应 (28 80 01 -> 无响应)",
            "0x28 (SPRMIB=Y)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "28 80 01 抑制肯定响应（无回复）", "request": "288001", "expect_no_response": True, "timeout_ms": 250},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        pos_subs = disable_subs28 + (["00"] if "00" in subs_28 else [])
        pos_title = "扩展会话 " + " / ".join(f"28 {s} 01" for s in disable_subs28)
        if "00" in subs_28:
            pos_title += " 与 28 00 01 恢复"
        add("0x28", "positive", pos_title,
            "0x28 " + "/".join(pos_subs), "service_28_comm_ctrl",
            params={"subs": pos_subs})

    # =========================================================================
    # 0x2E WriteDataByIdentifier (无子功能)
    # ISO 14229-1: 7F -> 13(最小长度) -> 13(总长度) -> 33 -> 31 -> 22 -> 72
    # =========================================================================
    if "2E" in sids or any(d.support_2e for d in q.dids):
        writable_app = next((d for d in q.dids if d.support_2e and d.w_ext and d.w_app), None)
        sample_did = writable_app.did if writable_app else "F190"
        sample_len = writable_app.length if writable_app else 17

        if not any(s.def_sess for s in svc_by_sid.get("2E", [])):
            add("0x2E", "nrc", f"NRC 0x7F：默认会话禁止 0x2E 写入 (2E {sample_did} -> 7F 2E 7F)",
                "0x2E (Def=N)", "raw_steps",
                params={"steps": [
                    {"name": "切默认会话", "request": "1001", "expect": "5001", "is_check": False},
                    {"name": f"默认会话写 0x{sample_did} -> NRC 0x7F",
                     "request": f"2E{sample_did}{'00' * sample_len}", "expect": "7F2E7F"},
                ]})
        add("0x2E", "nrc", "NRC 0x13（最小长度）：短包 2E / 2E F1 -> 7F 2E 13",
            "0x2E NRC 13 (MinLen)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "App 级解锁", "security_access": "app", "is_check": False},
                {"name": "短包 2E -> NRC 0x13", "request": "2E", "expect": "7F2E13"},
                {"name": "短包 2E F1 -> NRC 0x13", "request": "2EF1", "expect": "7F2E13"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x2E", "nrc", f"NRC 0x13（总长度）：写入长度不匹配 2E {sample_did} ({sample_len + 1}B) -> 7F 2E 13",
            "0x2E NRC 13 (TotalLen)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "App 级解锁", "security_access": "app", "is_check": False},
                {"name": f"错长度写 0x{sample_did} -> NRC 0x13",
                 "request": f"2E{sample_did}{'00' * (sample_len + 1)}", "expect": "7F2E13"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        if not any(s.locked for s in svc_by_sid.get("2E", [])):
            add("0x2E", "nrc", f"NRC 0x33：扩展会话未解锁禁止写 DID 0x{sample_did} (2E {sample_did} -> 7F 2E 33)",
                "0x2E NRC 33 (Locked=N)", "raw_steps",
                params={"steps": [
                    {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                    {"name": f"未解锁写 0x{sample_did} -> NRC 0x33",
                     "request": f"2E{sample_did}{'00' * sample_len}", "expect": "7F2E33"},
                    {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
                ]})
        add("0x2E", "nrc", "NRC 0x31：写入不存在的 DID (2E FF FE 00 -> 7F 2E 31)",
            "0x2E NRC 31", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "App 级解锁", "security_access": "app", "is_check": False},
                {"name": "写不存在 DID 0xFFFE -> NRC 0x31", "request": "2EFFFE00", "expect": "7F2E31"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        ro_sample = next((d for d in q.dids if d.support_22 and not d.support_2e and d.length <= 16), None)
        if ro_sample:
            add("0x2E", "nrc", f"NRC 0x31：只读 DID 0x{ro_sample.did} {ro_sample.name} 禁止写入 (7F 2E 31)",
                f"DID 0x{ro_sample.did} (Support $2E=No)", "did_write_readonly_rejected",
                params={"did": ro_sample.did, "name": ro_sample.name, "length": ro_sample.length})
        add("0x2E", "nrc", "NRC 0x22：写入 DID 前提条件不满足",
            "0x2E NRC 22", "raw_nrc",
            enabled=False, skip_reason="需构造不允许写入的外部车辆条件",
            params={"request": f"2E{sample_did}{'00' * sample_len}", "expect": "7F2E22"})
        add("0x2E", "nrc", "NRC 0x72：NVM 写入失败 (GeneralProgrammingFailure)",
            "0x2E NRC 72", "raw_nrc",
            enabled=False, skip_reason="需 NVM/Flash 硬件故障注入，常规台架不触发",
            params={"request": f"2E{sample_did}{'00' * sample_len}", "expect": "7F2E72"})

        persist_candidates = []
        # 问卷 remark 声明"DebugMode=0x00 时 2E 返回 NRC22"的 DID，写入依赖先切 Dem Debug Mode
        debug_mode_did = next(
            (x.did for x in q.dids if x.support_2e and "debug mode" in x.name.lower()), None)
        for d in q.dids:
            if not d.support_2e:
                continue
            if not d.w_ext:
                add("0x2E", "nrc", f"NRC 0x31：编程专用写 DID 0x{d.did} {d.name} 扩展会话写拒绝校验 (7F 2E 31)",
                    f"DID 0x{d.did} (Ext 2E=No)", "did_write_session_rejected",
                    params={"did": d.did, "name": d.name, "length": d.length})
                continue
            unlock_lvl = "app" if d.w_app else ("develop" if d.w_imotion else None)
            if not d.support_22:
                add("0x2E", "positive", f"写 DID 0x{d.did} {d.name}（无 $22 回读，跳过自动改写）",
                    f"DID 0x{d.did}", "did_write_restore",
                    enabled=False, skip_reason="不支持 $22 读取，无法自动备份恢复原值",
                    params={"did": d.did, "name": d.name, "length": d.length,
                            "data_type": d.data_type, "unlock": unlock_lvl})
                continue
            dep_skip = ""
            if (debug_mode_did and d.did != debug_mode_did
                    and "debugmode=0x00" in (d.remark or "").lower().replace(" ", "")
                    and "nrc22" in (d.remark or "").lower().replace(" ", "")):
                dep_skip = (f"依赖 Dem Debug Mode=0x01（先写 DID 0x{debug_mode_did}=01）；"
                            f"DebugMode=0x00 时 2E 返回 NRC 0x22，默认跳过，补前置步骤后可启用")
            add("0x2E", "positive",
                f"写 DID 0x{d.did} {d.name} ({d.length}B, {unlock_lvl or 'locked'}解锁: NRC33锁态拒绝→写→回读→恢复原值)",
                f"DID 0x{d.did} ({d.data_source})", "did_write_restore",
                enabled=not dep_skip, skip_reason=dep_skip,
                params={
                    "did": d.did, "name": d.name, "length": d.length,
                    "data_type": d.data_type, "unlock": unlock_lvl,
                    "w_locked": d.w_locked,
                    "r_locked": d.r_locked, "r_app": d.r_app, "r_imotion": d.r_imotion,
                })
            if d.data_source.lower() == "nvmdid" and d.w_app and d.length <= 4:
                persist_candidates.append(d)

        if persist_candidates:
            pick = persist_candidates[0]
            add("0x2E", "timing_persistence",
                f"NVM 复位持久性校验：写 DID 0x{pick.did} {pick.name} → 11 01 复位重启 → 回读确认持久 → 恢复原值（末尾执行）",
                f"DID 0x{pick.did} (NvmDid Persistence)", "nvm_reset_persistence",
                exec_order=890,
                params={"did": pick.did, "name": pick.name, "length": pick.length,
                        "data_type": pick.data_type, "wait_ms": 4000})

    # =========================================================================
    # 0x31 RoutineControl
    # ISO 14229-1: 7F -> 13(最小长度) -> 12 -> 13(总长度) -> 33 -> 31 -> 24 -> 22 -> 72
    # =========================================================================
    if "31" in sids or q.rids:
        add("0x31", "nrc", "NRC 0x13（最小长度）：短包 31 / 31 01 / 31 01 02 -> 7F 31 13",
            "0x31 NRC 13 (MinLen)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "短包 31 -> NRC 0x13", "request": "31", "expect": "7F3113"},
                {"name": "短包 31 01 -> NRC 0x13", "request": "3101", "expect": "7F3113"},
                {"name": "短包 31 01 02 -> NRC 0x13", "request": "310102", "expect": "7F3113"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        nrc12_rid_spec = (
            next((r for r in q.rids if r.ext_sess and r.locked), None)
            or next((r for r in q.rids if r.ext_sess), None)
        )
        nrc12_rid = nrc12_rid_spec.rid if nrc12_rid_spec else "0203"
        nrc12_rid_sp = f"{nrc12_rid[:2]} {nrc12_rid[2:]}"
        nrc12_steps: list[dict[str, Any]] = [
            {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
        ]
        if nrc12_rid_spec and not nrc12_rid_spec.locked:
            if nrc12_rid_spec.app_unlocked:
                nrc12_steps.append({"name": "App 级解锁", "security_access": "app", "is_check": False})
            elif nrc12_rid_spec.imotion_unlocked:
                nrc12_steps.append({"name": "Develop 级解锁", "security_access": "develop", "is_check": False})
        nrc12_steps.extend([
            {"name": f"发 31 7F {nrc12_rid_sp} -> NRC 0x12", "request": f"317F{nrc12_rid}", "expect": "7F3112"},
            {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
        ])
        add("0x31", "nrc", f"NRC 0x12：不支持的子功能 (31 7F {nrc12_rid_sp} -> 7F 31 12)",
            "0x31 NRC 12", "raw_steps",
            params={"steps": nrc12_steps})
        zero_req_rid = next(
            (r for r in q.rids if r.ext_sess and r.req_size == 0 and r.control_type == "01"),
            next((r for r in q.rids if r.req_size == 0 and r.control_type == "01"), None),
        )
        if zero_req_rid:
            add("0x31", "nrc", f"NRC 0x13（总长度）：长包 31 01 {zero_req_rid.rid} 00 -> 7F 31 13",
                f"0x31 NRC 13 (TotalLen, RID 0x{zero_req_rid.rid})", "raw_steps",
                params={"steps": [
                    {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                    {"name": f"长包 31 01 {zero_req_rid.rid} 00 -> NRC 0x13",
                     "request": f"3101{zero_req_rid.rid}00", "expect": "7F3113"},
                    {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
                ]})
        add("0x31", "nrc", "NRC 0x31：不支持的 RID (31 01 FF FE -> 7F 31 31)",
            "0x31 NRC 31", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "App 级解锁", "security_access": "app", "is_check": False},
                {"name": "不存在 RID 31 01 FF FE -> NRC 0x31", "request": "3101FFFE", "expect": "7F3131"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        res_rid = next((r for r in q.rids if r.control_type == "03"), None)
        if res_rid:
            add("0x31", "nrc", f"NRC 0x24：未 Start 直接查询例程结果 (31 03 {res_rid.rid} -> 7F 31 24)",
                f"0x31 NRC 24 (RID 0x{res_rid.rid})", "raw_steps",
                params={"steps": [
                    {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                    {"name": "App 级解锁", "security_access": "app", "is_check": False},
                    {"name": f"未 Start 直接发 31 03 {res_rid.rid} -> NRC 0x24",
                     "request": f"3103{res_rid.rid}", "expect": "7F3124"},
                    {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
                ]})
        add("0x31", "nrc", "NRC 0x22：例程执行前提条件不满足",
            "0x31 NRC 22", "raw_nrc",
            enabled=False, skip_reason="需构造例程前提条件不满足的外部信号状态",
            params={"request": "31010203", "expect": "7F3122"})
        add("0x31", "nrc", "NRC 0x72：例程执行/写 NVM 失败 (GeneralProgrammingFailure)",
            "0x31 NRC 72", "raw_nrc",
            enabled=False, skip_reason="需硬件故障注入，常规台架不触发",
            params={"request": "31010203", "expect": "7F3172"})

        seen_rids: set[str] = set()
        for r in q.rids:
            is_calib = any(k in r.name.lower() for k in _CALIBRATION_KEYWORDS)
            is_prog_only = bool(r.prog_sess and not r.ext_sess)
            # Request Data 是内部事件 ID/标识符时，工具无法合成合法值（如 ID=0 按需求回 0x31），
            # 相应解锁/正向用例默认关闭，待提供有效参数后再启用
            req_lc = (r.req_data or "").lower()
            needs_internal_id = any(k in req_lc for k in ("event id", "eventid", "事件 id", "事件id"))
            if r.rid not in seen_rids and not r.def_sess:
                seen_rids.add(r.rid)
                add("0x31", "nrc", f"NRC 0x7F：RID 0x{r.rid} {r.name} 默认会话拒绝 (7F 31 7F)",
                    f"RID 0x{r.rid} (Def=N)", "rid_default_rejected",
                    params={"rid": r.rid, "control_type": r.control_type,
                            "req_size": r.req_size, "name": r.name})
                if is_prog_only:
                    add("0x31", "nrc", f"NRC 0x31：编程专用 RID 0x{r.rid} {r.name} 扩展会话拒绝 (7F 31 31)",
                        f"RID 0x{r.rid} (Ext=N, Prog=Y)", "raw_steps",
                        params={"steps": [
                            {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                            {"name": f"扩展会话执行编程专用 RID 0x{r.rid} -> NRC 0x31",
                             "request": f"31{r.control_type}{r.rid}{'00' * r.req_size}",
                             "expect": "7F3131"},
                            {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
                        ]})
                elif not r.locked:
                    add("0x31", "nrc", f"NRC 0x33：RID 0x{r.rid} {r.name} 扩展会话未解锁拒绝 (7F 31 33)",
                        f"RID 0x{r.rid} (Locked=N)", "raw_steps",
                        enabled=not needs_internal_id,
                        skip_reason="Request Data 为内部事件 ID，全 0 属非法参数（按需求回 0x31）；需提供有效 ID 后启用" if needs_internal_id else "",
                        params={"steps": [
                            {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                            {"name": f"未解锁执行 RID 0x{r.rid} -> NRC 0x33",
                             "request": f"31{r.control_type}{r.rid}{'00' * r.req_size}",
                             "expect": "7F3133"},
                            {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
                        ]})
            unlock_lvl = None
            if not r.locked:
                if r.app_unlocked:
                    unlock_lvl = "app"
                elif r.imotion_unlocked:
                    unlock_lvl = "develop"
                elif r.boot_unlocked:
                    unlock_lvl = "boot"
            exec_enabled = (not is_calib) and (not needs_internal_id) and (not is_prog_only)
            if is_prog_only:
                exec_skip = "编程会话专用例程 (Bootloader + Boot 级解锁)，常规 App DCM 报告默认跳过"
            elif is_calib:
                exec_skip = "涉及摄像头硬件标定动作，默认关闭；台架需测标定时可开启"
            elif needs_internal_id:
                exec_skip = "Request Data 为内部事件 ID，全 0 属非法参数（按需求回 0x31）；需提供有效 ID 后启用"
            else:
                exec_skip = ""
            add("0x31", "positive", f"RID 0x{r.rid} {r.name} (0x31 {r.control_type}) 正向执行",
                f"RID 0x{r.rid} sub=0x{r.control_type}", "rid_execute",
                enabled=exec_enabled, skip_reason=exec_skip,
                params={
                    "rid": r.rid, "name": r.name, "control_type": r.control_type,
                    "req_size": r.req_size, "resp_size": r.resp_size,
                    "unlock": unlock_lvl,
                })

    # =========================================================================
    # 0x36 / 0x37 / 0x38 Transfer / FileTransfer
    # =========================================================================
    prog_only_sids = [sid for sid in ("36", "37", "38") if sid in sids]
    if prog_only_sids:
        add("0x36_38", "nrc",
            f"NRC 0x11：DoCAN 不支持刷写传输服务 ({'/'.join('0x'+x for x in prog_only_sids)})，返回 serviceNotSupported",
            f"Service {'/'.join('0x'+x for x in prog_only_sids)} (DoCAN Unsupported -> NRC 0x11)",
            "service_prog_only_rejected",
            params={"sids": prog_only_sids})
        add("0x36_38", "nrc",
            "NRC 0x70/0x71/0x72/0x73：刷写传输过程异常 NRC（Bootloader 编程会话专用）",
            "0x36/0x37/0x38 NRC 70/71/72/73", "raw_nrc",
            enabled=False, skip_reason="需在 Bootloader 编程会话下按完整刷写流程测试",
            params={"request": "360100", "expect": "7F3673"})

    # =========================================================================
    # 0x3E TesterPresent
    # ISO 14229-1: 13(最小长度) -> 12 -> 13(总长度)
    # =========================================================================
    if "3E" in sids:
        add("0x3E", "nrc", "NRC 0x13（最小长度）：短包 3E -> 7F 3E 13",
            "0x3E NRC 13 (MinLen)", "raw_nrc",
            params={"request": "3E", "expect": "7F3E13"})
        add("0x3E", "nrc", "NRC 0x12：不支持的子功能 (3E 01 -> 7F 3E 12)",
            "0x3E NRC 12", "raw_nrc",
            params={"request": "3E01", "expect": "7F3E12"})
        add("0x3E", "nrc", "NRC 0x13（总长度）：长包 3E 00 00 -> 7F 3E 13",
            "0x3E NRC 13 (TotalLen)", "raw_nrc",
            params={"request": "3E0000", "expect": "7F3E13"})
        add("0x3E", "functional", "TesterPresent 功能寻址 (0x7DF 3E 00 -> 7E 00)",
            "0x3E (P/F)", "raw_steps",
            params={"steps": [
                {"name": "功能寻址 3E 00 -> 7E 00", "request": "3E00", "expect": "7E00", "addressing": "functional"},
            ]})
        add("0x3E", "sprmib", "SPRMIB 抑制肯定响应（物理 3E 80 & 功能寻址 3E 80 均无回复）",
            "0x3E 00 (SPRMIB=Y)", "raw_steps",
            params={"steps": [
                {"name": "物理寻址 3E 80 无响应", "request": "3E80", "expect_no_response": True, "timeout_ms": 250},
                {"name": "功能寻址 3E 80 无响应", "request": "3E80", "addressing": "functional",
                 "expect_no_response": True, "timeout_ms": 250},
            ]})
        add("0x3E", "positive", "TesterPresent 物理寻址正响应 (3E 00 -> 7E 00)",
            "0x3E 00", "tester_present_pos")

    # =========================================================================
    # 0x85 ControlDTCSetting
    # ISO 14229-1: 7F -> 13(最小长度) -> 12 -> 13(总长度) -> 31 -> 22
    # =========================================================================
    if "85" in sids:
        if not any(s.def_sess for s in svc_by_sid["85"]):
            add("0x85", "nrc", "NRC 0x7F：默认会话禁止 0x85 控制 DTC 设置 (85 02 -> 7F 85 7F)",
                "0x85 (Def=N)", "raw_steps",
                params={"steps": [
                    {"name": "切默认会话", "request": "1001", "expect": "5001", "is_check": False},
                    {"name": "默认会话发 85 02 -> NRC 0x7F", "request": "8502", "expect": "7F857F"},
                ]})
        add("0x85", "nrc", "NRC 0x13（最小长度）：短包 85 -> 7F 85 13",
            "0x85 NRC 13 (MinLen)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "短包 85 -> NRC 0x13", "request": "85", "expect": "7F8513"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x85", "nrc", "NRC 0x12：不支持的子功能 (85 7F -> 7F 85 12)",
            "0x85 NRC 12", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "发 85 7F -> NRC 0x12", "request": "857F", "expect": "7F8512"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x85", "nrc", "NRC 0x13（总长度）：长包 85 01 00 -> 7F 85 13",
            "0x85 NRC 13 (TotalLen)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "长包 85 01 00 -> NRC 0x13", "request": "850100", "expect": "7F8513"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x85", "nrc", "NRC 0x31：非法 DTCSettingControlOptionRecord 超范围",
            "0x85 NRC 31", "raw_nrc",
            enabled=False, skip_reason="仅在支持可选 DTCSettingControlOptionRecord 参数时适用",
            params={"request": "8502FFFFFF", "expect": "7F8531"})
        add("0x85", "nrc", "NRC 0x22：车速超限 (50 km/h) 拒绝控制 DTC 设置 (85 02 -> 7F 85 22)",
            "0x85 NRC 22 (Speed > 3 km/h)", "nrc22_speed",
            enabled=speed_nrc22_enabled, skip_reason=speed_nrc22_skip,
            params={"request": "8502", "expect": "7F8522", "speed_kmh": 50.0, "restore_request": "8501"})
        add("0x85", "functional", "功能寻址 85 02 关闭与 85 01 开启恢复",
            "0x85 (P/F)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "功能寻址 85 02 -> C5 02", "request": "8502", "expect": "C502", "addressing": "functional"},
                {"name": "功能寻址 85 01 -> C5 01", "request": "8501", "expect": "C501", "addressing": "functional"},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x85", "sprmib", "SPRMIB 抑制肯定响应 (85 82 / 85 81 -> 无响应)",
            "0x85 (SPRMIB=Y)", "raw_steps",
            params={"steps": [
                {"name": "切扩展会话", "request": "1003", "expect": "5003", "is_check": False},
                {"name": "85 82 抑制肯定响应（无回复）", "request": "8582", "expect_no_response": True, "timeout_ms": 250},
                {"name": "85 81 抑制肯定响应恢复（无回复）", "request": "8581", "expect_no_response": True, "timeout_ms": 250},
                {"name": "切回默认会话", "request": "1001", "expect": "5001", "is_check": False},
            ]})
        add("0x85", "positive", "扩展会话关闭/开启 DTC 设置 (85 02 -> C5 02, 85 01 -> C5 01)",
            "0x85 01/02", "service_85_dtc_setting")

    # =========================================================================
    # 通用负响应与功能寻址 NRC 抑制 (general_nrc)
    # =========================================================================
    add("general_nrc", "nrc", "NRC 0x11：物理寻址不支持的服务 (AA 01 -> 7F AA 11)",
        "ISO 14229 NRC 11", "raw_nrc",
        params={"request": "AA01", "expect": "7FAA11"})
    add("general_nrc", "functional",
        "功能寻址 NRC 抑制校验（0x7DF 触发 NRC 11/12/31/7E/7F 均应静默无回复）",
        "ISO 14229 Functional NRC Suppression", "raw_steps",
        params={"steps": [
            {"name": "切默认会话", "request": "1001", "expect": "5001", "is_check": False},
            {"name": "功能寻址不支持服务 AA 01 (NRC 11 抑制)", "request": "AA01",
             "addressing": "functional", "expect_no_response": True, "timeout_ms": 200},
            {"name": "功能寻址不支持子功能 10 7F (NRC 12 抑制)", "request": "107F",
             "addressing": "functional", "expect_no_response": True, "timeout_ms": 200},
            {"name": "功能寻址非法组号 14 12 34 56 (NRC 31 抑制)", "request": "14123456",
             "addressing": "functional", "expect_no_response": True, "timeout_ms": 200},
            {"name": "功能寻址默认会话 10 02 (NRC 7E 抑制)", "request": "1002",
             "addressing": "functional", "expect_no_response": True, "timeout_ms": 200},
            {"name": "功能寻址默认会话 85 02 (NRC 7F 抑制)", "request": "8502",
             "addressing": "functional", "expect_no_response": True, "timeout_ms": 200},
        ]})

    # 统一按 (服务号顺序, 类型顺序, ISO 14229-1 NRC 顺序, 原顺序) 排序，再分配连续编号 TC-001..TC-NNN
    indexed = list(enumerate(raw_items))
    indexed.sort(key=lambda pair: (
        service_sort_key(pair[1]["module"]),
        category_sort_key(pair[1]["category"]),
        nrc_sort_key(pair[1]),
        pair[0],
    ))
    items = []
    for seq, (_, it) in enumerate(indexed, 1):
        it["id"] = f"TC-{seq:03d}"
        items.append(it)

    return {
        "meta": {
            "project": proj,
            "questionnaire_path": q.path,
            "questionnaire_file": q.filename,
            "questionnaire_version": q.version,
            "questionnaire_date": q.date,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "summary": {
                "total": len(items),
                "enabled": sum(1 for x in items if x["enabled"]),
                "disabled": sum(1 for x in items if not x["enabled"]),
            },
        },
        "items": items,
    }


def _render_items_markdown(plan: dict[str, Any]) -> str:
    meta = plan["meta"]
    items = plan["items"]
    lines = [
        f"# {meta['project']} 诊断测试项目清单（阶段 1 · 按 UDS 服务与 ISO 14229-1 顺序）",
        "",
        f"- **诊断问卷**：`{meta['questionnaire_file']}`（版本 `{meta['questionnaire_version'] or 'N/A'}`，日期 `{meta['questionnaire_date'] or 'N/A'}`）",
        f"- **生成时间**：{meta['created_at']}",
        f"- **项目统计**：共 **{meta['summary']['total']}** 项（默认启用 **{meta['summary']['enabled']}** 项，默认跳过 **{meta['summary']['disabled']}** 项）",
        "",
        "> 每个服务单表展示，行顺序：**① NRC（按该服务在 ISO 14229-1 中的独立判定顺序，严格单一期望 NRC）→ ② 功能寻址 → ③ 抑制肯定响应 → ④ 正向 → ⑤ 时序与持久性**。",
        "> 执行说明：复位/持久性/编程会话项在展示时归属各自服务，但台架执行时通过 `exec_order` 自动排在末尾，不干扰前序服务。",
        "",
    ]

    by_mod: dict[str, list[dict[str, Any]]] = {}
    for it in items:
        by_mod.setdefault(it["module"], []).append(it)

    ordered_mods = sorted(by_mod.keys(), key=service_sort_key)

    lines.append("## 按服务汇总")
    lines.append("")
    lines.append("| UDS 服务 | 总计 | NRC | 功能寻址 | 抑制肯定响应 | 正向 | 时序/持久性 | 启用 | 跳过 |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for mod in ordered_mods:
        m_items = by_mod[mod]
        cnt = {c: sum(1 for x in m_items if x.get("category") == c) for c in CATEGORY_ORDER}
        en = sum(1 for x in m_items if x["enabled"])
        lines.append(
            f"| {MODULE_LABELS.get(mod, mod)} | {len(m_items)} | "
            f"{cnt['nrc']} | {cnt['functional']} | {cnt['sprmib']} | {cnt['positive']} | {cnt['timing_persistence']} | "
            f"{en} | {len(m_items) - en} |"
        )
    lines.append("")

    for mod in ordered_mods:
        m_items = by_mod[mod]
        lines.append(f"## {MODULE_LABELS.get(mod, mod)}（{len(m_items)} 项）")
        lines.append("")
        lines.append("| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |")
        lines.append("| :---: | :---: | :---: | :--- | :--- | :--- |")
        for it in m_items:
            flag = "✅" if it["enabled"] else "⏭️"
            cat_lbl = CATEGORY_LABELS.get(it.get("category", ""), it.get("category", ""))
            reason = it["skip_reason"] or ""
            lines.append(f"| {it['id']} | {cat_lbl} | {flag} | {it['title']} | `{it['ref']}` | {reason} |")
        lines.append("")

    return "\n".join(lines)


def plan_from_questionnaire(
    questionnaire_path: str | Path,
    out_dir: str | Path,
    project: str | None = None,
) -> tuple[Path, Path, dict[str, Any]]:
    """阶段 1 入口：读取问卷 -> 写出 01_test_items.yaml 与 01_test_items.md。"""
    q = load_questionnaire(questionnaire_path)
    plan = build_test_items(q, project=project)

    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    yaml_path = out / "01_test_items.yaml"
    md_path = out / "01_test_items.md"

    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(plan, f, allow_unicode=True, sort_keys=False, width=120)
    md_path.write_text(_render_items_markdown(plan), encoding="utf-8")

    return yaml_path, md_path, plan
