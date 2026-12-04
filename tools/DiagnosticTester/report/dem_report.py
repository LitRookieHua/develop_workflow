"""DEM 报告模块兼容入口（逻辑已拆分至 dem_cfg / dem_planner / dem_runner）。"""
from __future__ import annotations

from .dem_cfg import (
    CRC8_H1D_TABLE,
    DEFAULT_EXTDATA_RECORDS,
    DEFAULT_SNAPSHOT_DID_SPEC,
    DEM_CATEGORY_LABELS,
    DEM_CATEGORY_ORDER,
    DEM_MODULE_LABELS,
    DEM_MODULE_ORDER,
    _SNAPSHOT_DID_SPEC,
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
    parse_dem_cfg,
    resolve_extdata_records,
    resolve_field_record,
    resolve_snapshot_did_spec,
    resolve_snapshot_dids,
)
from .dem_planner import plan_dem_report
from .dem_runner import run_dem_report

__all__ = [
    "CRC8_H1D_TABLE",
    "DEFAULT_EXTDATA_RECORDS",
    "DEFAULT_SNAPSHOT_DID_SPEC",
    "DEM_CATEGORY_LABELS",
    "DEM_CATEGORY_ORDER",
    "DEM_MODULE_LABELS",
    "DEM_MODULE_ORDER",
    "compute_expected_snapshot_fields",
    "crc8_h1d",
    "parse_dem_cfg",
    "plan_dem_report",
    "resolve_extdata_records",
    "resolve_field_record",
    "resolve_snapshot_did_spec",
    "resolve_snapshot_dids",
    "run_dem_report",
]
