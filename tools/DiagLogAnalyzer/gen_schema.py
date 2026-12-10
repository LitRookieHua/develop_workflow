#!/usr/bin/env python3
"""从单一真源 schema/diag_trace_schema.yaml 一键生成五端产物:
1. generated/DiagTrace_Events.h     — MCU C 事件 ID、枚举、packed 结构体、DLT 元数据表
2. generated/DiagTrace.h            — MCU C 配置宏、运行时控制结构与 API 声明
3. generated/DiagTrace.c            — MCU C 无锁 RingBuffer、10ms 刷出、KV/DLT 编码与 API 实现
4. generated/j02_diag_trace.xml     — 标准 AUTOSAR DLT Non-Verbose Fibex (供 dlt-viewer 导入)
5. generated/diag_trace_schema.json — Python 解析器事件字典

用法:
  python3 gen_schema.py                   # 仅生成到 generated/
  python3 gen_schema.py --sync            # 生成并同步拷贝 3 个 C 文件到目标工程，同时检查 os_cfg 挂载
  python3 gen_schema.py --sync --wire-os  # 若 os_cfg 尚未挂载 DiagTrace_MainFunction_10ms() 则自动插入
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Tuple
import yaml

TYPE_INFO: Dict[str, Tuple[str, str, int, str]] = {
    # schema_type: (c_type, struct_fmt, byte_size, fibex_base_type)
    "u8":      ("uint8",  "B",   1,  "A_UINT8"),
    "u16":     ("uint16", "H",   2,  "A_UINT16"),
    "u32":     ("uint32", "I",   4,  "A_UINT32"),
    "bytes8":  ("uint8",  "8s",  8,  "A_BYTEFIELD"),
    "bytes64": ("uint8",  "64s", 64, "A_BYTEFIELD"),
}

MAX_PAYLOAD_LEN = 72


def compute_payload_size(fields: List[Dict[str, Any]]) -> int:
    total = 0
    for f in fields:
        total += TYPE_INFO[f["type"]][2]
    if total > MAX_PAYLOAD_LEN:
        raise ValueError(f"Event payload size {total}B exceeds {MAX_PAYLOAD_LEN}B RingBuffer slot limit!")
    return total


def _ordered_modules(schema: Dict[str, Any]) -> List[str]:
    mods: List[str] = []
    for ev in schema["events"]:
        m = ev["mod"]
        if m != "SYS" and m not in mods:
            mods.append(m)
    return mods


def generate_events_h(schema: Dict[str, Any]) -> str:
    ecu_id = schema["ecu_id"]
    lines: List[str] = [
        "/* ==========================================================================",
        " * AUTO-GENERATED FILE — DO NOT EDIT MANUALLY",
        " * Source: tools/trace/schema/diag_trace_schema.yaml",
        " * ========================================================================== */",
        "#ifndef DIAG_TRACE_EVENTS_H_",
        "#define DIAG_TRACE_EVENTS_H_",
        "",
        "#include \"Std_Types.h\"",
        "",
        f"#define DIAG_TRACE_ECU_ID_STR       \"{ecu_id}\"",
        f"#define DIAG_TRACE_MAX_PAYLOAD_LEN  ({MAX_PAYLOAD_LEN}u)",
        "",
        "/* ---------------- Enumerations ---------------- */",
    ]

    for ename, mapping in schema.get("enums", {}).items():
        prefix = f"DIAG_TRACE_{ename.upper()}"
        lines.append(f"/* {ename} */")
        for k, v in mapping.items():
            lines.append(f"#define {prefix}_{v:<12s} ({int(k)}u)")
        lines.append("")

    lines.append("/* ---------------- Event MsgIDs (32-bit DLT Non-Verbose ID) ---------------- */")
    for ev in schema["events"]:
        lines.append(f"#define DIAG_EVT_{ev['name']:<14s} (0x{int(ev['id']):08X}u)  /* {ev['desc']} */")
    lines.append("")

    lines.append(f"/* ---------------- Packed Event Payload Structs (<= {MAX_PAYLOAD_LEN} Bytes) ---------------- */")
    for ev in schema["events"]:
        sz = compute_payload_size(ev["fields"])
        lines.append(f"/* {ev['name']} ({sz} bytes) */")
        lines.append("typedef struct __attribute__((packed)) {")
        for f in ev["fields"]:
            ctype = TYPE_INFO[f["type"]][0]
            if f["type"] == "bytes8":
                lines.append(f"    {ctype} {f['name']}[8];")
            elif f["type"] == "bytes64":
                lines.append(f"    {ctype} {f['name']}[64];")
            else:
                lines.append(f"    {ctype} {f['name']};")
        lines.append(f"}} DiagTrace_{ev['name']}_t;")
        lines.append("")

    lines.append("/* ---------------- Event Metadata Table (APID / CTID / Level) ---------------- */")
    lines.append("typedef struct {")
    lines.append("    uint32      msgId;")
    lines.append("    const char *mod;")
    lines.append("    const char *evt;")
    lines.append("    char        apid[4];")
    lines.append("    char        ctid[4];")
    lines.append("    uint8       noar;")
    lines.append("    uint8       level;      /* 1=L1, 2=L2 */")
    lines.append("    uint8       dltLogLvl;  /* 2=ERR, 3=WARN, 4=INFO */")
    lines.append("    uint8       payloadLen;")
    lines.append("} DiagTrace_EvtMeta_t;")
    lines.append("")

    dlt_lvl_map = {"FATAL": 1, "ERROR": 2, "WARN": 3, "INFO": 4, "DEBUG": 5, "VERBOSE": 6}
    lines.append(f"#define DIAG_TRACE_EVENT_COUNT ({len(schema['events'])}u)")
    lines.append("static const DiagTrace_EvtMeta_t g_DiagTraceEvtMeta[DIAG_TRACE_EVENT_COUNT] = {")
    for ev in schema["events"]:
        sz = compute_payload_size(ev["fields"])
        apid = ev["apid"].ljust(4)[:4]
        ctid = ev["ctid"].ljust(4)[:4]
        lvl = 1 if ev["level"] == "L1" else 2
        dlvl = dlt_lvl_map.get(ev["dlt_level"], 4)
        apid_c = ", ".join(f"'{c}'" for c in apid)
        ctid_c = ", ".join(f"'{c}'" for c in ctid)
        lines.append(
            f"    {{ 0x{int(ev['id']):08X}u, \"{ev['mod']}\", \"{ev['evt']}\", "
            f"{{ {apid_c} }}, {{ {ctid_c} }}, {len(ev['fields'])}u, {lvl}u, {dlvl}u, {sz}u }},"
        )
    lines.append("};")
    lines.append("")
    lines.append("#endif /* DIAG_TRACE_EVENTS_H_ */")
    return "\n".join(lines) + "\n"


def generate_diag_trace_h(schema: Dict[str, Any]) -> str:
    mods = _ordered_modules(schema)
    rx_ids = [int(x) for x in schema.get("diag_can_rx_ids", [0x754, 0x7DF, 0x700])]
    tx_id = int(schema.get("diag_can_tx_id", 0x75C))
    all_mask = (1 << len(mods)) - 1

    lines: List[str] = [
        "/* ==========================================================================",
        " * AUTO-GENERATED FILE — DO NOT EDIT MANUALLY",
        " * Source: tools/trace/schema/diag_trace_schema.yaml (via gen_schema.py)",
        " * Full-Chain Diagnostic Trace Logging Module (DiagTrace)",
        " * Supports dual format:",
        " *   1. Normalized KV Text      -> LogSyncAcoreOnly (/log/mcu/message)",
        " *   2. AUTOSAR DLT Non-Verbose -> Plan-A [DLT] <HEX> via LogSyncAcoreOnly",
        " *                                 (with weak DiagTrace_SendDltRaw hook)",
        " * ========================================================================== */",
        "#ifndef DIAG_TRACE_H_",
        "#define DIAG_TRACE_H_",
        "",
        "#include \"Std_Types.h\"",
        "#include \"DiagTrace_Events.h\"",
        "",
        "#ifdef __cplusplus",
        "extern \"C\" {",
        "#endif",
        "",
        "/* ---------------- Format & Compile-Time Switches ---------------- */",
        "typedef enum {",
        "    DIAG_TRACE_FMT_OFF = 0u,",
        "    DIAG_TRACE_FMT_KV  = 1u,",
        "    DIAG_TRACE_FMT_DLT = 2u",
        "} DiagTrace_Format_t;",
        "",
        "#ifndef DIAG_TRACE_SUPPORT_KV",
        "#define DIAG_TRACE_SUPPORT_KV       STD_ON",
        "#endif",
        "",
        "#ifndef DIAG_TRACE_SUPPORT_DLT",
        "#define DIAG_TRACE_SUPPORT_DLT      STD_ON",
        "#endif",
        "",
        "#ifndef DIAG_TRACE_DEFAULT_FMT",
        "#define DIAG_TRACE_DEFAULT_FMT      DIAG_TRACE_FMT_KV",
        "#endif",
        "",
        "/* Module enable bitmask (auto-generated from schema) */",
    ]
    for idx, mod in enumerate(mods):
        lines.append(f"#define DIAG_TRACE_MOD_{mod:<12s} (1u << {idx})")
    lines.append(f"#define DIAG_TRACE_MOD_ALL          (0x{all_mask:02X}u)")
    lines.append("")
    lines.append("/* Diagnostic CAN ID whitelist (auto-generated from schema) */")
    for idx, cid in enumerate(rx_ids):
        lines.append(f"#define DIAG_TRACE_CANID_RX_{idx:<7d} (0x{cid:03X}u)")
    lines.append(f"#define DIAG_TRACE_CANID_TX_0       (0x{tx_id:03X}u)")
    lines.append("#define DIAG_TRACE_J02_CANID_PHYS_TX DIAG_TRACE_CANID_TX_0")
    lines.extend([
        "",
        "typedef struct {",
        "    DiagTrace_Format_t fmt;          /* KV / DLT / OFF */",
        "    uint8              level;        /* 1=L1 summary, 2=L2 full-chain */",
        "    uint16             modMask;      /* DIAG_TRACE_MOD_* */",
        "    uint8              suppress3E80; /* 1=suppress normal 3E 80 keepalive */",
        "} DiagTrace_Ctrl_t;",
        "",
        "extern volatile DiagTrace_Ctrl_t g_DiagTraceCtrl;",
        "",
        "/* ---------------- Core Emit & 10ms Consumer ---------------- */",
        "void DiagTrace_MainFunction_10ms(void);",
        "void DiagTrace_SendDltRaw(const uint8 *frame, uint16 len);",
        "",
        "/* ---------------- Layer-Specific Instrumentation APIs ---------------- */",
        "/* CanIf (Cat2 ISR) */",
        "void DiagTrace_LogCanIfRx(uint32 canId, uint16 pduId, uint8 dlc, const uint8 *data);",
        "void DiagTrace_LogCanIfTxCf(uint32 canId, uint16 pduId, uint8 res);",
        "void DiagTrace_LogCanIfBusOff(uint8 ctrlId, uint8 errCode);",
        "",
        "/* CanTp (Cat2 ISR / Task) */",
        "void DiagTrace_LogCanTpRx(uint16 sduId, uint16 len, uint8 stage, uint8 res);",
        "void DiagTrace_LogCanTpTxCf(uint16 sduId, uint8 res);",
        "void DiagTrace_LogCanTpErr(uint16 sduId, uint8 errCode);",
        "",
        "/* PduR (Cat2 ISR / Task) */",
        "void DiagTrace_LogPduRRx(uint16 srcPdu, uint16 dstPdu, uint16 len, uint8 ret);",
        "void DiagTrace_LogPduRTx(uint16 srcPdu, uint16 dstPdu, uint16 len, uint8 path, uint8 ret, const uint8 *data);",
        "void DiagTrace_NotifyTxResponse(const uint8 *sduData, uint16 sduLen);",
        "",
        "/* DCM (Task) */",
        "void DiagTrace_LogDcmRx(uint16 connId, uint16 len, uint8 sid, uint8 addr,",
        "                        uint8 ses, uint8 sec, const uint8 *data);",
        "void DiagTrace_LogDcmTxCf(uint16 connId, uint8 sid, uint8 addr, uint8 status, uint8 nrc);",
        "void DiagTrace_LogDcmPend(uint16 connId, uint8 sid);",
        "void DiagTrace_LogDcmFsm(uint8 item, uint8 fromV, uint8 toV, uint8 reason);",
        "",
        "/* DoIP / IPC (Cat1 ISR + Task) */",
        "void DiagTrace_LogIpcRx(uint8 ch, uint16 len, uint16 seq, const uint8 *data, uint8 ovw);",
        "void DiagTrace_LogIpcMutx(uint8 ch, uint8 sid, uint8 sub, uint8 owner, uint8 decision);",
        "",
        "/* DIA / EVM / IPC Business Modules (Task) */",
        "void DiagTrace_LogDiaSec(uint8 lvl, uint8 op, uint8 errCnt, uint8 res);",
        "void DiagTrace_LogDiaRid(uint16 rid, uint8 sub, uint8 stage, uint8 nrc, uint8 detail);",
        "void DiagTrace_LogDiaOta(uint8 cmd, uint8 status, uint16 detail);",
        "void DiagTrace_LogDiaCal(uint8 ctype, uint8 stage, uint8 prog, uint8 cam, uint16 code);",
        "void DiagTrace_LogEvmEc(uint32 prevMask, uint32 curMask);",
        "void DiagTrace_LogEvmDtc(uint32 dtcId, uint8 oldSt, uint8 newSt);",
        "void DiagTrace_LogIpcErr(uint8 ins, uint8 ch, uint8 errType, uint8 detail, uint16 len);",
        "void DiagTrace_LogIpcDataRx(uint8 ins, uint8 ch, uint16 len, const uint8 *data);",
        "void DiagTrace_LogIpcDataTx(uint8 ins, uint8 ch, uint16 len, const uint8 *data);",
        "",
        "#ifdef __cplusplus",
        "}",
        "#endif",
        "",
        "#endif /* DIAG_TRACE_H_ */",
    ])
    return "\n".join(lines) + "\n"


def _build_kv_flush_body(schema: Dict[str, Any]) -> str:
    """动态生成 DiagTrace_FlushKv 中全部枚举字符串表与 switch-case 分支"""
    enums = schema.get("enums", {})
    lines: List[str] = []
    for ename, mapping in enums.items():
        ordered = [mapping[k] for k in sorted(mapping.keys(), key=int)]
        vals = ", ".join(f'"{v}"' for v in ordered)
        lines.append(f"    static const char *const s_Enum_{ename}[] = {{ {vals} }};")
    lines.append("    static char hexBuf[129];")
    lines.append("")
    lines.append("    switch (slot->msgId)")
    lines.append("    {")

    for ev in schema["events"]:
        ev_name = ev["name"]
        mod = ev["mod"]
        evt = ev["evt"]
        fields = ev["fields"]
        field_names = {f["name"] for f in fields}

        lines.append(f"        case DIAG_EVT_{ev_name}:")
        lines.append("        {")
        lines.append(f"            const DiagTrace_{ev_name}_t *p = (const DiagTrace_{ev_name}_t *)slot->payload;")

        fmt_parts: List[str] = []
        args: List[str] = ["slot->seq", "slot->ts_us"]

        for f in fields:
            fname = f["name"]
            ftype = f["type"]
            if ftype in ("bytes8", "bytes64"):
                max_b = 8 if ftype == "bytes8" else 64
                if "len" in field_names:
                    len_expr = f"DiagTrace_MinU8(p->len, {max_b}u)"
                elif "dlc" in field_names:
                    len_expr = f"DiagTrace_MinU8((uint16)p->dlc, {max_b}u)"
                else:
                    len_expr = f"{max_b}u"
                lines.append(f"            DiagTrace_BytesToHex(p->{fname}, {len_expr}, hexBuf);")
                fmt_parts.append(f"{fname}=%s")
                args.append("hexBuf")
            elif "enum" in f:
                ename = f["enum"]
                ecnt = len(enums[ename])
                fmt_parts.append(f"{fname}=%s")
                args.append(f"DiagTrace_StrOr(s_Enum_{ename}, {ecnt}u, p->{fname})")
            else:
                ffmt = f.get("fmt", "dec")
                if ffmt == "hex0x":
                    fmt_parts.append(f"{fname}=0x%X")
                elif ffmt == "hex2":
                    fmt_parts.append(f"{fname}=%02X")
                else:
                    fmt_parts.append(f"{fname}=%u")
                arg_expr = f"p->{fname}" if ftype == "u32" else f"(uint32)p->{fname}"
                args.append(arg_expr)

        fmt_str = f"[#%u][%u][{mod}][{evt}] " + " ".join(fmt_parts) + r"\r\n"
        lines.append(f'            LogSyncAcoreOnly("{fmt_str}",')
        lines.append(f"                             {', '.join(args)});")
        lines.append("            break;")
        lines.append("        }")

    lines.append("        default:")
    lines.append("            break;")
    lines.append("    }")
    return "\n".join(lines)


def generate_diag_trace_c(schema: Dict[str, Any]) -> str:
    rx_ids = [int(x) for x in schema.get("diag_can_rx_ids", [0x754, 0x7DF, 0x700])]
    rx_cond = " &&\n        ".join(f"(stdId != DIAG_TRACE_CANID_RX_{i})" for i in range(len(rx_ids)))
    kv_body = _build_kv_flush_body(schema)

    return f'''/* ==========================================================================
 * AUTO-GENERATED FILE — DO NOT EDIT MANUALLY
 * Source: tools/trace/schema/diag_trace_schema.yaml (via gen_schema.py)
 * - Cat1/Cat2 ISR-safe lock-free RingBuffer (256 slots static RAM)
 * - Single 10ms consumer preserves strict microsecond ordering across ISR & Task
 * - Dual backend: Normalized KV Text | AUTOSAR DLT v1 Non-Verbose (Plan A)
 * ========================================================================== */
#include "DiagTrace.h"
#include "Os.h"
#include "Log.h"
#include <string.h>

extern uint64 Log_GetTimeUs(void);

#define DIAG_TRACE_RING_DEPTH         (256u)
#define DIAG_TRACE_RING_MASK          (DIAG_TRACE_RING_DEPTH - 1u)
#define DIAG_TRACE_MAX_FLUSH_PER_10MS (8u)
/* Log.h LOG_SINGLE_TOTAL_LEN=256, prefix worst 40B + CRLF/NUL 3B -> safe body budget <= 210B */
#define DIAG_TRACE_ACORE_BODY_MAX     (210u)
/* Single-line Plan-A DLT hex chunk: "[DLT:1/2] "(10B) + 96*2(192B) + "\\r\\n"(2B) = 204B <= 210B */
#define DIAG_TRACE_DLT_CHUNK_BYTES    (96u)

typedef struct {{
    uint32 seq;
    uint32 ts_us;
    uint32 msgId;
    uint8  payloadLen;
    uint8  ready;
    uint8  payload[DIAG_TRACE_MAX_PAYLOAD_LEN];
}} DiagTrace_Slot_t;

/* Runtime control: default KV + L2 full-chain */
volatile DiagTrace_Ctrl_t g_DiagTraceCtrl = {{
    DIAG_TRACE_DEFAULT_FMT,
    2u,
    DIAG_TRACE_MOD_ALL,
    1u
}};

static DiagTrace_Slot_t s_DiagRing[DIAG_TRACE_RING_DEPTH];
static volatile uint32  s_RingWrIdx       = 0u;
static volatile uint32  s_RingRdIdx       = 0u;
static volatile uint32  s_RingDropCnt     = 0u;
static volatile uint32  s_SeqCounter      = 0u;

/* DCM timing & NRC tracker */
static uint32 s_DiagRxStartUs  = 0u;
static uint32 s_DcmReqStartUs  = 0u;
static uint16 s_DcmActiveConn  = 0u;
static uint8  s_DcmActiveSid   = 0u;
static uint8  s_DcmPendCnt     = 0u;
static uint8  s_DcmLastNrcSid  = 0u;
static uint8  s_DcmLastNrcCode = 0u;

static const char s_HexTbl[16] = {{
    '0','1','2','3','4','5','6','7','8','9','A','B','C','D','E','F'
}};

static uint32 DiagTrace_NowUs(void)
{{
    return (uint32)(Log_GetTimeUs() & 0xFFFFFFFFu);
}}

static uint8 DiagTrace_MinU8(uint16 len, uint8 maxLen)
{{
    return (len > (uint16)maxLen) ? maxLen : (uint8)len;
}}

static void DiagTrace_BytesToHex(const uint8 *src, uint8 len, char *dst)
{{
    uint8 i;
    for (i = 0u; i < len; i++)
    {{
        dst[2u * i]        = s_HexTbl[(src[i] >> 4u) & 0x0Fu];
        dst[(2u * i) + 1u] = s_HexTbl[src[i] & 0x0Fu];
    }}
    dst[2u * len] = '\\0';
}}

static boolean DiagTrace_IsEnabled(uint16 modBit, uint8 reqLevel)
{{
    if (g_DiagTraceCtrl.fmt == DIAG_TRACE_FMT_OFF)
    {{
        return FALSE;
    }}
    if ((g_DiagTraceCtrl.modMask & modBit) == 0u)
    {{
        return FALSE;
    }}
    if (g_DiagTraceCtrl.level < reqLevel)
    {{
        return FALSE;
    }}
    return TRUE;
}}

/* Cat1 / Cat2 / Task safe enqueue (< 2us, zero snprintf, zero OS lock) */
static void DiagTrace_Emit(uint32 msgId, const void *payload, uint8 payloadLen)
{{
    uint32 slotIdx;
    uint32 seq;
    uint8  copyLen = (payloadLen > DIAG_TRACE_MAX_PAYLOAD_LEN) ? DIAG_TRACE_MAX_PAYLOAD_LEN : payloadLen;
    uint32 nowUs   = DiagTrace_NowUs();

    SuspendAllInterrupts();
    seq = s_SeqCounter++;
    if ((s_RingWrIdx - s_RingRdIdx) >= DIAG_TRACE_RING_DEPTH)
    {{
        s_RingDropCnt++;
        ResumeAllInterrupts();
        return;
    }}
    slotIdx = s_RingWrIdx & DIAG_TRACE_RING_MASK;
    s_RingWrIdx++;
    s_DiagRing[slotIdx].ready      = 0u;
    s_DiagRing[slotIdx].seq        = seq;
    s_DiagRing[slotIdx].ts_us      = nowUs;
    s_DiagRing[slotIdx].msgId      = msgId;
    s_DiagRing[slotIdx].payloadLen = copyLen;
    if ((payload != NULL_PTR) && (copyLen > 0u))
    {{
        (void)memcpy(s_DiagRing[slotIdx].payload, payload, copyLen);
    }}
    s_DiagRing[slotIdx].ready = 1u;
    ResumeAllInterrupts();
}}

/* ---------------- Weak Hook for DLT Output (Plan A Default, <=256B Chunked) ---------------- */
#if defined(__GNUC__)
__attribute__((weak))
#endif
void DiagTrace_SendDltRaw(const uint8 *frame, uint16 len)
{{
#if (DIAG_TRACE_SUPPORT_DLT == STD_ON)
    static char s_DltHexBuf[(DIAG_TRACE_DLT_CHUNK_BYTES * 2u) + 1u];
    uint16 totalChunks;
    uint16 chunkIdx;
    uint16 offset;

    if ((frame == NULL_PTR) || (len == 0u))
    {{
        return;
    }}

    if (len <= DIAG_TRACE_DLT_CHUNK_BYTES)
    {{
        DiagTrace_BytesToHex(frame, (uint8)len, s_DltHexBuf);
        LogSyncAcoreOnly("[DLT] %s\\r\\n", s_DltHexBuf);
        return;
    }}

    totalChunks = (uint16)((len + DIAG_TRACE_DLT_CHUNK_BYTES - 1u) / DIAG_TRACE_DLT_CHUNK_BYTES);
    offset = 0u;
    for (chunkIdx = 1u; chunkIdx <= totalChunks; chunkIdx++)
    {{
        uint16 remain = (uint16)(len - offset);
        uint8  n      = (remain > DIAG_TRACE_DLT_CHUNK_BYTES) ? (uint8)DIAG_TRACE_DLT_CHUNK_BYTES : (uint8)remain;
        DiagTrace_BytesToHex(&frame[offset], n, s_DltHexBuf);
        LogSyncAcoreOnly("[DLT:%u/%u] %s\\r\\n", (uint32)chunkIdx, (uint32)totalChunks, s_DltHexBuf);
        offset = (uint16)(offset + n);
    }}
#else
    (void)frame;
    (void)len;
#endif
}}

static const DiagTrace_EvtMeta_t *DiagTrace_FindMeta(uint32 msgId)
{{
    uint32 i;
    for (i = 0u; i < DIAG_TRACE_EVENT_COUNT; i++)
    {{
        if (g_DiagTraceEvtMeta[i].msgId == msgId)
        {{
            return &g_DiagTraceEvtMeta[i];
        }}
    }}
    return NULL_PTR;
}}

#if (DIAG_TRACE_SUPPORT_DLT == STD_ON)
static void DiagTrace_FlushDlt(const DiagTrace_Slot_t *slot)
{{
    const DiagTrace_EvtMeta_t *meta = DiagTrace_FindMeta(slot->msgId);
    static uint8 frame[DIAG_TRACE_MAX_PAYLOAD_LEN + 32u];
    uint16 totalLen;
    uint32 tmsp01ms;

    if (meta == NULL_PTR)
    {{
        return;
    }}
    totalLen = (uint16)(12u + 10u + 4u + slot->payloadLen);
    if (totalLen > sizeof(frame))
    {{
        return;
    }}
    tmsp01ms = slot->ts_us / 100u;

    /* Standard Header (12B): HTYP=0x35 (UEH|WEID|WTMS|VERS=1, LE payload) */
    frame[0]  = 0x35u;
    frame[1]  = (uint8)(slot->seq & 0xFFu);
    frame[2]  = (uint8)((totalLen >> 8u) & 0xFFu);
    frame[3]  = (uint8)(totalLen & 0xFFu);
    frame[4]  = (uint8)DIAG_TRACE_ECU_ID_STR[0];
    frame[5]  = (uint8)DIAG_TRACE_ECU_ID_STR[1];
    frame[6]  = (uint8)DIAG_TRACE_ECU_ID_STR[2];
    frame[7]  = (uint8)DIAG_TRACE_ECU_ID_STR[3];
    frame[8]  = (uint8)((tmsp01ms >> 24u) & 0xFFu);
    frame[9]  = (uint8)((tmsp01ms >> 16u) & 0xFFu);
    frame[10] = (uint8)((tmsp01ms >> 8u) & 0xFFu);
    frame[11] = (uint8)(tmsp01ms & 0xFFu);

    /* Extended Header (10B): MSIN = Non-Verbose | Log | dltLogLvl */
    frame[12] = (uint8)((meta->dltLogLvl << 4u) & 0xF0u);
    frame[13] = meta->noar;
    frame[14] = (uint8)meta->apid[0];
    frame[15] = (uint8)meta->apid[1];
    frame[16] = (uint8)meta->apid[2];
    frame[17] = (uint8)meta->apid[3];
    frame[18] = (uint8)meta->ctid[0];
    frame[19] = (uint8)meta->ctid[1];
    frame[20] = (uint8)meta->ctid[2];
    frame[21] = (uint8)meta->ctid[3];

    /* Payload: MsgID (4B LE) + Raw Packed Struct */
    frame[22] = (uint8)(slot->msgId & 0xFFu);
    frame[23] = (uint8)((slot->msgId >> 8u) & 0xFFu);
    frame[24] = (uint8)((slot->msgId >> 16u) & 0xFFu);
    frame[25] = (uint8)((slot->msgId >> 24u) & 0xFFu);
    if (slot->payloadLen > 0u)
    {{
        (void)memcpy(&frame[26], slot->payload, slot->payloadLen);
    }}

    DiagTrace_SendDltRaw(frame, totalLen);
}}
#endif

#if (DIAG_TRACE_SUPPORT_KV == STD_ON)
static const char *DiagTrace_StrOr(const char *const *tbl, uint8 cnt, uint8 idx)
{{
    return (idx < cnt) ? tbl[idx] : "?";
}}

static void DiagTrace_FlushKv(const DiagTrace_Slot_t *slot)
{{
{kv_body}
}}
#endif

void DiagTrace_MainFunction_10ms(void)
{{
    uint32 flushed = 0u;
    uint32 drops   = 0u;
    uint32 dropSeq = 0u;

    if (g_DiagTraceCtrl.fmt == DIAG_TRACE_FMT_OFF)
    {{
        return;
    }}

    SuspendAllInterrupts();
    if (s_RingDropCnt > 0u)
    {{
        drops = s_RingDropCnt;
        s_RingDropCnt = 0u;
        dropSeq = s_SeqCounter++;
    }}
    ResumeAllInterrupts();

    if (drops > 0u)
    {{
        static DiagTrace_Slot_t dropSlot;
        DiagTrace_SYS_DROP_t rec;
        rec.drop_cnt        = drops;
        dropSlot.seq        = dropSeq;
        dropSlot.ts_us      = DiagTrace_NowUs();
        dropSlot.msgId      = DIAG_EVT_SYS_DROP;
        dropSlot.payloadLen = (uint8)sizeof(rec);
        dropSlot.ready      = 1u;
        (void)memcpy(dropSlot.payload, &rec, sizeof(rec));
#if (DIAG_TRACE_SUPPORT_DLT == STD_ON)
        if (g_DiagTraceCtrl.fmt == DIAG_TRACE_FMT_DLT)
        {{
            DiagTrace_FlushDlt(&dropSlot);
        }}
#endif
#if (DIAG_TRACE_SUPPORT_KV == STD_ON)
        if (g_DiagTraceCtrl.fmt == DIAG_TRACE_FMT_KV)
        {{
            DiagTrace_FlushKv(&dropSlot);
        }}
#endif
    }}

    while ((s_RingRdIdx != s_RingWrIdx) && (flushed < DIAG_TRACE_MAX_FLUSH_PER_10MS))
    {{
        uint32 idx = s_RingRdIdx & DIAG_TRACE_RING_MASK;
        static DiagTrace_Slot_t localCopy;
        if (s_DiagRing[idx].ready == 0u)
        {{
            break;
        }}
        localCopy = s_DiagRing[idx];
        s_DiagRing[idx].ready = 0u;
        s_RingRdIdx++;
        flushed++;

#if (DIAG_TRACE_SUPPORT_DLT == STD_ON)
        if (g_DiagTraceCtrl.fmt == DIAG_TRACE_FMT_DLT)
        {{
            DiagTrace_FlushDlt(&localCopy);
        }}
#endif
#if (DIAG_TRACE_SUPPORT_KV == STD_ON)
        if (g_DiagTraceCtrl.fmt == DIAG_TRACE_FMT_KV)
        {{
            DiagTrace_FlushKv(&localCopy);
        }}
#endif
    }}
}}

/* ==================== Layer Instrumentation APIs ==================== */

void DiagTrace_LogCanIfRx(uint32 canId, uint16 pduId, uint8 dlc, const uint8 *data)
{{
    DiagTrace_CANIF_RX_t rec;
    uint32 stdId = canId & 0x1FFFFFFFu;
    uint8  n;

    if ({rx_cond})
    {{
        return;
    }}
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_CANIF, 2u) == FALSE)
    {{
        return;
    }}
    if ((g_DiagTraceCtrl.suppress3E80 != 0u) && (data != NULL_PTR) && (dlc >= 3u) &&
        (data[0] == 0x02u) && (data[1] == 0x3Eu) && (data[2] == 0x80u))
    {{
        return;
    }}

    (void)memset(&rec, 0, sizeof(rec));
    rec.cid = stdId;
    rec.pdu = pduId;
    rec.dlc = dlc;
    if (data != NULL_PTR)
    {{
        n = DiagTrace_MinU8((uint16)dlc, 64u);
        (void)memcpy(rec.data, data, n);
    }}
    DiagTrace_Emit(DIAG_EVT_CANIF_RX, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogCanIfTxCf(uint32 canId, uint16 pduId, uint8 res)
{{
    DiagTrace_CANIF_TXCF_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_CANIF, 2u) == FALSE)
    {{
        return;
    }}
    rec.cid = canId;
    rec.pdu = pduId;
    rec.res = res;
    DiagTrace_Emit(DIAG_EVT_CANIF_TXCF, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogCanIfBusOff(uint8 ctrlId, uint8 errCode)
{{
    DiagTrace_CANIF_BUSO_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_CANIF, 1u) == FALSE)
    {{
        return;
    }}
    rec.ctrl = ctrlId;
    rec.err  = errCode;
    DiagTrace_Emit(DIAG_EVT_CANIF_BUSO, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogCanTpRx(uint16 sduId, uint16 len, uint8 stage, uint8 res)
{{
    DiagTrace_CANTP_RX_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_CANTP, (res != 0u) ? 1u : 2u) == FALSE)
    {{
        return;
    }}
    rec.sdu   = sduId;
    rec.len   = len;
    rec.stage = stage;
    rec.res   = res;
    DiagTrace_Emit(DIAG_EVT_CANTP_RX, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogCanTpTxCf(uint16 sduId, uint8 res)
{{
    DiagTrace_CANTP_TXCF_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_CANTP, (res != 0u) ? 1u : 2u) == FALSE)
    {{
        return;
    }}
    rec.sdu = sduId;
    rec.res = res;
    DiagTrace_Emit(DIAG_EVT_CANTP_TXCF, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogCanTpErr(uint16 sduId, uint8 errCode)
{{
    DiagTrace_CANTP_ERR_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_CANTP, 1u) == FALSE)
    {{
        return;
    }}
    rec.sdu = sduId;
    rec.err = errCode;
    DiagTrace_Emit(DIAG_EVT_CANTP_ERR, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogPduRRx(uint16 srcPdu, uint16 dstPdu, uint16 len, uint8 ret)
{{
    DiagTrace_PDUR_RX_t rec;
    if (ret == 0u)
    {{
        s_DiagRxStartUs = DiagTrace_NowUs();
    }}
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_PDUR, (ret != 0u) ? 1u : 2u) == FALSE)
    {{
        return;
    }}
    rec.src = srcPdu;
    rec.dst = dstPdu;
    rec.len = len;
    rec.ret = ret;
    DiagTrace_Emit(DIAG_EVT_PDUR_RX, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_NotifyTxResponse(const uint8 *sduData, uint16 sduLen)
{{
    if ((sduData != NULL_PTR) && (sduLen >= 3u) && (sduData[0] == 0x7Fu) && (sduData[2] != 0x78u))
    {{
        s_DcmLastNrcSid  = sduData[1];
        s_DcmLastNrcCode = sduData[2];
    }}
    else if ((sduData != NULL_PTR) && (sduLen >= 1u) && (sduData[0] != 0x7Fu))
    {{
        s_DcmLastNrcSid  = 0u;
        s_DcmLastNrcCode = 0u;
    }}
}}

void DiagTrace_LogPduRTx(uint16 srcPdu, uint16 dstPdu, uint16 len, uint8 path, uint8 ret, const uint8 *data)
{{
    DiagTrace_PDUR_TX_t rec;
    uint8 n;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_PDUR, (ret != 0u) ? 1u : 2u) == FALSE)
    {{
        return;
    }}
    (void)memset(&rec, 0, sizeof(rec));
    rec.src  = srcPdu;
    rec.dst  = dstPdu;
    rec.len  = len;
    rec.path = path;
    rec.ret  = ret;
    if ((data != NULL_PTR) && (len > 0u))
    {{
        n = DiagTrace_MinU8(len, 64u);
        (void)memcpy(rec.data, data, n);
    }}
    DiagTrace_Emit(DIAG_EVT_PDUR_TX, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogDcmRx(uint16 connId, uint16 len, uint8 sid, uint8 addr,
                        uint8 ses, uint8 sec, const uint8 *data)
{{
    DiagTrace_DCM_RX_t rec;
    uint8 n;

    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DCM, 1u) == FALSE)
    {{
        return;
    }}
    if ((g_DiagTraceCtrl.suppress3E80 != 0u) && (sid == 0x3Eu) &&
        (data != NULL_PTR) && (len >= 1u) && (data[0] == 0x80u))
    {{
        return;
    }}

    s_DcmReqStartUs = DiagTrace_NowUs();
    s_DcmActiveConn = connId;
    s_DcmActiveSid  = sid;
    s_DcmPendCnt    = 0u;

    (void)memset(&rec, 0, sizeof(rec));
    rec.conn    = connId;
    rec.len     = (uint16)(len + 1u);
    rec.sid     = sid;
    rec.addr    = addr;
    rec.ses     = ses;
    rec.sec     = sec;
    rec.data[0] = sid;
    if ((data != NULL_PTR) && (len > 0u))
    {{
        n = DiagTrace_MinU8(len, 63u);
        (void)memcpy(&rec.data[1], data, n);
    }}
    DiagTrace_Emit(DIAG_EVT_DCM_RX, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogDcmTxCf(uint16 connId, uint8 sid, uint8 addr, uint8 status, uint8 nrc)
{{
    DiagTrace_DCM_TXCF_t rec;
    uint32 nowUs;
    uint32 startUs;
    uint8  realNrc = nrc;

    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DCM, 1u) == FALSE)
    {{
        return;
    }}
    if ((g_DiagTraceCtrl.suppress3E80 != 0u) && (sid == 0x3Eu) && (nrc == 0u))
    {{
        return;
    }}

    if ((realNrc == 0xFFu) && (s_DcmLastNrcCode != 0u) && (s_DcmLastNrcSid == sid))
    {{
        realNrc = s_DcmLastNrcCode;
    }}
    s_DcmLastNrcSid  = 0u;
    s_DcmLastNrcCode = 0u;

    nowUs   = DiagTrace_NowUs();
    startUs = (s_DcmReqStartUs != 0u) ? s_DcmReqStartUs : s_DiagRxStartUs;
    s_DcmReqStartUs = 0u;
    s_DiagRxStartUs = 0u;

    rec.conn    = connId;
    rec.sid     = sid;
    rec.addr    = addr;
    rec.status  = status;
    rec.nrc     = realNrc;
    rec.cost_us = (startUs != 0u) ? (nowUs - startUs) : 0u;
    DiagTrace_Emit(DIAG_EVT_DCM_TXCF, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogDcmPend(uint16 connId, uint8 sid)
{{
    DiagTrace_DCM_PEND_t rec;
    uint32 nowUs;

    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DCM, 1u) == FALSE)
    {{
        return;
    }}
    nowUs          = DiagTrace_NowUs();
    s_DcmPendCnt++;
    rec.conn       = (connId != 0xFFFFu) ? connId : s_DcmActiveConn;
    rec.sid        = (sid != 0u) ? sid : s_DcmActiveSid;
    rec.cnt        = s_DcmPendCnt;
    rec.elapsed_us = (s_DcmReqStartUs != 0u) ? (nowUs - s_DcmReqStartUs) : 0u;
    DiagTrace_Emit(DIAG_EVT_DCM_PEND, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogDcmFsm(uint8 item, uint8 fromV, uint8 toV, uint8 reason)
{{
    DiagTrace_DCM_FSM_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DCM, 1u) == FALSE)
    {{
        return;
    }}
    rec.item   = item;
    rec.from_v = fromV;
    rec.to_v   = toV;
    rec.reason = reason;
    DiagTrace_Emit(DIAG_EVT_DCM_FSM, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogIpcRx(uint8 ch, uint16 len, uint16 seq, const uint8 *data, uint8 ovw)
{{
    DiagTrace_IPCT_RX_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_IPCT, (ovw != 0u) ? 1u : 2u) == FALSE)
    {{
        return;
    }}
    if ((g_DiagTraceCtrl.suppress3E80 != 0u) && (ch == DIAG_TRACE_IPC_CH_TP) && (ovw == 0u))
    {{
        return;
    }}
    rec.ch   = ch;
    rec.len  = len;
    rec.seq  = seq;
    rec.sid  = ((data != NULL_PTR) && (len >= 1u)) ? data[0] : 0u;
    rec.sub0 = ((data != NULL_PTR) && (len >= 2u)) ? data[1] : 0u;
    rec.sub1 = ((data != NULL_PTR) && (len >= 3u)) ? data[2] : 0u;
    rec.ovw  = ovw;
    DiagTrace_Emit(DIAG_EVT_IPCT_RX, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogIpcMutx(uint8 ch, uint8 sid, uint8 sub, uint8 owner, uint8 decision)
{{
    DiagTrace_IPCT_MUTX_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_IPCT, 1u) == FALSE)
    {{
        return;
    }}
    rec.ch       = ch;
    rec.sid      = sid;
    rec.sub      = sub;
    rec.owner    = owner;
    rec.decision = decision;
    DiagTrace_Emit(DIAG_EVT_IPCT_MUTX, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogDiaSec(uint8 lvl, uint8 op, uint8 errCnt, uint8 res)
{{
    DiagTrace_DIA_SEC_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DIA, 1u) == FALSE)
    {{
        return;
    }}
    rec.lvl    = lvl;
    rec.op     = op;
    rec.errcnt = errCnt;
    rec.res    = res;
    DiagTrace_Emit(DIAG_EVT_DIA_SEC, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogDiaRid(uint16 rid, uint8 sub, uint8 stage, uint8 nrc, uint8 detail)
{{
    DiagTrace_DIA_RID_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DIA, 1u) == FALSE)
    {{
        return;
    }}
    rec.rid    = rid;
    rec.sub    = sub;
    rec.stage  = stage;
    rec.nrc    = nrc;
    rec.detail = detail;
    DiagTrace_Emit(DIAG_EVT_DIA_RID, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogDiaOta(uint8 cmd, uint8 status, uint16 detail)
{{
    DiagTrace_DIA_OTA_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DIA, 1u) == FALSE)
    {{
        return;
    }}
    rec.cmd    = cmd;
    rec.status = status;
    rec.detail = detail;
    DiagTrace_Emit(DIAG_EVT_DIA_OTA, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogDiaCal(uint8 ctype, uint8 stage, uint8 prog, uint8 cam, uint16 code)
{{
    DiagTrace_DIA_CAL_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DIA, 1u) == FALSE)
    {{
        return;
    }}
    rec.ctype = ctype;
    rec.stage = stage;
    rec.prog  = prog;
    rec.cam   = cam;
    rec.code  = code;
    DiagTrace_Emit(DIAG_EVT_DIA_CAL, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogEvmEc(uint32 prevMask, uint32 curMask)
{{
    DiagTrace_EVM_EC_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_EVM, 1u) == FALSE)
    {{
        return;
    }}
    rec.prev_m = prevMask;
    rec.cur_m  = curMask;
    DiagTrace_Emit(DIAG_EVT_EVM_EC, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogEvmDtc(uint32 dtcId, uint8 oldSt, uint8 newSt)
{{
    DiagTrace_EVM_DTC_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_EVM, 1u) == FALSE)
    {{
        return;
    }}
    rec.dtc    = dtcId;
    rec.old_st = oldSt;
    rec.new_st = newSt;
    DiagTrace_Emit(DIAG_EVT_EVM_DTC, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogIpcErr(uint8 ins, uint8 ch, uint8 errType, uint8 detail, uint16 len)
{{
    DiagTrace_IPC_ERR_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_IPC, 1u) == FALSE)
    {{
        return;
    }}
    rec.ins    = ins;
    rec.ch     = ch;
    rec.err    = errType;
    rec.detail = detail;
    rec.len    = len;
    DiagTrace_Emit(DIAG_EVT_IPC_ERR, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogIpcDataRx(uint8 ins, uint8 ch, uint16 len, const uint8 *data)
{{
    DiagTrace_IPC_RX_t rec;
    uint8 n;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_IPC, 1u) == FALSE)
    {{
        return;
    }}
    (void)memset(&rec, 0, sizeof(rec));
    rec.ins = ins;
    rec.ch  = ch;
    rec.len = len;
    if ((data != NULL_PTR) && (len > 0u))
    {{
        n = DiagTrace_MinU8(len, 64u);
        (void)memcpy(rec.data, data, n);
    }}
    DiagTrace_Emit(DIAG_EVT_IPC_RX, &rec, (uint8)sizeof(rec));
}}

void DiagTrace_LogIpcDataTx(uint8 ins, uint8 ch, uint16 len, const uint8 *data)
{{
    DiagTrace_IPC_TX_t rec;
    uint8 n;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_IPC, 1u) == FALSE)
    {{
        return;
    }}
    (void)memset(&rec, 0, sizeof(rec));
    rec.ins = ins;
    rec.ch  = ch;
    rec.len = len;
    if ((data != NULL_PTR) && (len > 0u))
    {{
        n = DiagTrace_MinU8(len, 64u);
        (void)memcpy(rec.data, data, n);
    }}
    DiagTrace_Emit(DIAG_EVT_IPC_TX, &rec, (uint8)sizeof(rec));
}}
'''


def generate_fibex_xml(schema: Dict[str, Any]) -> str:
    ns_fx = "http://www.asam.net/xml/fbx"
    ns_ho = "http://www.asam.net/xml"
    ET.register_namespace("fx", ns_fx)
    ET.register_namespace("ho", ns_ho)

    root = ET.Element(f"{{{ns_fx}}}FIBEX", {"VERSION": "3.1.0"})
    proj = ET.SubElement(root, f"{{{ns_fx}}}PROJECT", {"ID": f"PRJ_{schema['ecu_id']}"})
    ET.SubElement(proj, f"{{{ns_ho}}}SHORT-NAME").text = f"{schema['ecu_id']}_DiagTrace"

    elements = ET.SubElement(root, f"{{{ns_fx}}}ELEMENTS")
    pdus = ET.SubElement(elements, f"{{{ns_fx}}}PDUS")
    frames = ET.SubElement(elements, f"{{{ns_fx}}}FRAMES")

    for ev in schema["events"]:
        frame = ET.SubElement(frames, f"{{{ns_fx}}}FRAME", {"ID": f"ID_{int(ev['id']):08X}"})
        ET.SubElement(frame, f"{{{ns_ho}}}SHORT-NAME").text = ev["name"]
        ET.SubElement(frame, f"{{{ns_ho}}}DESC").text = ev["desc"]
        ET.SubElement(frame, f"{{{ns_fx}}}BYTE-LENGTH").text = str(compute_payload_size(ev["fields"]))
        pdu_insts = ET.SubElement(frame, f"{{{ns_fx}}}PDU-INSTANCES")

        bit_pos = 0
        for idx, f in enumerate(ev["fields"]):
            _, _, bsize, base_type = TYPE_INFO[f["type"]]
            pdu_id = f"PDU_{ev['name']}_{idx}_{f['name']}"
            pdu = ET.SubElement(pdus, f"{{{ns_fx}}}PDU", {"ID": pdu_id})
            ET.SubElement(pdu, f"{{{ns_ho}}}SHORT-NAME").text = f["name"]
            ET.SubElement(pdu, f"{{{ns_ho}}}DESC").text = f"{f['name']} ({f['type']}, {base_type})"
            ET.SubElement(pdu, f"{{{ns_fx}}}BYTE-LENGTH").text = str(bsize)

            pi = ET.SubElement(pdu_insts, f"{{{ns_fx}}}PDU-INSTANCE", {"ID": f"PI_{ev['name']}_{idx}"})
            ET.SubElement(pi, f"{{{ns_fx}}}PDU-REF", {"ID-REF": pdu_id})
            ET.SubElement(pi, f"{{{ns_fx}}}BIT-POSITION").text = str(bit_pos)
            bit_pos += bsize * 8

    if hasattr(ET, "indent"):
        ET.indent(root, space="  ")
    else:
        def _indent(elem: ET.Element, level: int = 0) -> None:
            pad = "\n" + "  " * level
            if len(elem):
                if not elem.text or not elem.text.strip():
                    elem.text = pad + "  "
                for child in elem:
                    _indent(child, level + 1)
                if not child.tail or not child.tail.strip():
                    child.tail = pad
            if level and (not elem.tail or not elem.tail.strip()):
                elem.tail = pad
        _indent(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def generate_json_schema(schema: Dict[str, Any]) -> str:
    out: Dict[str, Any] = {
        "version": schema["version"],
        "ecu_id": schema["ecu_id"],
        "enums": {k: {str(ek): ev for ek, ev in v.items()} for k, v in schema.get("enums", {}).items()},
        "events_by_id": {},
        "events_by_mod_evt": {},
    }
    for ev in schema["events"]:
        fmt = "<" + "".join(TYPE_INFO[f["type"]][1] for f in ev["fields"])
        entry = {
            "id": int(ev["id"]),
            "name": ev["name"],
            "apid": ev["apid"].strip(),
            "ctid": ev["ctid"].strip(),
            "mod": ev["mod"],
            "evt": ev["evt"],
            "level": ev["level"],
            "dlt_level": ev["dlt_level"],
            "context": ev["context"],
            "desc": ev["desc"],
            "struct_fmt": fmt,
            "payload_size": compute_payload_size(ev["fields"]),
            "fields": ev["fields"],
        }
        out["events_by_id"][str(int(ev["id"]))] = entry
        out["events_by_mod_evt"][f"{ev['mod']}:{ev['evt']}"] = entry
    return json.dumps(out, indent=2, ensure_ascii=False) + "\n"


def check_or_wire_os(os_cfg_path: Path, runnable_name: str, wire: bool) -> None:
    if not os_cfg_path.exists():
        print(f"[WARN] OS config file not found: {os_cfg_path}")
        return
    txt = os_cfg_path.read_text(encoding="utf-8", errors="surrogateescape")
    if "DiagTrace_MainFunction_10ms()" in txt:
        print(f"[OK]   OS 10ms hook already present in {os_cfg_path.name}")
        return
    if not wire:
        print(f"[WARN] {os_cfg_path.name} does NOT call DiagTrace_MainFunction_10ms() yet.")
        print(f"       Run with --sync --wire-os to insert it into {runnable_name}(), or add manually.")
        return

    # 1. Insert #include "DiagTrace.h" after the last #include
    inc_matches = list(re.finditer(r'^#include\s+["<][^">]+[">].*$', txt, re.M))
    if not inc_matches:
        raise RuntimeError(f"Cannot locate #include block in {os_cfg_path}")
    last_inc = inc_matches[-1]
    if '#include "DiagTrace.h"' not in txt:
        txt = txt[:last_inc.end()] + '\n#include "DiagTrace.h"' + txt[last_inc.end():]

    # 2. Insert DiagTrace_MainFunction_10ms(); inside runnable_name
    m_fn = re.search(rf"\b{re.escape(runnable_name)}\s*\([^)]*\)\s*\{{", txt)
    if not m_fn:
        raise RuntimeError(f"Cannot locate runnable '{runnable_name}' in {os_cfg_path}")
    insert_pos = m_fn.end()
    txt = txt[:insert_pos] + "\n    DiagTrace_MainFunction_10ms();" + txt[insert_pos:]
    os_cfg_path.write_text(txt, encoding="utf-8", errors="surrogateescape")
    print(f"[OK]   Wired DiagTrace_MainFunction_10ms() into {os_cfg_path.name} ({runnable_name})")


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate DiagTrace C sources, Fibex XML, and JSON schema.")
    ap.add_argument("--sync", action="store_true", help="Copy generated DiagTrace*.{h,c} to target MCU directory")
    ap.add_argument("--wire-os", action="store_true", help="With --sync, insert DiagTrace_MainFunction_10ms() into os_cfg_core0.c if missing")
    ap.add_argument("--inc-dir", type=str, default="", help="Override target inc dir for --sync")
    ap.add_argument("--src-dir", type=str, default="", help="Override target src dir for --sync")
    ap.add_argument("--os-cfg", type=str, default="", help="Override os_cfg_core0.c path for --sync/--wire-os")
    args = ap.parse_args()

    base_dir = Path(__file__).resolve().parent
    schema_path = base_dir / "schema" / "diag_trace_schema.yaml"
    gen_dir = base_dir / "generated"
    gen_dir.mkdir(parents=True, exist_ok=True)

    def _write_lf(path: Path, text: str) -> None:
        with path.open("w", encoding="utf-8", newline="\n") as fp:
            fp.write(text)

    schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
    _write_lf(gen_dir / "DiagTrace_Events.h", generate_events_h(schema))
    _write_lf(gen_dir / "DiagTrace.h", generate_diag_trace_h(schema))
    _write_lf(gen_dir / "DiagTrace.c", generate_diag_trace_c(schema))
    _write_lf(gen_dir / "j02_diag_trace.xml", generate_fibex_xml(schema))
    _write_lf(gen_dir / "diag_trace_schema.json", generate_json_schema(schema))
    print(f"[OK]   Generated 5 artifacts in {gen_dir} ({len(schema['events'])} events)")

    if args.sync:
        tgt = schema.get("default_target", {})
        inc_dir = Path(args.inc_dir) if args.inc_dir else (base_dir / tgt.get("inc_dir", "")).resolve()
        src_dir = Path(args.src_dir) if args.src_dir else (base_dir / tgt.get("src_dir", "")).resolve()
        os_cfg = Path(args.os_cfg) if args.os_cfg else (base_dir / tgt.get("os_cfg_c", "")).resolve()
        runnable = tgt.get("os_runnable", "RE_HRTgt_10ms")

        inc_dir.mkdir(parents=True, exist_ok=True)
        src_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(gen_dir / "DiagTrace_Events.h", inc_dir / "DiagTrace_Events.h")
        shutil.copy2(gen_dir / "DiagTrace.h", inc_dir / "DiagTrace.h")
        shutil.copy2(gen_dir / "DiagTrace.c", src_dir / "DiagTrace.c")
        print(f"[OK]   Synced DiagTrace_Events.h & DiagTrace.h -> {inc_dir}")
        print(f"[OK]   Synced DiagTrace.c -> {src_dir}")
        check_or_wire_os(os_cfg, runnable, wire=args.wire_os)


if __name__ == "__main__":
    main()
