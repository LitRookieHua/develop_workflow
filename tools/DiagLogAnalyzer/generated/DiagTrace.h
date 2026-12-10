/* ==========================================================================
 * AUTO-GENERATED FILE — DO NOT EDIT MANUALLY
 * Source: tools/trace/schema/diag_trace_schema.yaml (via gen_schema.py)
 * Full-Chain Diagnostic Trace Logging Module (DiagTrace)
 * Supports dual format:
 *   1. Normalized KV Text      -> LogSyncAcoreOnly (/log/mcu/message)
 *   2. AUTOSAR DLT Non-Verbose -> Plan-A [DLT] <HEX> via LogSyncAcoreOnly
 *                                 (with weak DiagTrace_SendDltRaw hook)
 * ========================================================================== */
#ifndef DIAG_TRACE_H_
#define DIAG_TRACE_H_

#include "Std_Types.h"
#include "DiagTrace_Events.h"

#ifdef __cplusplus
extern "C" {
#endif

/* ---------------- Format & Compile-Time Switches ---------------- */
typedef enum {
    DIAG_TRACE_FMT_OFF = 0u,
    DIAG_TRACE_FMT_KV  = 1u,
    DIAG_TRACE_FMT_DLT = 2u
} DiagTrace_Format_t;

#ifndef DIAG_TRACE_SUPPORT_KV
#define DIAG_TRACE_SUPPORT_KV       STD_ON
#endif

#ifndef DIAG_TRACE_SUPPORT_DLT
#define DIAG_TRACE_SUPPORT_DLT      STD_ON
#endif

#ifndef DIAG_TRACE_DEFAULT_FMT
#define DIAG_TRACE_DEFAULT_FMT      DIAG_TRACE_FMT_KV
#endif

/* Module enable bitmask (auto-generated from schema) */
#define DIAG_TRACE_MOD_CANIF        (1u << 0)
#define DIAG_TRACE_MOD_CANTP        (1u << 1)
#define DIAG_TRACE_MOD_PDUR         (1u << 2)
#define DIAG_TRACE_MOD_DCM          (1u << 3)
#define DIAG_TRACE_MOD_IPCT         (1u << 4)
#define DIAG_TRACE_MOD_DIA          (1u << 5)
#define DIAG_TRACE_MOD_EVM          (1u << 6)
#define DIAG_TRACE_MOD_IPC          (1u << 7)
#define DIAG_TRACE_MOD_ALL          (0xFFu)

/* Diagnostic CAN ID whitelist (auto-generated from schema) */
#define DIAG_TRACE_CANID_RX_0       (0x754u)
#define DIAG_TRACE_CANID_RX_1       (0x7DFu)
#define DIAG_TRACE_CANID_RX_2       (0x700u)
#define DIAG_TRACE_CANID_TX_0       (0x75Cu)
#define DIAG_TRACE_J02_CANID_PHYS_TX DIAG_TRACE_CANID_TX_0

typedef struct {
    DiagTrace_Format_t fmt;          /* KV / DLT / OFF */
    uint8              level;        /* 1=L1 summary, 2=L2 full-chain */
    uint16             modMask;      /* DIAG_TRACE_MOD_* */
    uint8              suppress3E80; /* 1=suppress normal 3E 80 keepalive */
} DiagTrace_Ctrl_t;

extern volatile DiagTrace_Ctrl_t g_DiagTraceCtrl;

/* ---------------- Core Emit & 10ms Consumer ---------------- */
void DiagTrace_MainFunction_10ms(void);
void DiagTrace_SendDltRaw(const uint8 *frame, uint16 len);

/* ---------------- Layer-Specific Instrumentation APIs ---------------- */
/* CanIf (Cat2 ISR) */
void DiagTrace_LogCanIfRx(uint32 canId, uint16 pduId, uint8 dlc, const uint8 *data);
void DiagTrace_LogCanIfTxCf(uint32 canId, uint16 pduId, uint8 res);
void DiagTrace_LogCanIfBusOff(uint8 ctrlId, uint8 errCode);

/* CanTp (Cat2 ISR / Task) */
void DiagTrace_LogCanTpRx(uint16 sduId, uint16 len, uint8 stage, uint8 res);
void DiagTrace_LogCanTpTxCf(uint16 sduId, uint8 res);
void DiagTrace_LogCanTpErr(uint16 sduId, uint8 errCode);

/* PduR (Cat2 ISR / Task) */
void DiagTrace_LogPduRRx(uint16 srcPdu, uint16 dstPdu, uint16 len, uint8 ret);
void DiagTrace_LogPduRTx(uint16 srcPdu, uint16 dstPdu, uint16 len, uint8 path, uint8 ret, const uint8 *data);
void DiagTrace_NotifyTxResponse(const uint8 *sduData, uint16 sduLen);

/* DCM (Task) */
void DiagTrace_LogDcmRx(uint16 connId, uint16 len, uint8 sid, uint8 addr,
                        uint8 ses, uint8 sec, const uint8 *data);
void DiagTrace_LogDcmTxCf(uint16 connId, uint8 sid, uint8 addr, uint8 status, uint8 nrc);
void DiagTrace_LogDcmPend(uint16 connId, uint8 sid);
void DiagTrace_LogDcmFsm(uint8 item, uint8 fromV, uint8 toV, uint8 reason);

/* DoIP / IPC (Cat1 ISR + Task) */
void DiagTrace_LogIpcRx(uint8 ch, uint16 len, uint16 seq, const uint8 *data, uint8 ovw);
void DiagTrace_LogIpcMutx(uint8 ch, uint8 sid, uint8 sub, uint8 owner, uint8 decision);

/* DIA / EVM / IPC Business Modules (Task) */
void DiagTrace_LogDiaSec(uint8 lvl, uint8 op, uint8 errCnt, uint8 res);
void DiagTrace_LogDiaRid(uint16 rid, uint8 sub, uint8 stage, uint8 nrc, uint8 detail);
void DiagTrace_LogDiaOta(uint8 cmd, uint8 status, uint16 detail);
void DiagTrace_LogDiaCal(uint8 ctype, uint8 stage, uint8 prog, uint8 cam, uint16 code);
void DiagTrace_LogEvmEc(uint32 prevMask, uint32 curMask);
void DiagTrace_LogEvmDtc(uint32 dtcId, uint8 oldSt, uint8 newSt);
void DiagTrace_LogIpcErr(uint8 ins, uint8 ch, uint8 errType, uint8 detail, uint16 len);
void DiagTrace_LogIpcDataRx(uint8 ins, uint8 ch, uint16 len, const uint8 *data);
void DiagTrace_LogIpcDataTx(uint8 ins, uint8 ch, uint16 len, const uint8 *data);

#ifdef __cplusplus
}
#endif

#endif /* DIAG_TRACE_H_ */
