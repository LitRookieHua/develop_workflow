"""DEM 静态配置解析与 UDS/CAN 报文编解码助手（供 dem_planner 与 dem_runner 共用）。"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

DEM_MODULE_ORDER = [
    "dem_debug_gate",
    "dem_ctrl_85",
    "dem_static",
    "dem_debounce",
    "dem_dtc_cycle",
    "dem_occurrence",
    "dem_snapshot",
    "dem_enable_cond",
    "dem_fim",
    "dem_aging",
]

DEM_MODULE_LABELS = {
    "dem_debug_gate": "1. Dem Debug Mode 门控 (2A80/2A81/2A82)",
    "dem_ctrl_85": "2. 0x85 ControlDTCSetting 门控",
    "dem_static": "3. DTC 清单静态对账 (19 0A / 19 01)",
    "dem_debounce": "4. Debounce 去抖边界验证 (PREFAILED / PREPASSED)",
    "dem_dtc_cycle": "5. 全量 DTC 置位/恢复/清除闭环 (31 01 2A81)",
    "dem_occurrence": "6. 故障发生次数验证 (19 06 Occurrence)",
    "dem_snapshot": "7. 快照冻结帧双场景构造与回读校验 (19 04)",
    "dem_enable_cond": "8. Enable Condition 逐项门控 (2E 2A82)",
    "dem_fim": "9. FiM 抑制联动与 Event 位图 (2A1D / 2A0D)",
    "dem_aging": "10. Aging 老化计数步进至 Aged 清除 (19 06 Aging / 11 01)",
}

DEM_CATEGORY_ORDER = ["nrc", "positive", "gating", "linkage", "persistence"]

DEM_CATEGORY_LABELS = {
    "nrc": "NRC",
    "positive": "正向",
    "gating": "门控",
    "linkage": "联动",
    "persistence": "持久性",
}

_EV_DEF_RE = re.compile(r"#define\s+DemConf_DemEventParameter_(\w+)\s+(\d+)u?")
_EC_DEF_RE = re.compile(r"#define\s+DemConf_DemEnableCondition_(\w+)\s+(\d+)u?")
_EC_GRP_RE = re.compile(r"#define\s+DEM_ENCOGROUP_(\w+)\s+\{\s*([^}]+)\}")
_EV_ECGRP_RE = re.compile(r"DEM_ENCOGRPIDX_(\w+).*?/\*\s*(\w+)\s*\*/")
_DTC_MAP_BLOCK_RE = re.compile(
    r"Dem_MapDtcIdToEventId_(\w+)\[\]\s*=\s*\{([^}]+)\}", re.S
)
_EV_REF_RE = re.compile(r"DemConf_DemEventParameter_(\w+)")
_DEB_CALIB_RE = re.compile(r"DEM_DEBCOUNTERBASECLASS_CALIB_INIT\s*\(\s*(-?\d+)\s*,\s*(-?\d+)")
_DEB_IDX_RE = re.compile(r"#define\s+DEM_DEBPARAMCLASS_IDX_DEBCNTBAS_(\w+)\s+(\d+)u?")
_AGING_THR_RE = re.compile(r"\{\s*(\d+)u?\s*\}\s*,\s*/\*\s*(\w+)\s*\*/")
_FIM_TBL_ENTRY_RE = re.compile(r"(\d+)\s*,?\s*//\s*(\d+)--(\w+)")
_FIM_GRP_ENTRY_RE = re.compile(r"/\*\s*Group(\d+)\s*\*/\s*\{([^}]+)\}")

DEFAULT_SNAPSHOT_DID_SPEC: dict[str, tuple[str, int]] = {
    "2B50": ("供电电压", 2),
    "2B51": ("车速", 2),
    "2B52": ("里程", 3),
    "2B53": ("日期时间", 5),
}

# 兼容旧引用别名
_SNAPSHOT_DID_SPEC = DEFAULT_SNAPSHOT_DID_SPEC

# 缺省扩展数据记录布局（J02）：Rec01=[DTC_Priority, Occurrence]，Rec02=[Aging, ...]
DEFAULT_EXTDATA_RECORDS: dict[int, dict[str, Any]] = {
    1: {"length": 2, "fields": {"priority": 0, "occurrence": 1}},
    2: {"length": 8, "fields": {"aging": 0}},
}

_EXTDATA_REC_LEN: dict[int, int] = {k: int(v["length"]) for k, v in DEFAULT_EXTDATA_RECORDS.items()}

_CRC8_H1D_POLY = 0x1D


def _make_crc8_h1d_table() -> tuple[int, ...]:
    table = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = ((c << 1) ^ _CRC8_H1D_POLY) & 0xFF if (c & 0x80) else ((c << 1) & 0xFF)
        table.append(c)
    return tuple(table)


CRC8_H1D_TABLE = _make_crc8_h1d_table()


def crc8_h1d(data: bytes | bytearray, data_id: int, init: int = 0x77, crc_index: int = 7) -> int:
    """AUTOSAR CRC8-H1D（对照 NetCom_CRC.cpp get_crc_calculatecrc8h1d：dataId 高/低字节先入，跳过 crc 字节，无最终异或）。"""
    crc = init & 0xFF
    crc = CRC8_H1D_TABLE[crc ^ ((data_id >> 8) & 0xFF)]
    crc = CRC8_H1D_TABLE[crc ^ (data_id & 0xFF)]
    for i, b in enumerate(data):
        if i == crc_index:
            continue
        crc = CRC8_H1D_TABLE[crc ^ b]
    return crc


def _to_int(v: Any) -> int:
    if isinstance(v, int):
        return v
    s = str(v).strip()
    if s.lower().startswith("0x"):
        return int(s, 16)
    return int(s, 16)


def resolve_extdata_records(cfg: dict[str, Any] | None = None) -> dict[int, dict[str, Any]]:
    """读取项目 yaml 的 dem.extdata_records（十六进制记录号 -> {length, fields}），缺省回退 J02 默认布局。"""
    dem_cfg = (cfg or {}).get("dem") or {}
    raw = dem_cfg.get("extdata_records")
    if isinstance(raw, dict) and raw:
        out: dict[int, dict[str, Any]] = {}
        for k, v in raw.items():
            if not isinstance(v, dict):
                continue
            rec = _to_int(k)
            fields = {str(n): int(o) for n, o in (v.get("fields") or {}).items()}
            out[rec] = {"length": int(v.get("length", 0)), "fields": fields}
        if out:
            return out
    return {k: {"length": int(v["length"]), "fields": dict(v["fields"])} for k, v in DEFAULT_EXTDATA_RECORDS.items()}


def resolve_field_record(records: dict[int, dict[str, Any]], field: str) -> int | None:
    """按字段名查找所在扩展数据记录号（如 occurrence / aging）。"""
    for rec in sorted(records):
        if field in records[rec]["fields"]:
            return rec
    return None


def resolve_snapshot_dids(cfg: dict[str, Any] | None = None) -> dict[str, dict[str, Any]]:
    """读取 dem.snapshot_dids（支持 {name,length,fields} 或 [name,length] 或 length），缺省回退 J02 默认规格。"""
    dem_cfg = (cfg or {}).get("dem") or {}
    raw = dem_cfg.get("snapshot_dids")
    out: dict[str, dict[str, Any]] = {}
    if isinstance(raw, dict) and raw:
        for k, v in raw.items():
            did = str(k).upper().replace("0X", "").zfill(4)
            if isinstance(v, dict):
                fields = []
                for f in v.get("fields") or []:
                    fields.append({
                        "role": str(f.get("role", "")),
                        "offset": int(f.get("offset", 0)),
                        "length": int(f.get("length", 1)),
                        "value": f.get("value"),
                    })
                out[did] = {"name": str(v.get("name", did)), "length": int(v["length"]), "fields": fields}
            elif isinstance(v, (list, tuple)) and len(v) >= 2:
                out[did] = {"name": str(v[0]), "length": int(v[1]), "fields": []}
            else:
                out[did] = {"name": did, "length": int(v), "fields": []}
        return out
    for did, (name, length) in DEFAULT_SNAPSHOT_DID_SPEC.items():
        out[did] = {"name": name, "length": length, "fields": []}
    return out


def resolve_snapshot_did_spec(cfg: dict[str, Any] | None = None) -> dict[str, tuple[str, int]]:
    """快照 DID 长度表（供 19 04 解析），优先从项目 yaml 的 dem.snapshot_dids 读取。"""
    return {did: (v["name"], v["length"]) for did, v in resolve_snapshot_dids(cfg).items()}


def parse_hms(text: Any) -> tuple[int, int, int]:
    parts = [int(x) for x in str(text).split(":")]
    while len(parts) < 3:
        parts.append(0)
    return parts[0], parts[1], parts[2]


def scenario_odo_raw(scenario: dict[str, Any]) -> int:
    """里程物理值 -> 快照 0.1km 原始值（m_ODO_u32 = odo_km * 10）。"""
    return int(round(float(scenario.get("odo_km", 0.0)) * 10.0))


def scenario_runtime_seconds(scenario: dict[str, Any]) -> int:
    h, m, s = parse_hms(scenario.get("engine_on", "0:0:0"))
    return h * 3600 + m * 60 + s


def scenario_amb_temp_raw(scenario: dict[str, Any]) -> int:
    """车外温度物理值 -> DBC 原始值（AMB_TEMP_MET factor 0.5 / offset -40）。"""
    return int(round((float(scenario.get("amb_temp_c", 0.0)) + 40.0) / 0.5))


def scenario_speed_raw(scenario: dict[str, Any]) -> int:
    """车速物理值 -> DBC 原始值（VEH_SPEED_S_PR factor 1/128 km/h）。"""
    return int(round(float(scenario.get("speed_kmh", 0.0)) * 128.0))


def _field_expected(role: str, length: int, field: dict[str, Any], odo_raw: int, runtime: int,
                    amb_raw: int = 0, speed_raw: int = 0) -> str | None:
    if role == "odo_scale":
        return f"{int(field.get('value', 1)) & 0xFF:02X}"
    if role == "odo_upper":
        return f"{(odo_raw >> 16) & 0xFF:02X}"
    if role == "odo_lower":
        return f"{odo_raw & 0xFFFF:04X}"
    if role == "runtime_upper":
        return f"{(runtime >> 16) & 0xFF:02X}"
    if role == "runtime_lower":
        return f"{runtime & 0xFFFF:04X}"
    if role == "amb_temp":
        return f"{amb_raw & 0xFF:02X}"
    if role == "speed":
        return f"{speed_raw & 0xFFFF:04X}"
    if role == "static":
        v = int(field.get("value", 0)) & ((1 << (8 * length)) - 1)
        return v.to_bytes(length, "big").hex().upper()
    return None


def compute_expected_snapshot_fields(
    snapshot_dids: dict[str, dict[str, Any]],
    scenario: dict[str, Any],
) -> dict[str, list[tuple[int, str, str]]]:
    """按快照 DID 字段角色计算期望字节：{DID: [(offset, expected_hex, role), ...]}。"""
    odo_raw = scenario_odo_raw(scenario)
    runtime = scenario_runtime_seconds(scenario)
    amb_raw = scenario_amb_temp_raw(scenario)
    speed_raw = scenario_speed_raw(scenario)
    result: dict[str, list[tuple[int, str, str]]] = {}
    for did, spec in snapshot_dids.items():
        checks: list[tuple[int, str, str]] = []
        for f in spec.get("fields") or []:
            role = str(f.get("role", ""))
            exp = _field_expected(role, int(f.get("length", 1)), f, odo_raw, runtime,
                                  amb_raw=amb_raw, speed_raw=speed_raw)
            if exp is not None:
                checks.append((int(f.get("offset", 0)), exp, role))
        result[did] = checks
    return result


def parse_dem_cfg(dem_cfg_dir: str | Path, config_path: str | Path) -> dict[str, Any]:
    """解析 Dem_Cfg_*.h / Dem_Cfg_Events_DataStructures.c / evm_cfg_iSysFidCfg.cpp 及 dtc_map.yaml。"""
    cdir = Path(dem_cfg_dir).resolve()
    cfg_dir = Path(config_path).resolve().parent

    # 1. dtc_map.yaml: {0x9B8017: "DemDTC_B1B8017_..."}
    dtc_map_p = cfg_dir / "dtc_map.yaml"
    if not dtc_map_p.is_file():
        raise FileNotFoundError(f"缺少 dtc_map.yaml：{dtc_map_p}")
    raw_dtc = yaml.safe_load(dtc_map_p.read_text(encoding="utf-8")) or {}
    name_to_code: dict[str, str] = {}
    code_to_name: dict[str, str] = {}
    for k, v in raw_dtc.items():
        code = f"{int(k):06X}" if isinstance(k, int) else str(k).upper().replace("0X", "").zfill(6)
        name = str(v).strip()
        code_to_name[code] = name
        name_to_code[name] = code

    # 2. Dem_Cfg_EventId.h: {event_name: event_id}
    ev_h = cdir / "Dem_Cfg_EventId.h"
    if not ev_h.is_file():
        raise FileNotFoundError(f"缺少 Dem_Cfg_EventId.h：{ev_h}")
    ev_name_to_id: dict[str, int] = {}
    for m in _EV_DEF_RE.finditer(ev_h.read_text(encoding="utf-8", errors="ignore")):
        ev_name_to_id[m.group(1)] = int(m.group(2))

    # 3. Dem_Cfg_DtcId.h: {dtc_name: [event_name, ...]}
    dtc_h = cdir / "Dem_Cfg_DtcId.h"
    if not dtc_h.is_file():
        raise FileNotFoundError(f"缺少 Dem_Cfg_DtcId.h：{dtc_h}")
    dtc_text = dtc_h.read_text(encoding="utf-8", errors="ignore")
    dtc_entries: list[dict[str, Any]] = []
    seen_codes: set[str] = set()
    for m in _DTC_MAP_BLOCK_RE.finditer(dtc_text):
        dtc_name = m.group(1)
        code = name_to_code.get(dtc_name)
        if not code or code in seen_codes:
            continue
        ev_names = _EV_REF_RE.findall(m.group(2))
        ev_list = [{"name": en, "id": ev_name_to_id[en]} for en in ev_names if en in ev_name_to_id]
        if ev_list:
            seen_codes.add(code)
            dtc_entries.append({
                "dtc_code": code,
                "dtc_name": dtc_name,
                "event_id": ev_list[0]["id"],
                "event_name": ev_list[0]["name"],
                "all_events": ev_list,
            })

    # 4. Dem_Cfg_EnableCondition.h -> 解析 EC 列表 + 各 EC Group 位掩码
    ec_list: list[dict[str, Any]] = []
    ec_group_masks: dict[str, int] = {}
    ec_h = cdir / "Dem_Cfg_EnableCondition.h"
    if ec_h.is_file():
        ec_txt = ec_h.read_text(encoding="utf-8", errors="ignore")
        for m in _EC_DEF_RE.finditer(ec_txt):
            ec_list.append({"name": m.group(1), "id": int(m.group(2))})
        ec_list.sort(key=lambda x: x["id"])
        for m in _EC_GRP_RE.finditer(ec_txt):
            gname = m.group(1)
            mask = 0
            for tok in m.group(2).split("|"):
                tok = tok.strip().rstrip("uUlL")
                if tok:
                    try:
                        mask |= int(tok, 0)
                    except ValueError:
                        pass
            ec_group_masks[gname] = mask

    # 5. Dem_Cfg_Deb.h -> 解析每个 Event 的 Counter Debounce 阈值 (min_thr, max_thr)
    deb_h = cdir / "Dem_Cfg_Deb.h"
    ev_deb: dict[str, tuple[int, int]] = {}
    if deb_h.is_file():
        deb_txt = deb_h.read_text(encoding="utf-8", errors="ignore")
        calib_pairs = [(int(m.group(1)), int(m.group(2))) for m in _DEB_CALIB_RE.finditer(deb_txt)]
        for m in _DEB_IDX_RE.finditer(deb_txt):
            ev_upper, idx = m.group(1).upper(), int(m.group(2))
            if idx < len(calib_pairs):
                ev_deb[ev_upper] = calib_pairs[idx]
        for entry in dtc_entries:
            pair = ev_deb.get(entry["event_name"].upper())
            if pair:
                entry["deb_min"], entry["deb_max"] = pair[0], pair[1]

    # 6. Dem_Cfg_Events_DataStructures.c -> 解析 Aging Threshold + Event 所属 EC Group
    ev_ds_c = cdir / "Dem_Cfg_Events_DataStructures.c"
    if ev_ds_c.is_file():
        ev_ds_txt = ev_ds_c.read_text(encoding="utf-8", errors="ignore")
        ev_aging: dict[str, int] = {}
        for m in _AGING_THR_RE.finditer(ev_ds_txt):
            ev_aging[m.group(2)] = int(m.group(1))
        ev_ecgrp: dict[str, str] = {}
        for m in _EV_ECGRP_RE.finditer(ev_ds_txt):
            ev_ecgrp[m.group(2)] = m.group(1)
        for entry in dtc_entries:
            if entry["event_name"] in ev_aging:
                entry["aging_threshold"] = ev_aging[entry["event_name"]]
            grp = ev_ecgrp.get(entry["event_name"])
            if grp:
                entry["ec_group"] = grp
                entry["ec_mask"] = ec_group_masks.get(grp, 0)

    # 7. evm_cfg_iSysFidCfg.cpp -> 解析 Event 到 FiM Group 映射（若存在）
    fim_ev_mask: dict[int, bytes] = {}
    for cand_root in (cdir.parents[4] if len(cdir.parents) >= 5 else cdir, cdir):
        fid_cpp = cand_root / "evm_cfg" / "src" / "_gen" / "evm_cfg_iSysFidCfg.cpp"
        if fid_cpp.is_file():
            fid_txt = fid_cpp.read_text(encoding="utf-8", errors="ignore")
            grp_bytes: dict[int, bytes] = {}
            for gm in _FIM_GRP_ENTRY_RE.finditer(fid_txt):
                gid = int(gm.group(1))
                bvals = [int(x.strip(), 0) for x in gm.group(2).split(",") if x.strip()]
                grp_bytes[gid] = bytes(bvals)
            for em in _FIM_TBL_ENTRY_RE.finditer(fid_txt):
                gid, ev_id = int(em.group(1)), int(em.group(2))
                if gid in grp_bytes:
                    fim_ev_mask[ev_id] = grp_bytes[gid]
            break

    return {
        "dtc_count": len(code_to_name),
        "code_to_name": code_to_name,
        "dtc_entries": dtc_entries,
        "enable_conditions": ec_list,
        "ec_count": len(ec_list),
        "ec_group_masks": ec_group_masks,
        "fim_ev_mask": fim_ev_mask,
    }


def _parse_19_dtcs(resp: bytes | None) -> dict[str, int]:
    """解析 59 02/0A <mask> <DTC3B><status1B>... -> {DTC_HEX6: status_byte}。"""
    if not resp or len(resp) < 3 or resp[0] != 0x59:
        return {}
    body = resp[3:]
    out: dict[str, int] = {}
    for i in range(0, (len(body) // 4) * 4, 4):
        out[body[i:i + 3].hex().upper()] = body[i + 3]
    return out


def _ec_payload(val: int) -> str:
    """2E 2A82 固定 32 字节（0x00 或 0x01 填充）。"""
    return f"{val:02X}" * 32


def _ec_payload_except(ec_id: int) -> str:
    """2E 2A82 固定 32 字节：仅指定 ec_id 置 0x00，其余全部置 0x01。"""
    arr = [1] * 32
    if 0 <= ec_id < 32:
        arr[ec_id] = 0
    return bytes(arr).hex().upper()


def _build_j02_diagnose01(mileage_km: int) -> tuple[bytes, str]:
    """构造 J02 CAN0 0x6B2 (Diagnose_01, 8B Intel) 帧，返回 (frame_bytes, expected_2B52_hex)。"""
    km = mileage_km & 0xFFFFF
    raw = (km << 8)
    return raw.to_bytes(8, "little"), f"{km:06X}"


def _build_j02_bdu_tiinfo(year: int, month: int, day: int, hour: int, minute: int, second: int) -> tuple[bytes, str]:
    """构造 J02 CAN0 0x630 (BDU_TiInfo, 8B Intel) 帧，返回 (frame_bytes, expected_2B53_hex)。"""
    yr = max(0, min(99, year - 2000))
    raw = (
        (yr & 0x7F)
        | ((month & 0x0F) << 8)
        | ((day & 0x1F) << 12)
        | ((hour & 0x1F) << 17)
        | ((minute & 0x3F) << 22)
        | ((second & 0x3F) << 28)
    )
    packed40 = (yr << 26) | (month << 22) | (day << 17) | (hour << 12) | (minute << 6) | second
    return raw.to_bytes(8, "little"), f"{packed40:010X}"


def _snapshot_entry_len(entry: Any) -> int | None:
    if isinstance(entry, dict):
        try:
            return int(entry["length"])
        except (KeyError, TypeError, ValueError):
            return None
    if isinstance(entry, (list, tuple)) and len(entry) >= 2:
        try:
            return int(entry[1])
        except (TypeError, ValueError):
            return None
    if isinstance(entry, int):
        return entry
    return None


def _parse_19_04_snapshot(
    resp: bytes | None,
    did_spec: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """解析 59 04 <DTC3B> <Status1B> (<RecNum1B> <DidCnt1B> (<DID2B><Data...>)...)..."""
    spec_map = did_spec or DEFAULT_SNAPSHOT_DID_SPEC
    if not resp or len(resp) < 6 or resp[0] != 0x59 or resp[1] != 0x04:
        return {"dtc": "", "status": None, "records": [], "dids": {}}
    dtc = resp[2:5].hex().upper()
    status = resp[5]
    pos = 6
    records: list[dict[str, Any]] = []
    all_dids: dict[str, str] = {}
    while pos + 2 <= len(resp):
        rec_num = resp[pos]
        did_cnt = resp[pos + 1]
        pos += 2
        rec_dids: dict[str, str] = {}
        for _ in range(did_cnt):
            if pos + 2 > len(resp):
                break
            did = resp[pos:pos + 2].hex().upper()
            pos += 2
            spec_len = _snapshot_entry_len(spec_map.get(did))
            if spec_len is not None and pos + spec_len <= len(resp):
                val = resp[pos:pos + spec_len].hex().upper()
                pos += spec_len
                rec_dids[did] = val
                all_dids[did] = val
            else:
                val = resp[pos:].hex().upper()
                pos = len(resp)
                rec_dids[did] = val
                all_dids[did] = val
                break
        records.append({"record": rec_num, "did_count": did_cnt, "dids": rec_dids})
    return {"dtc": dtc, "status": status, "records": records, "dids": all_dids}


def _parse_19_06_extdata(
    resp: bytes | None,
    records_spec: dict[int, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """解析 59 06 <DTC3B> <Status1B> (<RecNum1B> <Data...>)...，按配置的记录长度与字段偏移取命名值。"""
    spec = records_spec if records_spec is not None else DEFAULT_EXTDATA_RECORDS
    empty = {
        "dtc": "", "status": None, "records": {}, "record_fields": {},
        "priority": None, "occurrence": None, "aging": None,
    }
    if not resp or len(resp) < 6 or resp[0] != 0x59 or resp[1] != 0x06:
        return empty
    dtc = resp[2:5].hex().upper()
    status = resp[5]
    pos = 6
    records: dict[int, bytes] = {}
    while pos < len(resp):
        rec_id = resp[pos]
        pos += 1
        rec_len = int(spec.get(rec_id, {}).get("length", 0)) if isinstance(spec.get(rec_id), dict) else None
        if rec_len and pos + rec_len <= len(resp):
            records[rec_id] = resp[pos:pos + rec_len]
            pos += rec_len
        else:
            records[rec_id] = resp[pos:]
            break

    record_fields: dict[int, dict[str, int]] = {}
    for rec_id, data in records.items():
        rec_spec = spec.get(rec_id)
        if not isinstance(rec_spec, dict):
            continue
        rf: dict[str, int] = {}
        for name, off in (rec_spec.get("fields") or {}).items():
            if 0 <= int(off) < len(data):
                rf[str(name)] = data[int(off)]
        record_fields[rec_id] = rf

    def _first(name: str) -> int | None:
        for rec_id in sorted(record_fields):
            if name in record_fields[rec_id]:
                return record_fields[rec_id][name]
        return None

    return {
        "dtc": dtc, "status": status, "records": records, "record_fields": record_fields,
        "priority": _first("priority"), "occurrence": _first("occurrence"), "aging": _first("aging"),
    }


def _check_event_bit(resp_62_2a0d: bytes | None, event_id: int) -> bool | None:
    """检查 22 2A0D Event 位图中指定 EventId（1-based）对应的 bit。"""
    if not resp_62_2a0d or len(resp_62_2a0d) < 4 or resp_62_2a0d[0] != 0x62 or event_id < 1:
        return None
    payload = resp_62_2a0d[3:]
    zero_idx = event_id - 1
    byte_idx = zero_idx // 8
    bit_idx = zero_idx % 8
    if byte_idx >= len(payload):
        return None
    return bool((payload[byte_idx] >> bit_idx) & 1)
