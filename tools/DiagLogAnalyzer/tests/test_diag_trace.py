#!/usr/bin/env python3
"""端到端自测: 验证 KV 文本 / 方案 A [DLT] <hex> / 纯 .dlt 三种输入解析结果完全一致"""
from __future__ import annotations

import gzip
import struct
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from analyze import (
    DLT_SERIAL_HDR,
    correlate_transactions,
    export_csv,
    export_html,
    export_perfetto_json,
    load_schema,
    parse_input,
)


def build_dlt_frame(schema: Dict[str, Any], ts_us: int, mcnt: int, mod_evt: str, vals: Tuple[Any, ...]) -> bytes:
    ev_def = schema["events_by_mod_evt"][mod_evt]
    ecu = schema["ecu_id"].encode("ascii").ljust(4, b" ")[:4]
    apid = ev_def["apid"].encode("ascii").ljust(4, b" ")[:4]
    ctid = ev_def["ctid"].encode("ascii").ljust(4, b" ")[:4]

    payload = struct.pack("<I", ev_def["id"]) + struct.pack(ev_def["struct_fmt"], *vals)
    total_len = 12 + 10 + len(payload)
    htyp = 0x35  # UEH(0x01) | WEID(0x04) | WTMS(0x10) | VERS=1(0x20), little-endian payload
    tmsp_01ms = ts_us // 100
    std_hdr = struct.pack(">BBH4sI", htyp, mcnt & 0xFF, total_len, ecu, tmsp_01ms)
    ext_hdr = struct.pack(">BB4s4s", 0x40, len(ev_def["fields"]), apid, ctid)
    return std_hdr + ext_hdr + payload


def build_kv_line(schema: Dict[str, Any], seq: int, ts_us: int, mod_evt: str, vals: Tuple[Any, ...]) -> str:
    ev_def = schema["events_by_mod_evt"][mod_evt]
    enums = schema["enums"]
    parts = []
    for fdef, v in zip(ev_def["fields"], vals):
        name = fdef["name"]
        if "enum" in fdef:
            parts.append(f"{name}={enums[fdef['enum']][str(v)]}")
        elif fdef["type"] in ("bytes8", "bytes64"):
            parts.append(f"{name}={v.hex().upper()}")
        elif fdef.get("fmt") == "hex0x":
            parts.append(f"{name}=0x{v:X}")
        elif fdef.get("fmt") == "hex2":
            parts.append(f"{name}={v:02X}")
        else:
            parts.append(f"{name}={v}")
    return f"[12.345678 0] [#{seq}][{ts_us}][{ev_def['mod']}][{ev_def['evt']}] " + " ".join(parts)


def main() -> None:
    base_dir = Path(__file__).resolve().parent.parent
    schema = load_schema(base_dir / "generated" / "diag_trace_schema.json")

    # 4 个典型 J02 场景（时间戳对齐到 100us，与 DLT 0.1ms 精度完全一致）
    sample_events: List[Tuple[int, str, Tuple[Any, ...]]] = [
        # 场景 1: DoCAN 10 01 -> 50 01 完整链路
        (10_240_100, "CANIF:RX",   (0x754, 26, 8, bytes.fromhex("0210010000000000"))),
        (10_240_200, "CANTP:RX",   (0, 2, 0, 0)),
        (10_240_200, "PDUR:RX",    (0, 0, 2, 0)),
        (10_240_300, "DCM:RX",     (0, 2, 0x10, 0, 0x01, 0x00, bytes.fromhex("1001000000000000"))),
        (10_240_400, "DCM:FSM",    (0, 0x01, 0x01, 0)),
        (10_240_500, "PDUR:TX",    (0, 0, 6, 0, 0, bytes.fromhex("5001003201F40000"))),
        (10_240_600, "CANTP:TXCF", (0, 0)),
        (10_240_700, "CANIF:TXCF", (0x75C, 15, 0)),
        (10_240_800, "DCM:TXCF",   (0, 0x10, 0, 0, 0x00, 500)),

        # 场景 2: DoCAN 27 03 -> 7F 27 7F 负响应
        (10_300_000, "CANIF:RX",   (0x754, 26, 8, bytes.fromhex("0227030000000000"))),
        (10_300_100, "DCM:RX",     (0, 2, 0x27, 0, 0x01, 0x00, bytes.fromhex("2703000000000000"))),
        (10_300_300, "PDUR:TX",    (0, 0, 3, 0, 0, bytes.fromhex("7F277F0000000000"))),
        (10_300_400, "DCM:TXCF",   (0, 0x27, 0, 2, 0x7F, 300)),

        # 场景 3: DoCAN 31 01 02 03 触发 2 次 0x78 Pending 后成功
        (10_400_000, "CANIF:RX",   (0x754, 26, 8, bytes.fromhex("0431010203000000"))),
        (10_400_100, "DCM:RX",     (0, 4, 0x31, 0, 0x03, 0x01, bytes.fromhex("3101020300000000"))),
        (10_445_000, "DCM:PEND",   (0, 0x31, 1, 44_900)),
        (10_800_000, "DCM:PEND",   (0, 0x31, 2, 399_900)),
        (10_900_000, "PDUR:TX",    (0, 0, 5, 0, 0, bytes.fromhex("7101020300000000"))),
        (10_900_200, "DCM:TXCF",   (0, 0x31, 0, 0, 0x00, 500_100)),

        # 场景 4: DoIP/IPC 互斥冲突 (NRC 0x21) + S3 超时回退
        (11_000_000, "IPCT:RX",    (0, 2, 42, 0x10, 0x03, 0x00, 0)),
        (11_000_500, "IPCT:MUTX",  (1, 0x10, 0x03, 0, 1)),
        (16_000_000, "DCM:FSM",    (0, 0x03, 0x01, 1)),
    ]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        kv_file = tmp_dir / "acore_kv.log"
        dlt_hex_file = tmp_dir / "acore_dlt_planA.log"
        dlt_bin_file = tmp_dir / "extracted.dlt"

        kv_lines = ["[10.000000 0] Boot normal log noise line..."]
        dlt_hex_lines = ["[10.000000 0] Boot normal log noise line..."]
        raw_frames = []

        for idx, (ts_us, mod_evt, vals) in enumerate(sample_events):
            kv_lines.append(build_kv_line(schema, idx, ts_us, mod_evt, vals))
            frame = build_dlt_frame(schema, ts_us, idx, mod_evt, vals)
            raw_frames.append(frame)
            if len(frame) <= 96:
                dlt_hex_lines.append(f"[12.345678 0] [DLT] {frame.hex().upper()}")
            else:
                chunks = [frame[i:i + 96] for i in range(0, len(frame), 96)]
                for ci, ch in enumerate(chunks, 1):
                    dlt_hex_lines.append(f"[12.345678 0] [DLT:{ci}/{len(chunks)}] {ch.hex().upper()}")

        kv_file.write_text("\n".join(kv_lines) + "\n", encoding="utf-8")
        dlt_hex_file.write_text("\n".join(dlt_hex_lines) + "\n", encoding="utf-8")
        with dlt_bin_file.open("wb") as f:
            for fr in raw_frames:
                f.write(DLT_SERIAL_HDR + fr)

        ev_kv, _, w_kv = parse_input(kv_file, schema)
        ev_dlt_a, fr_a, w_dlt_a = parse_input(dlt_hex_file, schema)
        ev_dlt_bin, _, w_dlt_bin = parse_input(dlt_bin_file, schema)

        assert len(ev_kv) == len(ev_dlt_a) == len(ev_dlt_bin) == len(sample_events), (
            f"Event count mismatch: {len(ev_kv)}, {len(ev_dlt_a)}, {len(ev_dlt_bin)}"
        )
        assert len(fr_a) == len(sample_events)

        tx_kv = correlate_transactions(ev_kv)
        tx_dlt_a = correlate_transactions(ev_dlt_a)
        tx_dlt_bin = correlate_transactions(ev_dlt_bin)

        def sig(txs):
            return [(t.tx_id, t.channel, t.sid, t.status, t.nrc, t.pend_count, t.anomalies) for t in txs]

        assert sig(tx_kv) == sig(tx_dlt_a) == sig(tx_dlt_bin), (
            f"Transaction mismatch:\nKV={sig(tx_kv)}\nDLT_A={sig(tx_dlt_a)}\nDLT_BIN={sig(tx_dlt_bin)}"
        )
        assert w_kv == w_dlt_a == w_dlt_bin and len(w_kv) == 1, f"Unexpected warnings: {w_kv}"

        # 验证目录轮转归档拼接 (message.1.gz -> message.0 -> message)
        rot_dir = tmp_dir / "mcu_logs"
        rot_dir.mkdir()
        n_split = len(kv_lines) // 3
        with gzip.open(rot_dir / "message.1.gz", "wt", encoding="utf-8") as gz:
            gz.write("\n".join(kv_lines[:n_split]) + "\n")
        (rot_dir / "message.0").write_text("\n".join(kv_lines[n_split:2 * n_split]) + "\n", encoding="utf-8")
        (rot_dir / "message").write_text("\n".join(kv_lines[2 * n_split:]) + "\n", encoding="utf-8")
        ev_dir, _, w_dir = parse_input(rot_dir, schema)
        assert len(ev_dir) == len(ev_kv) and w_dir == w_kv, f"Rotated dir mismatch: {len(ev_dir)} vs {len(ev_kv)}, {w_dir}"

        # 验证 3 种输出导出无异常
        export_perfetto_json(ev_dlt_a, tx_dlt_a, tmp_dir / "trace.perfetto.json")
        export_csv(tx_dlt_a, tmp_dir / "transactions.csv")
        export_html(tx_dlt_a, w_dlt_a, tmp_dir / "report.html", events=ev_dlt_a)

        print("[PASS] KV / Plan-A [DLT] / Pure .dlt / Rotated Dir (.gz) parity verified!")
        for t in tx_dlt_a:
            print(
                f"  TX#{t.tx_id} [{t.channel:3s}] SID=0x{t.sid:02X} status={t.status:<10s} "
                f"nrc={'0x%02X' % t.nrc if t.nrc else '----'} pend={t.pend_count} "
                f"dur={t.end_ts - t.start_ts}us anomalies={t.anomalies}"
            )
        print(f"  Global warnings: {w_dlt_a}")


if __name__ == "__main__":
    main()
