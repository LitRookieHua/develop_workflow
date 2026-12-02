"""解析 UDS 诊断问卷（UDS_Diagnostic_Questionnaire_*.xlsx）。"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import openpyxl


@dataclass
class SessionSpec:
    name: str
    level: int
    p2_ms: float
    p2star_ms: float


@dataclass
class SecuritySpec:
    name: str
    level: int
    seed_size: int
    key_size: int
    delay_time_s: int
    num_att_delay: int
    attempt_counter_en: bool


@dataclass
class ServiceSpec:
    sid: str                # e.g. "10"
    name: str
    sub: str                # e.g. "01" or ""
    sub_name: str
    nrc_order: str
    nrc22: bool
    sprmib: bool
    addressing: str         # "P", "F", "P/F"
    def_sess: bool
    prog_sess: bool
    ext_sess: bool
    locked: bool
    app_unlocked: bool
    boot_unlocked: bool
    imotion_unlocked: bool
    jira: str = ""


@dataclass
class DidSpec:
    did: str                # 4-char upper hex, e.g. "F190"
    name: str
    support_22: bool
    support_2e: bool
    data_type: str          # ASCII / Hex / Unsigned / BCD / ...
    data_source: str        # NvmDid / VersionDid / DynamicDid / iMotionDid
    default_value: str
    length: int
    r_def: bool
    r_prog: bool
    r_ext: bool
    w_def: bool
    w_prog: bool
    w_ext: bool
    r_locked: bool
    r_app: bool
    r_boot: bool
    r_imotion: bool
    w_locked: bool
    w_app: bool
    w_boot: bool
    w_imotion: bool
    jira: str = ""
    remark: str = ""


@dataclass
class RidSpec:
    rid: str                # 4-char upper hex, e.g. "0203"
    name: str
    control_type: str       # 2-char upper hex, e.g. "01", "02", "03"
    req_data: str
    req_size: int
    resp_data: str
    resp_size: int
    def_sess: bool
    prog_sess: bool
    ext_sess: bool
    locked: bool
    app_unlocked: bool
    boot_unlocked: bool
    imotion_unlocked: bool
    jira: str = ""
    remark: str = ""


@dataclass
class QuestionnaireData:
    path: str
    filename: str
    version: str = ""
    date: str = ""
    author: str = ""
    general: dict[str, str] = field(default_factory=dict)
    sessions: list[SessionSpec] = field(default_factory=list)
    securities: list[SecuritySpec] = field(default_factory=list)
    services: list[ServiceSpec] = field(default_factory=list)
    dids: list[DidSpec] = field(default_factory=list)
    rids: list[RidSpec] = field(default_factory=list)


_HEX_PREFIX_RE = re.compile(r"0[xX]([0-9A-Fa-f]+)")


def _s(v: Any) -> str:
    return str(v).strip() if v is not None else ""


def _yn(v: Any) -> bool:
    t = _s(v).lower()
    return t in ("y", "yes", "true", "1")


def _int(v: Any, default: int = 0) -> int:
    t = _s(v)
    if not t:
        return default
    try:
        return int(float(t))
    except ValueError:
        m = re.search(r"\d+", t)
        return int(m.group(0)) if m else default


def _float(v: Any, default: float = 0.0) -> float:
    t = _s(v)
    if not t:
        return default
    try:
        return float(t)
    except ValueError:
        return default


def _parse_hex(v: Any, width: int = 2) -> str:
    t = _s(v)
    if not t or t in ("/", "-", "N/A", "n/a"):
        return ""
    m = _HEX_PREFIX_RE.search(t)
    if m:
        return m.group(1).upper().zfill(width)
    # 纯 hex 兜底
    clean = re.sub(r"[^0-9A-Fa-f]", "", t)
    return clean.upper().zfill(width) if clean else ""


def _parse_rw_cell(v: Any) -> tuple[bool, bool]:
    """解析 DID 权限单元格，如 '22:Yes 2E:No' -> (True, False)。"""
    t = _s(v)
    if not t:
        return False, False
    r_m = re.search(r"22\s*:\s*(yes|no|y|n)", t, re.IGNORECASE)
    w_m = re.search(r"2E\s*:\s*(yes|no|y|n)", t, re.IGNORECASE)
    if r_m or w_m:
        r_ok = r_m.group(1).lower() in ("yes", "y") if r_m else False
        w_ok = w_m.group(1).lower() in ("yes", "y") if w_m else False
        return r_ok, w_ok
    ok = _yn(t)
    return ok, ok


def _find_header_row(rows: list[tuple[Any, ...]], keywords: tuple[str, ...]) -> tuple[int, dict[str, int]]:
    """在前 5 行中定位表头行，返回 (row_idx, {lower_col_name: col_idx})。"""
    for idx, row in enumerate(rows[:5]):
        joined = " ".join(_s(c).lower() for c in row if c is not None)
        if all(k.lower() in joined for k in keywords):
            col_map = {}
            for ci, c in enumerate(row):
                name = _s(c).lower()
                if name and name not in col_map:
                    col_map[name] = ci
            return idx, col_map
    return -1, {}


def _col(row: tuple[Any, ...], col_map: dict[str, int], *candidates: str) -> Any:
    for cand in candidates:
        lc = cand.lower()
        if lc in col_map:
            ci = col_map[lc]
            return row[ci] if ci < len(row) else None
        for k, ci in col_map.items():
            if lc in k:
                return row[ci] if ci < len(row) else None
    return None


def load_questionnaire(xlsx_path: str | Path) -> QuestionnaireData:
    p = Path(xlsx_path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"诊断问卷不存在：{p}")

    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    data = QuestionnaireData(path=str(p), filename=p.name)

    try:
        # 1. History -> 最新版本
        if "History" in wb.sheetnames:
            rows = list(wb["History"].iter_rows(values_only=True))
            hdr_idx, cmap = _find_header_row(rows, ("version", "date"))
            if hdr_idx >= 0:
                for row in rows[hdr_idx + 1:]:
                    ver = _s(_col(row, cmap, "version"))
                    if ver:
                        data.version = ver
                        data.date = _s(_col(row, cmap, "date"))
                        data.author = _s(_col(row, cmap, "author"))

        # 2. General
        if "General" in wb.sheetnames:
            rows = list(wb["General"].iter_rows(values_only=True))
            hdr_idx, cmap = _find_header_row(rows, ("item", "value"))
            if hdr_idx >= 0:
                for row in rows[hdr_idx + 1:]:
                    item = _s(_col(row, cmap, "item"))
                    val = _s(_col(row, cmap, "value"))
                    if item and val:
                        data.general[item] = val

        # 3. DcmDspSession
        if "DcmDspSession" in wb.sheetnames:
            rows = list(wb["DcmDspSession"].iter_rows(values_only=True))
            hdr_idx, cmap = _find_header_row(rows, ("sessionrow", "sessionlevel"))
            if hdr_idx >= 0:
                for row in rows[hdr_idx + 1:]:
                    name = _s(_col(row, cmap, "dcmdspSessionrow", "sessionrow"))
                    if not name:
                        continue
                    p2_s = _float(_col(row, cmap, "p2servermax"))
                    p2s_s = _float(_col(row, cmap, "p2starservermax"))
                    data.sessions.append(SessionSpec(
                        name=name,
                        level=_int(_col(row, cmap, "sessionlevel")),
                        p2_ms=round(p2_s * 1000, 1) if p2_s < 10 else p2_s,
                        p2star_ms=round(p2s_s * 1000, 1) if p2s_s < 100 else p2s_s,
                    ))

        # 4. DcmDspSecurity
        if "DcmDspSecurity" in wb.sheetnames:
            rows = list(wb["DcmDspSecurity"].iter_rows(values_only=True))
            hdr_idx, cmap = _find_header_row(rows, ("securityrow", "securitylevel"))
            if hdr_idx >= 0:
                for row in rows[hdr_idx + 1:]:
                    name = _s(_col(row, cmap, "securityrow"))
                    if not name:
                        continue
                    data.securities.append(SecuritySpec(
                        name=name,
                        level=_int(_col(row, cmap, "securitylevel")),
                        seed_size=_int(_col(row, cmap, "seedsize")),
                        key_size=_int(_col(row, cmap, "keysize")),
                        delay_time_s=_int(_col(row, cmap, "delaytime")),
                        num_att_delay=_int(_col(row, cmap, "numattdelay")),
                        attempt_counter_en=_yn(_col(row, cmap, "attemptcounteren")),
                    ))

        # 5. Service List
        if "Service List" in wb.sheetnames:
            rows = list(wb["Service List"].iter_rows(values_only=True))
            hdr_idx, cmap = _find_header_row(rows, ("service (hex)", "sub-function"))
            if hdr_idx >= 0:
                for row in rows[hdr_idx + 1:]:
                    sid = _parse_hex(_col(row, cmap, "service (hex)"), 2)
                    if not sid:
                        continue
                    data.services.append(ServiceSpec(
                        sid=sid,
                        name=_s(_col(row, cmap, "service (name)")),
                        sub=_parse_hex(_col(row, cmap, "sub-function (hex)"), 2),
                        sub_name=_s(_col(row, cmap, "sub-function (name)")),
                        nrc_order=_s(_col(row, cmap, "nrc")),
                        nrc22=_yn(_col(row, cmap, "nrc22")),
                        sprmib=_yn(_col(row, cmap, "sprmib")),
                        addressing=_s(_col(row, cmap, "addressing mode")) or "P",
                        def_sess=_yn(_col(row, cmap, "default session")),
                        prog_sess=_yn(_col(row, cmap, "programming session")),
                        ext_sess=_yn(_col(row, cmap, "extended session")),
                        locked=_yn(_col(row, cmap, "locked")),
                        app_unlocked=_yn(_col(row, cmap, "app unlocked")),
                        boot_unlocked=_yn(_col(row, cmap, "boot unlocked")),
                        imotion_unlocked=_yn(_col(row, cmap, "imotion unlocked")),
                        jira=_s(_col(row, cmap, "jira")),
                    ))

        # 6. DID List
        if "DID List" in wb.sheetnames:
            rows = list(wb["DID List"].iter_rows(values_only=True))
            hdr_idx, cmap = _find_header_row(rows, ("did (hex)", "support $22"))
            if hdr_idx >= 0:
                for row in rows[hdr_idx + 1:]:
                    did = _parse_hex(_col(row, cmap, "did (hex)"), 4)
                    if not did:
                        continue
                    r_def, w_def = _parse_rw_cell(_col(row, cmap, "default session"))
                    r_prog, w_prog = _parse_rw_cell(_col(row, cmap, "programming session"))
                    r_ext, w_ext = _parse_rw_cell(_col(row, cmap, "extended session"))
                    r_lck, w_lck = _parse_rw_cell(_col(row, cmap, "locked"))
                    r_app, w_app = _parse_rw_cell(_col(row, cmap, "app unlocked"))
                    r_boot, w_boot = _parse_rw_cell(_col(row, cmap, "boot unlocked"))
                    r_im, w_im = _parse_rw_cell(_col(row, cmap, "imotion unlocked"))
                    data.dids.append(DidSpec(
                        did=did,
                        name=_s(_col(row, cmap, "name")),
                        support_22=_yn(_col(row, cmap, "support $22")),
                        support_2e=_yn(_col(row, cmap, "support $2e")),
                        data_type=_s(_col(row, cmap, "data type")) or "Hex",
                        data_source=_s(_col(row, cmap, "data source")),
                        default_value=_s(_col(row, cmap, "default value")),
                        length=_int(_col(row, cmap, "data length")),
                        r_def=r_def, r_prog=r_prog, r_ext=r_ext,
                        w_def=w_def, w_prog=w_prog, w_ext=w_ext,
                        r_locked=r_lck, r_app=r_app, r_boot=r_boot, r_imotion=r_im,
                        w_locked=w_lck, w_app=w_app, w_boot=w_boot, w_imotion=w_im,
                        jira=_s(_col(row, cmap, "jira")),
                        remark=_s(_col(row, cmap, "remark")),
                    ))

        # 7. RID List
        if "RID List" in wb.sheetnames:
            rows = list(wb["RID List"].iter_rows(values_only=True))
            hdr_idx, cmap = _find_header_row(rows, ("rid (hex)", "control type"))
            if hdr_idx >= 0:
                for row in rows[hdr_idx + 1:]:
                    rid = _parse_hex(_col(row, cmap, "rid (hex)"), 4)
                    if not rid:
                        continue
                    data.rids.append(RidSpec(
                        rid=rid,
                        name=_s(_col(row, cmap, "name")),
                        control_type=_parse_hex(_col(row, cmap, "control type"), 2) or "01",
                        req_data=_s(_col(row, cmap, "request data")),
                        req_size=_int(_col(row, cmap, "request data size")),
                        resp_data=_s(_col(row, cmap, "response data")),
                        resp_size=_int(_col(row, cmap, "response data size")),
                        def_sess=_yn(_col(row, cmap, "default session")),
                        prog_sess=_yn(_col(row, cmap, "programming session")),
                        ext_sess=_yn(_col(row, cmap, "extended session")),
                        locked=_yn(_col(row, cmap, "locked")),
                        app_unlocked=_yn(_col(row, cmap, "app unlocked")),
                        boot_unlocked=_yn(_col(row, cmap, "boot unlocked")),
                        imotion_unlocked=_yn(_col(row, cmap, "imotion unlocked")),
                        jira=_s(_col(row, cmap, "jira")),
                        remark=_s(_col(row, cmap, "remark")),
                    ))
    finally:
        wb.close()

    return data
