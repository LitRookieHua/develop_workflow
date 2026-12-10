#!/usr/bin/env python3
"""J02 诊断全链路日志双格式解析器 (KV 文本 + 方案 A [DLT] <hex> + 纯 .dlt 二进制)

用法:
  python tools/DiagLogAnalyzer/analyze.py <input.log|input.dlt> [-o out_dir]

输出:
  - trace.perfetto.json : Perfetto / chrome://tracing 甘特图
  - transactions.csv    : UDS 事务汇总表
  - report.html         : 可视化诊断事务与异常报告
  - extracted.dlt       : (当输入含 [DLT] 行时) 标准 .dlt 文件，可直接配合 j02_diag_trace.xml 导入 dlt-viewer
"""
from __future__ import annotations

import argparse
import csv
import gzip
import html
import json
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

KV_LINE_RE = re.compile(
    r"(?:\[#(?P<seq>\d+)\]\s*)?\[(?P<ts>\d+)\]\s*\[(?P<mod>[A-Z0-9_]+)\s*\]\s*\[(?P<evt>[A-Z0-9_]+)\s*\]\s+(?P<kv>.*)$"
)
DLT_HEX_RE = re.compile(r"\[DLT(?:(?::(?P<idx>\d+)/(?P<tot>\d+)))?\]\s+(?P<hex>[0-9A-Fa-f]+)")
KV_PAIR_RE = re.compile(r"([A-Za-z0-9_]+)=([^\s]+)")

DLT_SERIAL_HDR = b"DLS\x01"
P2_LIMIT_US = 50_000
P2_STAR_LIMIT_US = 5_000_000


@dataclass
class DiagEvent:
    ts_us: int
    mod: str
    evt: str
    fields: Dict[str, Any]
    source: str  # "KV" or "DLT"
    mcnt: Optional[int] = None
    seq: Optional[int] = None
    raw_line: str = ""


@dataclass
class UdsTransaction:
    tx_id: int
    channel: str = "CAN"  # "CAN" or "IPC"
    sid: Optional[int] = None
    addr: str = "PHYS"
    req_data: str = ""
    resp_len: int = 0
    resp_data: str = ""
    start_ts: int = 0
    end_ts: int = 0
    t_canif_rx: Optional[int] = None
    t_cantp_rx: Optional[int] = None
    t_pdur_rx: Optional[int] = None
    t_ipct_rx: Optional[int] = None
    t_dcm_rx: Optional[int] = None
    t_pdur_tx: Optional[int] = None
    t_cantp_txcf: Optional[int] = None
    t_canif_txcf: Optional[int] = None
    t_dcm_txcf: Optional[int] = None
    status: str = "INCOMPLETE"
    nrc: Optional[int] = None
    pend_count: int = 0
    anomalies: List[str] = field(default_factory=list)
    events: List[DiagEvent] = field(default_factory=list)


def load_schema(schema_path: Path) -> Dict[str, Any]:
    return json.loads(schema_path.read_text(encoding="utf-8"))


def _parse_kv_value(val: str, fdef: Dict[str, Any], enums: Dict[str, Dict[str, str]]) -> Any:
    if "enum" in fdef:
        emap = enums.get(fdef["enum"], {})
        if val in emap.values():
            return val
        if val in emap:
            return emap[val]
        return val
    ftype = fdef["type"]
    if ftype in ("bytes8", "bytes64"):
        return val.upper()
    fmt = fdef.get("fmt", "dec")
    if fmt == "hex0x":
        return int(val, 16)
    if fmt == "hex2":
        return int(val, 16)
    return int(val, 0)


def decode_dlt_frame(frame: bytes, schema: Dict[str, Any]) -> Optional[DiagEvent]:
    """解析单条标准 AUTOSAR DLT v1 Non-Verbose 帧"""
    if len(frame) < 4:
        return None
    htyp, mcnt, total_len = struct.unpack(">BBH", frame[0:4])
    if len(frame) < total_len:
        return None

    use_ext = bool(htyp & 0x01)
    msb_first = bool(htyp & 0x02)
    with_ecu = bool(htyp & 0x04)
    with_seid = bool(htyp & 0x08)
    with_tmsp = bool(htyp & 0x10)

    off = 4
    if with_ecu:
        off += 4
    if with_seid:
        off += 4
    ts_us = 0
    if with_tmsp:
        tmsp_01ms = struct.unpack(">I", frame[off:off + 4])[0]
        ts_us = tmsp_01ms * 100
        off += 4

    if use_ext:
        off += 10  # MSIN(1) + NOAR(1) + APID(4) + CTID(4)

    if off + 4 > total_len:
        return None

    endian = ">" if msb_first else "<"
    msg_id = struct.unpack(f"{endian}I", frame[off:off + 4])[0]
    off += 4

    ev_def = schema["events_by_id"].get(str(msg_id))
    if not ev_def:
        return None

    payload = frame[off:total_len]
    if len(payload) < ev_def["payload_size"]:
        return None

    struct_fmt = endian + ev_def["struct_fmt"][1:]
    raw_vals = struct.unpack(struct_fmt, payload[:ev_def["payload_size"]])
    enums = schema.get("enums", {})
    fields: Dict[str, Any] = {}
    for fdef, rval in zip(ev_def["fields"], raw_vals):
        fname = fdef["name"]
        if fdef["type"] in ("bytes8", "bytes64"):
            actual_len = fields.get("len", fields.get("dlc", len(rval)))
            trim_n = min(int(actual_len), len(rval))
            fields[fname] = rval[:trim_n].hex().upper()
        elif "enum" in fdef:
            fields[fname] = enums.get(fdef["enum"], {}).get(str(rval), str(rval))
        else:
            fields[fname] = int(rval)

    return DiagEvent(
        ts_us=ts_us,
        mod=ev_def["mod"],
        evt=ev_def["evt"],
        fields=fields,
        source="DLT",
        mcnt=mcnt,
    )


ROTATE_RE = re.compile(r"^(?P<base>.+?)\.(?P<num>\d+)(?:\.gz)?$", re.IGNORECASE)


def _read_file_bytes(p: Path) -> bytes:
    if p.suffix.lower() == ".gz":
        with gzip.open(p, "rb") as gz:
            return gz.read()
    return p.read_bytes()


def collect_input_files(paths: List[Path]) -> List[Path]:
    """递归展开目录与多文件列表（含 /log/mcu/archive/ 等子目录），按时间/轮转顺序排序"""
    collected: List[Path] = []
    for p in paths:
        if p.is_dir():
            candidates = [
                f for f in p.rglob("*")
                if f.is_file()
                and not f.name.startswith(".")
                and not f.name.endswith((".html", ".csv", ".json"))
                and "diag_trace_report" not in f.parts
            ]
            def _sort_key(fp: Path) -> Tuple[str, str, int, float]:
                m = ROTATE_RE.match(fp.name)
                rel_dir = str(fp.parent.relative_to(p))
                if m:
                    return (rel_dir, m.group("base"), -int(m.group("num")), fp.stat().st_mtime)
                return (rel_dir, fp.name, 1, fp.stat().st_mtime)
            candidates.sort(key=_sort_key)
            collected.extend(candidates)
        elif p.is_file():
            collected.append(p)
        else:
            raise FileNotFoundError(f"Input path not found: {p}")
    return collected


def parse_input(
    input_path: Union[Path, List[Path]],
    schema: Dict[str, Any],
) -> Tuple[List[DiagEvent], List[bytes], List[str]]:
    """解析单个文件、多个文件或整个 /log/mcu 目录（支持 KV / 方案 A [DLT] / 纯 .dlt / .gz 轮转日志）"""
    file_list = collect_input_files(input_path if isinstance(input_path, list) else [input_path])
    events: List[DiagEvent] = []
    dlt_frames: List[bytes] = []
    global_warnings: List[str] = []
    enums = schema.get("enums", {})

    frag_buf = bytearray()
    frag_expect_idx = 0
    frag_expect_tot = 0

    for fp in file_list:
        raw_bytes = _read_file_bytes(fp)
        is_binary_dlt = fp.suffix.lower() == ".dlt" or raw_bytes.startswith(DLT_SERIAL_HDR)

        if is_binary_dlt:
            pos = 0
            n = len(raw_bytes)
            while pos < n:
                if raw_bytes[pos:pos + 4] == DLT_SERIAL_HDR:
                    pos += 4
                if pos + 4 > n:
                    break
                _, _, flen = struct.unpack(">BBH", raw_bytes[pos:pos + 4])
                if flen < 4 or pos + flen > n:
                    break
                frame = raw_bytes[pos:pos + flen]
                ev = decode_dlt_frame(frame, schema)
                if ev:
                    events.append(ev)
                    dlt_frames.append(frame)
                pos += flen
        else:
            text = raw_bytes.decode("utf-8", errors="replace")
            for line in text.splitlines():
                m_dlt = DLT_HEX_RE.search(line)
                if m_dlt:
                    chunk = bytes.fromhex(m_dlt.group("hex"))
                    if m_dlt.group("idx") is not None:
                        f_idx = int(m_dlt.group("idx"))
                        f_tot = int(m_dlt.group("tot"))
                        if f_idx == 1:
                            frag_buf = bytearray(chunk)
                            frag_expect_idx = 2
                            frag_expect_tot = f_tot
                        elif f_idx == frag_expect_idx and f_tot == frag_expect_tot:
                            frag_buf.extend(chunk)
                            frag_expect_idx += 1
                        else:
                            frag_buf.clear()
                            frag_expect_idx = 0
                            frag_expect_tot = 0
                            continue
                        if f_idx < f_tot:
                            continue
                        frame = bytes(frag_buf)
                        frag_buf.clear()
                        frag_expect_idx = 0
                        frag_expect_tot = 0
                    else:
                        frame = chunk
                    ev = decode_dlt_frame(frame, schema)
                    if ev:
                        ev.raw_line = line
                        events.append(ev)
                        dlt_frames.append(frame)
                    continue

                m_kv = KV_LINE_RE.search(line)
                if m_kv:
                    seq = int(m_kv.group("seq")) if m_kv.group("seq") is not None else None
                    ts_us = int(m_kv.group("ts"))
                    mod = m_kv.group("mod").strip()
                    evt = m_kv.group("evt").strip()
                    ev_def = schema["events_by_mod_evt"].get(f"{mod}:{evt}")
                    kv_raw = dict(KV_PAIR_RE.findall(m_kv.group("kv")))
                    fields: Dict[str, Any] = {}
                    if ev_def:
                        fdefs = {f["name"]: f for f in ev_def["fields"]}
                        for k, v in kv_raw.items():
                            fields[k] = _parse_kv_value(v, fdefs[k], enums) if k in fdefs else v
                    else:
                        fields = kv_raw
                    events.append(DiagEvent(ts_us=ts_us, mod=mod, evt=evt, fields=fields, source="KV", seq=seq, raw_line=line))

    # 检查 KV running counter (#seq)、DLT MCNT 连续性与 SYS/DROP 丢包
    prev_mcnt: Optional[int] = None
    prev_seq: Optional[int] = None
    for ev in events:
        if ev.seq is not None:
            if prev_seq is not None and ev.seq != prev_seq + 1:
                lost = ev.seq - prev_seq - 1
                global_warnings.append(f"LOG_SEQ_GAP: KV running counter jumped #{prev_seq} -> #{ev.seq} (lost {lost}) at ts={ev.ts_us}us")
            prev_seq = ev.seq
        if ev.mcnt is not None:
            if prev_mcnt is not None and ((prev_mcnt + 1) & 0xFF) != ev.mcnt:
                global_warnings.append(f"LOG_RING_DROP: DLT MCNT jumped {prev_mcnt} -> {ev.mcnt} at ts={ev.ts_us}us")
            prev_mcnt = ev.mcnt
        if ev.mod == "SYS" and ev.evt == "DROP":
            global_warnings.append(f"LOG_RING_DROP: RingBuffer dropped {ev.fields.get('drop_cnt')} records at ts={ev.ts_us}us")
        if ev.mod == "DCM" and ev.evt == "FSM" and ev.fields.get("reason") == "S3_TOUT":
            global_warnings.append(
                f"UNEXPECTED_S3_FALLBACK: Session {ev.fields.get('from_v'):02X}->{ev.fields.get('to_v'):02X} at ts={ev.ts_us}us"
            )
        if ev.mod == "IPC" and ev.evt == "ERR":
            global_warnings.append(
                f"IPC_ERR({ev.fields.get('err')}): ins={ev.fields.get('ins')} ch={ev.fields.get('ch')} detail={ev.fields.get('detail')} len={ev.fields.get('len')} at ts={ev.ts_us}us"
            )
        if ev.mod == "DIA" and ev.evt == "SEC" and ev.fields.get("op") in ("KEY_FAIL", "LOCKED"):
            global_warnings.append(
                f"DIA_SEC_{ev.fields.get('op')}: lvl=0x{ev.fields.get('lvl', 0):02X} errcnt={ev.fields.get('errcnt')} at ts={ev.ts_us}us"
            )

    events.sort(key=lambda e: e.ts_us)
    return events, dlt_frames, global_warnings


def correlate_transactions(events: List[DiagEvent]) -> List[UdsTransaction]:
    """将事件流聚合为 UDS 事务并执行异常检测（支持背靠背极速请求与上一条 DCM:TXCF 交错）"""
    txs: List[UdsTransaction] = []
    cur: Optional[UdsTransaction] = None
    awaiting_txcf: Optional[UdsTransaction] = None
    next_id = 1

    def finalize_tx(tx: UdsTransaction) -> None:
        if tx.end_ts == 0:
            tx.end_ts = tx.events[-1].ts_us
        if tx.t_dcm_rx is None and tx.t_dcm_txcf is None and (tx.t_canif_rx is not None or tx.t_ipct_rx is not None):
            tx.anomalies.append("RX_DROPPED_IN_STACK")
        if tx.t_dcm_rx is not None and tx.t_dcm_txcf is None:
            tx.anomalies.append("NO_DCM_CONFIRMATION")
        if tx.t_dcm_rx is not None and tx.t_pdur_tx is not None:
            dcm_cost = tx.t_pdur_tx - tx.t_dcm_rx
            if tx.pend_count == 0 and dcm_cost > P2_LIMIT_US:
                tx.anomalies.append(f"P2_TIMEOUT({dcm_cost/1000:.1f}ms)")
            elif tx.pend_count > 0 and dcm_cost > P2_STAR_LIMIT_US:
                tx.anomalies.append(f"P2_STAR_TIMEOUT({dcm_cost/1000:.1f}ms)")
        if tx.pend_count >= 3:
            tx.anomalies.append(f"PENDING_EXCESS({tx.pend_count})")
        txs.append(tx)

    def close_current(defer_for_txcf: bool = False) -> None:
        nonlocal cur, awaiting_txcf
        if cur is None:
            return
        if defer_for_txcf and cur.t_dcm_txcf is None and cur.t_pdur_tx is not None:
            if awaiting_txcf is not None:
                finalize_tx(awaiting_txcf)
            awaiting_txcf = cur
            cur = None
            return
        finalize_tx(cur)
        cur = None

    for ev in events:
        key = f"{ev.mod}:{ev.evt}"

        # 若上一条事务已完成底层发送、仅差延迟 10ms 的 DCM:TXCF，优先闭合上一条
        if key == "DCM:TXCF" and awaiting_txcf is not None and (cur is None or cur.t_dcm_rx is None):
            awaiting_txcf.events.append(ev)
            awaiting_txcf.end_ts = ev.ts_us
            awaiting_txcf.t_dcm_txcf = ev.ts_us
            awaiting_txcf.status = str(ev.fields.get("status", "UNKNOWN"))
            nrc = ev.fields.get("nrc", 0)
            awaiting_txcf.nrc = nrc if nrc != 0 else None
            if awaiting_txcf.sid is None:
                awaiting_txcf.sid = ev.fields.get("sid")
            finalize_tx(awaiting_txcf)
            awaiting_txcf = None
            continue

        # 新事务触发点
        is_new_start = (
            key in ("CANIF:RX", "IPCT:RX")
            or (key == "DCM:RX" and (cur is None or cur.t_dcm_rx is not None))
        )
        if is_new_start:
            # 过滤 DoCAN 流控帧 FC (PCI 高 4 位 = 0x3, 如 300000...) 和多帧后续 CF (0x2x)
            if key == "CANIF:RX":
                d = str(ev.fields.get("data", ""))
                if d.startswith(("3", "2")):
                    if cur is not None:
                        cur.events.append(ev)
                    continue
            if key == "CANIF:RX" and cur is not None and cur.t_dcm_rx is None and cur.t_cantp_rx is not None:
                cur.events.append(ev)
                continue
            close_current(defer_for_txcf=(key in ("CANIF:RX", "IPCT:RX")))
            cur = UdsTransaction(
                tx_id=next_id,
                channel="IPC" if key == "IPCT:RX" else "CAN",
                start_ts=ev.ts_us,
            )
            next_id += 1

        if cur is None:
            continue

        cur.events.append(ev)
        cur.end_ts = ev.ts_us

        if key == "CANIF:RX":
            cur.t_canif_rx = cur.t_canif_rx or ev.ts_us
            cur.req_data = str(ev.fields.get("data", ""))
        elif key == "IPCT:RX":
            cur.t_ipct_rx = ev.ts_us
            cur.sid = ev.fields.get("sid")
            if ev.fields.get("ovw", 0):
                cur.anomalies.append("IPC_SLOT_OVERWRITE")
        elif key == "CANTP:RX":
            cur.t_cantp_rx = ev.ts_us
        elif key == "CANTP:ERR":
            cur.anomalies.append(f"CANTP_ERR({ev.fields.get('err')})")
        elif key == "PDUR:RX":
            cur.t_pdur_rx = ev.ts_us
            if ev.fields.get("ret", 0) != 0:
                cur.anomalies.append(f"PDUR_RX_FAIL({ev.fields.get('ret')})")
        elif key == "IPCT:MUTX":
            dec = ev.fields.get("decision")
            if dec != "OK":
                cur.anomalies.append(f"CHANNEL_MUTEX_CONFLICT({dec})")
        elif key == "DCM:RX":
            cur.t_dcm_rx = ev.ts_us
            cur.sid = ev.fields.get("sid")
            cur.addr = str(ev.fields.get("addr", "PHYS"))
            cur.req_data = str(ev.fields.get("data", cur.req_data))
        elif key == "DCM:PEND":
            cur.pend_count = max(cur.pend_count, int(ev.fields.get("cnt", 1)))
        elif key == "PDUR:TX":
            resp_hex = str(ev.fields.get("data", "")).upper()
            if len(resp_hex) >= 6 and resp_hex.startswith("7F") and resp_hex[4:6] == "78":
                pdur_pends = sum(
                    1 for pe in cur.events
                    if pe.mod == "PDUR" and pe.evt == "TX"
                    and str(pe.fields.get("data", "")).upper().startswith("7F")
                    and len(str(pe.fields.get("data", ""))) >= 6
                    and str(pe.fields.get("data", "")).upper()[4:6] == "78"
                )
                cur.pend_count = max(cur.pend_count, pdur_pends)
            else:
                cur.t_pdur_tx = ev.ts_us
                cur.channel = str(ev.fields.get("path", cur.channel))
                cur.resp_len = int(ev.fields.get("len", 0))
                cur.resp_data = resp_hex
        elif key == "CANTP:TXCF":
            cur.t_cantp_txcf = ev.ts_us
        elif key == "CANIF:TXCF":
            cur.t_canif_txcf = ev.ts_us
        elif key == "DCM:TXCF":
            cur.t_dcm_txcf = ev.ts_us
            cur.status = str(ev.fields.get("status", "UNKNOWN"))
            nrc = ev.fields.get("nrc", 0)
            cur.nrc = nrc if nrc != 0 else None
            if cur.sid is None:
                cur.sid = ev.fields.get("sid")
            close_current(defer_for_txcf=False)

    if awaiting_txcf is not None:
        finalize_tx(awaiting_txcf)
    close_current(defer_for_txcf=False)
    txs.sort(key=lambda t: t.tx_id)
    return txs


def export_perfetto_json(events: List[DiagEvent], txs: List[UdsTransaction], out_path: Path) -> None:
    """导出标准 Chrome Trace / Perfetto JSON（直接拖入 ui.perfetto.dev 查看）"""
    mod_tid = {"CANIF": 1, "CANTP": 2, "PDUR": 3, "IPCT": 4, "DCM": 5, "DIA": 6, "EVM": 7, "IPC": 8, "SYS": 9}
    trace_events: List[Dict[str, Any]] = [
        {"name": "process_name", "ph": "M", "pid": 1, "args": {"name": "J02 Rcore Diag Stack"}},
    ]
    for m, tid in mod_tid.items():
        trace_events.append({"name": "thread_name", "ph": "M", "pid": 1, "tid": tid, "args": {"name": m}})

    # 1. 原始瞬时事件点 (Instant)
    for ev in events:
        trace_events.append({
            "name": f"{ev.mod}:{ev.evt}",
            "cat": ev.mod,
            "ph": "i",
            "s": "t",
            "ts": ev.ts_us,
            "pid": 1,
            "tid": mod_tid.get(ev.mod, 6),
            "args": ev.fields,
        })

    # 2. 事务级 Span（各层耗时段）
    for tx in txs:
        sid_str = f"0x{tx.sid:02X}" if tx.sid is not None else "??"
        dur = max(1, tx.end_ts - tx.start_ts)
        trace_events.append({
            "name": f"TX#{tx.tx_id} SID={sid_str} [{tx.status}]",
            "cat": "UDS_TX",
            "ph": "X",
            "ts": tx.start_ts,
            "dur": dur,
            "pid": 1,
            "tid": 5,
            "args": {
                "channel": tx.channel,
                "nrc": f"0x{tx.nrc:02X}" if tx.nrc else "0x00",
                "pend_count": tx.pend_count,
                "anomalies": tx.anomalies,
            },
        })

    out_path.write_text(json.dumps({"traceEvents": trace_events}, indent=2), encoding="utf-8")


def export_csv(txs: List[UdsTransaction], out_path: Path) -> None:
    with out_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow([
            "TxId", "Channel", "SID", "Addr", "Status", "NRC", "PendCnt",
            "Start_us", "Total_us", "RxStack_us", "DcmProc_us", "TxStack_us",
            "ReqData", "RespLen", "RespData", "Anomalies"
        ])
        for tx in txs:
            rx_us = (tx.t_dcm_rx - (tx.t_canif_rx or tx.t_ipct_rx)) if (tx.t_dcm_rx and (tx.t_canif_rx or tx.t_ipct_rx)) else ""
            dcm_us = (tx.t_pdur_tx - tx.t_dcm_rx) if (tx.t_pdur_tx and tx.t_dcm_rx) else ""
            tx_us = (tx.t_canif_txcf - tx.t_pdur_tx) if (tx.t_canif_txcf and tx.t_pdur_tx) else ""
            w.writerow([
                tx.tx_id, tx.channel, f"0x{tx.sid:02X}" if tx.sid is not None else "-",
                tx.addr, tx.status, f"0x{tx.nrc:02X}" if tx.nrc else "0x00", tx.pend_count,
                tx.start_ts, tx.end_ts - tx.start_ts, rx_us, dcm_us, tx_us,
                tx.req_data, tx.resp_len, tx.resp_data, "; ".join(tx.anomalies)
            ])


def export_html(
    txs: List[UdsTransaction],
    warnings: List[str],
    out_path: Path,
    events: Optional[List[DiagEvent]] = None,
    source_name: str = "",
) -> None:
    rows = []
    for tx in txs:
        cls = "err" if tx.anomalies else ("warn" if tx.nrc else "ok")
        sid_s = f"0x{tx.sid:02X}" if tx.sid is not None else "-"
        nrc_s = f"0x{tx.nrc:02X}" if tx.nrc else "-"
        rows.append(
            f"<tr class='{cls}'><td>{tx.tx_id}</td><td>{tx.channel}</td><td>{sid_s}</td>"
            f"<td>{tx.addr}</td><td>{tx.status}</td><td>{nrc_s}</td><td>{tx.pend_count}</td>"
            f"<td>{tx.end_ts - tx.start_ts} us</td><td><code>{html.escape(tx.req_data)}</code></td>"
            f"<td>{tx.resp_len}B <code>{html.escape(tx.resp_data)}</code></td>"
            f"<td>{html.escape('; '.join(tx.anomalies) or 'OK')}</td></tr>"
        )
    biz_rows = []
    for ev in (events or []):
        if ev.mod in ("DIA", "EVM", "IPC"):
            bcls = "err" if ev.evt == "ERR" else "ok"
            seq_s = f"#{ev.seq}" if ev.seq is not None else "-"
            kv_s = " ".join(f"{k}={v}" for k, v in ev.fields.items())
            biz_rows.append(
                f"<tr class='{bcls}'><td>{seq_s}</td><td>{ev.ts_us}</td>"
                f"<td><b>{html.escape(ev.mod)}</b></td><td>{html.escape(ev.evt)}</td>"
                f"<td><code>{html.escape(kv_s)}</code></td></tr>"
            )
    biz_section = ""
    if biz_rows:
        biz_section = (
            f"<h3>业务事件流水 (DIA / EVM / IPC，共 {len(biz_rows)} 条)</h3>"
            "<table><thead><tr><th>Seq</th><th>时间(us)</th><th>模块</th><th>事件</th><th>字段明细</th></tr></thead>"
            f"<tbody>{''.join(biz_rows)}</tbody></table>"
        )
    warn_html = "".join(f"<li>{html.escape(w)}</li>" for w in warnings) or "<li>None</li>"
    doc = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>J02 DiagTrace Report</title>
<style>
body{{font-family:Segoe UI,sans-serif;margin:20px}}
table{{border-collapse:collapse;width:100%;font-size:13px;margin-bottom:18px}}
th,td{{border:1px solid #ddd;padding:6px 8px;text-align:left;word-break:break-all}}
th{{background:#f3f4f6}}
tr.ok{{background:#f0fdf4}} tr.warn{{background:#fefce8}} tr.err{{background:#fef2f2}}
</style></head><body>
<h2>J02 诊断全链路日志分析报告{f' — {html.escape(source_name)}' if source_name else ''}</h2>
<p>总事务数: <b>{len(txs)}</b> | 异常事务数: <b>{sum(1 for t in txs if t.anomalies)}</b></p>
<h3>全局告警 (Drop / Seq Gap / S3 回退 / IPC 异常)</h3><ul>{warn_html}</ul>
<h3>UDS 事务明细</h3>
<table><thead><tr>
<th>#</th><th>通道</th><th>SID</th><th>寻址</th><th>状态</th><th>NRC</th><th>0x78次</th><th>总耗时</th><th>请求(≤64B)</th><th>响应(总长+≤64B)</th><th>异常检测</th>
</tr></thead><tbody>{''.join(rows)}</tbody></table>
{biz_section}</body></html>"""
    out_path.write_text(doc, encoding="utf-8")


def export_index_html(file_summaries: List[Dict[str, Any]], out_path: Path) -> None:
    """多文件/目录模式下生成总览索引页，每个文件链接至独立报告目录"""
    rows = []
    for item in file_summaries:
        cls = "err" if (item["anomalies"] > 0 or item["warnings"] > 0) else "ok"
        sub = html.escape(item["subdir"])
        rows.append(
            f"<tr class='{cls}'><td><b>{html.escape(item['filename'])}</b></td>"
            f"<td>{item['events']}</td><td>{item['txs']}</td>"
            f"<td>{item['anomalies']}</td><td>{item['warnings']}</td>"
            f"<td><a href='{sub}/report.html'>report.html</a> | "
            f"<a href='{sub}/transactions.csv'>transactions.csv</a></td></tr>"
        )
    doc = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>J02 DiagTrace Multi-File Index</title>
<style>
body{{font-family:Segoe UI,sans-serif;margin:20px}}
table{{border-collapse:collapse;width:100%;font-size:13px}}
th,td{{border:1px solid #ddd;padding:6px 10px;text-align:left}}
th{{background:#f3f4f6}}
tr.ok{{background:#f0fdf4}} tr.err{{background:#fef2f2}}
</style></head><body>
<h2>J02 诊断日志多文件分析总览</h2>
<p>共解析文件数: <b>{len(file_summaries)}</b>（每个文件独立输出至对应子目录，不合并）</p>
<table><thead><tr>
<th>日志文件</th><th>事件数</th><th>UDS 事务数</th><th>异常事务数</th><th>全局告警数</th><th>独立报告</th>
</tr></thead><tbody>{''.join(rows)}</tbody></table></body></html>"""
    out_path.write_text(doc, encoding="utf-8")


def analyze_single_file(fp: Path, schema: Dict[str, Any], out_dir: Path) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    events, dlt_frames, warnings = parse_input(fp, schema)
    txs = correlate_transactions(events)

    export_perfetto_json(events, txs, out_dir / "trace.perfetto.json")
    export_csv(txs, out_dir / "transactions.csv")
    export_html(txs, warnings, out_dir / "report.html", events=events, source_name=fp.name)

    if dlt_frames:
        with (out_dir / "extracted.dlt").open("wb") as f:
            for fr in dlt_frames:
                f.write(DLT_SERIAL_HDR + fr)

    return {
        "filename": fp.name,
        "subdir": out_dir.name,
        "events": len(events),
        "txs": len(txs),
        "anomalies": sum(1 for t in txs if t.anomalies),
        "warnings": len(warnings),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="J02 DiagTrace Dual-Format Log Analyzer")
    ap.add_argument(
        "inputs",
        type=Path,
        nargs="+",
        help="输入日志文件、多个文件或整个 /log/mcu 目录（多文件/目录按文件分别输出独立报告，不合并）",
    )
    ap.add_argument("-o", "--out", type=Path, default=None, help="输出目录")
    args = ap.parse_args()

    base_dir = Path(__file__).resolve().parent
    schema = load_schema(base_dir / "generated" / "diag_trace_schema.json")
    first_in = args.inputs[0]
    default_out = (first_in / "diag_trace_report") if first_in.is_dir() else (first_in.parent / f"{first_in.stem}_report")
    out_dir = args.out or default_out
    out_dir.mkdir(parents=True, exist_ok=True)

    file_list = collect_input_files(args.inputs)
    if len(file_list) == 1 and not first_in.is_dir():
        info = analyze_single_file(file_list[0], schema, out_dir)
        print(f"[OK] [{info['filename']}] Parsed {info['events']} events -> {info['txs']} UDS transactions (anomalies={info['anomalies']})")
        print(f"     Reports: {out_dir}")
        return

    summaries: List[Dict[str, Any]] = []
    for fp in file_list:
        rel_label = str(fp.relative_to(first_in)).replace("\\", "/") if first_in.is_dir() else fp.name
        safe_sub = re.sub(r"[^A-Za-z0-9._-]", "_", rel_label)
        info = analyze_single_file(fp, schema, out_dir / safe_sub)
        info["filename"] = rel_label
        summaries.append(info)
        print(f"[OK] [{rel_label}] Parsed {info['events']} events -> {info['txs']} UDS transactions (anomalies={info['anomalies']}, warnings={info['warnings']})")

    export_index_html(summaries, out_dir / "index.html")
    print(f"[OK] Multi-file index: {out_dir / 'index.html'} ({len(summaries)} file(s))")


if __name__ == "__main__":
    main()
