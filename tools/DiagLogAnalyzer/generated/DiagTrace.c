/* ==========================================================================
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
/* Single-line Plan-A DLT hex chunk: "[DLT:1/2] "(10B) + 96*2(192B) + "\r\n"(2B) = 204B <= 210B */
#define DIAG_TRACE_DLT_CHUNK_BYTES    (96u)

typedef struct {
    uint32 seq;
    uint32 ts_us;
    uint32 msgId;
    uint8  payloadLen;
    uint8  ready;
    uint8  payload[DIAG_TRACE_MAX_PAYLOAD_LEN];
} DiagTrace_Slot_t;

/* Runtime control: default KV + L2 full-chain */
volatile DiagTrace_Ctrl_t g_DiagTraceCtrl = {
    DIAG_TRACE_DEFAULT_FMT,
    2u,
    DIAG_TRACE_MOD_ALL,
    1u
};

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

static const char s_HexTbl[16] = {
    '0','1','2','3','4','5','6','7','8','9','A','B','C','D','E','F'
};

static uint32 DiagTrace_NowUs(void)
{
    return (uint32)(Log_GetTimeUs() & 0xFFFFFFFFu);
}

static uint8 DiagTrace_MinU8(uint16 len, uint8 maxLen)
{
    return (len > (uint16)maxLen) ? maxLen : (uint8)len;
}

static void DiagTrace_BytesToHex(const uint8 *src, uint8 len, char *dst)
{
    uint8 i;
    for (i = 0u; i < len; i++)
    {
        dst[2u * i]        = s_HexTbl[(src[i] >> 4u) & 0x0Fu];
        dst[(2u * i) + 1u] = s_HexTbl[src[i] & 0x0Fu];
    }
    dst[2u * len] = '\0';
}

static boolean DiagTrace_IsEnabled(uint16 modBit, uint8 reqLevel)
{
    if (g_DiagTraceCtrl.fmt == DIAG_TRACE_FMT_OFF)
    {
        return FALSE;
    }
    if ((g_DiagTraceCtrl.modMask & modBit) == 0u)
    {
        return FALSE;
    }
    if (g_DiagTraceCtrl.level < reqLevel)
    {
        return FALSE;
    }
    return TRUE;
}

/* Cat1 / Cat2 / Task safe enqueue (< 2us, zero snprintf, zero OS lock) */
static void DiagTrace_Emit(uint32 msgId, const void *payload, uint8 payloadLen)
{
    uint32 slotIdx;
    uint32 seq;
    uint8  copyLen = (payloadLen > DIAG_TRACE_MAX_PAYLOAD_LEN) ? DIAG_TRACE_MAX_PAYLOAD_LEN : payloadLen;
    uint32 nowUs   = DiagTrace_NowUs();

    SuspendAllInterrupts();
    seq = s_SeqCounter++;
    if ((s_RingWrIdx - s_RingRdIdx) >= DIAG_TRACE_RING_DEPTH)
    {
        s_RingDropCnt++;
        ResumeAllInterrupts();
        return;
    }
    slotIdx = s_RingWrIdx & DIAG_TRACE_RING_MASK;
    s_RingWrIdx++;
    s_DiagRing[slotIdx].ready      = 0u;
    s_DiagRing[slotIdx].seq        = seq;
    s_DiagRing[slotIdx].ts_us      = nowUs;
    s_DiagRing[slotIdx].msgId      = msgId;
    s_DiagRing[slotIdx].payloadLen = copyLen;
    if ((payload != NULL_PTR) && (copyLen > 0u))
    {
        (void)memcpy(s_DiagRing[slotIdx].payload, payload, copyLen);
    }
    s_DiagRing[slotIdx].ready = 1u;
    ResumeAllInterrupts();
}

/* ---------------- Weak Hook for DLT Output (Plan A Default, <=256B Chunked) ---------------- */
#if defined(__GNUC__)
__attribute__((weak))
#endif
void DiagTrace_SendDltRaw(const uint8 *frame, uint16 len)
{
#if (DIAG_TRACE_SUPPORT_DLT == STD_ON)
    static char s_DltHexBuf[(DIAG_TRACE_DLT_CHUNK_BYTES * 2u) + 1u];
    uint16 totalChunks;
    uint16 chunkIdx;
    uint16 offset;

    if ((frame == NULL_PTR) || (len == 0u))
    {
        return;
    }

    if (len <= DIAG_TRACE_DLT_CHUNK_BYTES)
    {
        DiagTrace_BytesToHex(frame, (uint8)len, s_DltHexBuf);
        LogSyncAcoreOnly("[DLT] %s\r\n", s_DltHexBuf);
        return;
    }

    totalChunks = (uint16)((len + DIAG_TRACE_DLT_CHUNK_BYTES - 1u) / DIAG_TRACE_DLT_CHUNK_BYTES);
    offset = 0u;
    for (chunkIdx = 1u; chunkIdx <= totalChunks; chunkIdx++)
    {
        uint16 remain = (uint16)(len - offset);
        uint8  n      = (remain > DIAG_TRACE_DLT_CHUNK_BYTES) ? (uint8)DIAG_TRACE_DLT_CHUNK_BYTES : (uint8)remain;
        DiagTrace_BytesToHex(&frame[offset], n, s_DltHexBuf);
        LogSyncAcoreOnly("[DLT:%u/%u] %s\r\n", (uint32)chunkIdx, (uint32)totalChunks, s_DltHexBuf);
        offset = (uint16)(offset + n);
    }
#else
    (void)frame;
    (void)len;
#endif
}

static const DiagTrace_EvtMeta_t *DiagTrace_FindMeta(uint32 msgId)
{
    uint32 i;
    for (i = 0u; i < DIAG_TRACE_EVENT_COUNT; i++)
    {
        if (g_DiagTraceEvtMeta[i].msgId == msgId)
        {
            return &g_DiagTraceEvtMeta[i];
        }
    }
    return NULL_PTR;
}

#if (DIAG_TRACE_SUPPORT_DLT == STD_ON)
static void DiagTrace_FlushDlt(const DiagTrace_Slot_t *slot)
{
    const DiagTrace_EvtMeta_t *meta = DiagTrace_FindMeta(slot->msgId);
    static uint8 frame[DIAG_TRACE_MAX_PAYLOAD_LEN + 32u];
    uint16 totalLen;
    uint32 tmsp01ms;

    if (meta == NULL_PTR)
    {
        return;
    }
    totalLen = (uint16)(12u + 10u + 4u + slot->payloadLen);
    if (totalLen > sizeof(frame))
    {
        return;
    }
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
    {
        (void)memcpy(&frame[26], slot->payload, slot->payloadLen);
    }

    DiagTrace_SendDltRaw(frame, totalLen);
}
#endif

#if (DIAG_TRACE_SUPPORT_KV == STD_ON)
static const char *DiagTrace_StrOr(const char *const *tbl, uint8 cnt, uint8 idx)
{
    return (idx < cnt) ? tbl[idx] : "?";
}

static void DiagTrace_FlushKv(const DiagTrace_Slot_t *slot)
{
    static const char *const s_Enum_cantp_stage[] = { "SF", "FF", "RX_END", "FC" };
    static const char *const s_Enum_cantp_err[] = { "OK", "N_AS", "N_BS", "N_CR", "OVFLW", "WAIT_MAX", "UNEXP" };
    static const char *const s_Enum_pdur_path[] = { "CAN", "IPC" };
    static const char *const s_Enum_addr_mode[] = { "PHYS", "FUNC" };
    static const char *const s_Enum_dcm_status[] = { "POS_OK", "POS_NOT_OK", "NEG_OK", "NEG_NOT_OK" };
    static const char *const s_Enum_fsm_item[] = { "SES", "SEC" };
    static const char *const s_Enum_fsm_reason[] = { "REQ", "S3_TOUT", "RESET", "ERR" };
    static const char *const s_Enum_ipc_ch[] = { "UDS", "TP" };
    static const char *const s_Enum_mutex_decision[] = { "OK", "NRC21", "NRC78_FIFO", "DROP" };
    static const char *const s_Enum_dia_sec_op[] = { "SEED", "KEY_OK", "KEY_FAIL", "LOCKED" };
    static const char *const s_Enum_dia_rid_stage[] = { "START", "STOP", "RESULT", "REJECT" };
    static const char *const s_Enum_dia_cal_stage[] = { "START", "PROG", "OK", "FAIL", "TOUT", "CAM_ERR" };
    static const char *const s_Enum_dia_ota_cmd[] = { "PRECOND", "STOP_DTC", "START_DTC", "STOP_COM", "START_COM", "RESET", "CHKSUM_ERR" };
    static const char *const s_Enum_ipc_err_type[] = { "OPEN_FAIL", "SEND_FAIL", "SIZE_ERR", "FIFO_FULL", "WDG_RST", "UNSOL_RX", "PARSE_ERR" };
    static char hexBuf[129];

    switch (slot->msgId)
    {
        case DIAG_EVT_SYS_DROP:
        {
            const DiagTrace_SYS_DROP_t *p = (const DiagTrace_SYS_DROP_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][SYS][DROP] drop_cnt=%u\r\n",
                             slot->seq, slot->ts_us, p->drop_cnt);
            break;
        }
        case DIAG_EVT_CANIF_RX:
        {
            const DiagTrace_CANIF_RX_t *p = (const DiagTrace_CANIF_RX_t *)slot->payload;
            DiagTrace_BytesToHex(p->data, DiagTrace_MinU8((uint16)p->dlc, 64u), hexBuf);
            LogSyncAcoreOnly("[#%u][%u][CANIF][RX] cid=0x%X pdu=%u dlc=%u data=%s\r\n",
                             slot->seq, slot->ts_us, p->cid, (uint32)p->pdu, (uint32)p->dlc, hexBuf);
            break;
        }
        case DIAG_EVT_CANIF_TXCF:
        {
            const DiagTrace_CANIF_TXCF_t *p = (const DiagTrace_CANIF_TXCF_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][CANIF][TXCF] cid=0x%X pdu=%u res=%u\r\n",
                             slot->seq, slot->ts_us, p->cid, (uint32)p->pdu, (uint32)p->res);
            break;
        }
        case DIAG_EVT_CANIF_BUSO:
        {
            const DiagTrace_CANIF_BUSO_t *p = (const DiagTrace_CANIF_BUSO_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][CANIF][BUSO] ctrl=%u err=%u\r\n",
                             slot->seq, slot->ts_us, (uint32)p->ctrl, (uint32)p->err);
            break;
        }
        case DIAG_EVT_CANTP_RX:
        {
            const DiagTrace_CANTP_RX_t *p = (const DiagTrace_CANTP_RX_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][CANTP][RX] sdu=%u len=%u stage=%s res=%u\r\n",
                             slot->seq, slot->ts_us, (uint32)p->sdu, (uint32)p->len, DiagTrace_StrOr(s_Enum_cantp_stage, 4u, p->stage), (uint32)p->res);
            break;
        }
        case DIAG_EVT_CANTP_TXCF:
        {
            const DiagTrace_CANTP_TXCF_t *p = (const DiagTrace_CANTP_TXCF_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][CANTP][TXCF] sdu=%u res=%u\r\n",
                             slot->seq, slot->ts_us, (uint32)p->sdu, (uint32)p->res);
            break;
        }
        case DIAG_EVT_CANTP_ERR:
        {
            const DiagTrace_CANTP_ERR_t *p = (const DiagTrace_CANTP_ERR_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][CANTP][ERR] sdu=%u err=%s\r\n",
                             slot->seq, slot->ts_us, (uint32)p->sdu, DiagTrace_StrOr(s_Enum_cantp_err, 7u, p->err));
            break;
        }
        case DIAG_EVT_PDUR_RX:
        {
            const DiagTrace_PDUR_RX_t *p = (const DiagTrace_PDUR_RX_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][PDUR][RX] src=%u dst=%u len=%u ret=%u\r\n",
                             slot->seq, slot->ts_us, (uint32)p->src, (uint32)p->dst, (uint32)p->len, (uint32)p->ret);
            break;
        }
        case DIAG_EVT_PDUR_TX:
        {
            const DiagTrace_PDUR_TX_t *p = (const DiagTrace_PDUR_TX_t *)slot->payload;
            DiagTrace_BytesToHex(p->data, DiagTrace_MinU8(p->len, 64u), hexBuf);
            LogSyncAcoreOnly("[#%u][%u][PDUR][TX] src=%u dst=%u len=%u path=%s ret=%u data=%s\r\n",
                             slot->seq, slot->ts_us, (uint32)p->src, (uint32)p->dst, (uint32)p->len, DiagTrace_StrOr(s_Enum_pdur_path, 2u, p->path), (uint32)p->ret, hexBuf);
            break;
        }
        case DIAG_EVT_DCM_RX:
        {
            const DiagTrace_DCM_RX_t *p = (const DiagTrace_DCM_RX_t *)slot->payload;
            DiagTrace_BytesToHex(p->data, DiagTrace_MinU8(p->len, 64u), hexBuf);
            LogSyncAcoreOnly("[#%u][%u][DCM][RX] conn=%u len=%u sid=%02X addr=%s ses=%02X sec=%02X data=%s\r\n",
                             slot->seq, slot->ts_us, (uint32)p->conn, (uint32)p->len, (uint32)p->sid, DiagTrace_StrOr(s_Enum_addr_mode, 2u, p->addr), (uint32)p->ses, (uint32)p->sec, hexBuf);
            break;
        }
        case DIAG_EVT_DCM_TXCF:
        {
            const DiagTrace_DCM_TXCF_t *p = (const DiagTrace_DCM_TXCF_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][DCM][TXCF] conn=%u sid=%02X addr=%s status=%s nrc=%02X cost_us=%u\r\n",
                             slot->seq, slot->ts_us, (uint32)p->conn, (uint32)p->sid, DiagTrace_StrOr(s_Enum_addr_mode, 2u, p->addr), DiagTrace_StrOr(s_Enum_dcm_status, 4u, p->status), (uint32)p->nrc, p->cost_us);
            break;
        }
        case DIAG_EVT_DCM_PEND:
        {
            const DiagTrace_DCM_PEND_t *p = (const DiagTrace_DCM_PEND_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][DCM][PEND] conn=%u sid=%02X cnt=%u elapsed_us=%u\r\n",
                             slot->seq, slot->ts_us, (uint32)p->conn, (uint32)p->sid, (uint32)p->cnt, p->elapsed_us);
            break;
        }
        case DIAG_EVT_DCM_FSM:
        {
            const DiagTrace_DCM_FSM_t *p = (const DiagTrace_DCM_FSM_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][DCM][FSM] item=%s from_v=%02X to_v=%02X reason=%s\r\n",
                             slot->seq, slot->ts_us, DiagTrace_StrOr(s_Enum_fsm_item, 2u, p->item), (uint32)p->from_v, (uint32)p->to_v, DiagTrace_StrOr(s_Enum_fsm_reason, 4u, p->reason));
            break;
        }
        case DIAG_EVT_IPCT_RX:
        {
            const DiagTrace_IPCT_RX_t *p = (const DiagTrace_IPCT_RX_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][IPCT][RX] ch=%s len=%u seq=%u sid=%02X sub0=%02X sub1=%02X ovw=%u\r\n",
                             slot->seq, slot->ts_us, DiagTrace_StrOr(s_Enum_ipc_ch, 2u, p->ch), (uint32)p->len, (uint32)p->seq, (uint32)p->sid, (uint32)p->sub0, (uint32)p->sub1, (uint32)p->ovw);
            break;
        }
        case DIAG_EVT_IPCT_MUTX:
        {
            const DiagTrace_IPCT_MUTX_t *p = (const DiagTrace_IPCT_MUTX_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][IPCT][MUTX] ch=%s sid=%02X sub=%02X owner=%s decision=%s\r\n",
                             slot->seq, slot->ts_us, DiagTrace_StrOr(s_Enum_pdur_path, 2u, p->ch), (uint32)p->sid, (uint32)p->sub, DiagTrace_StrOr(s_Enum_pdur_path, 2u, p->owner), DiagTrace_StrOr(s_Enum_mutex_decision, 4u, p->decision));
            break;
        }
        case DIAG_EVT_DIA_SEC:
        {
            const DiagTrace_DIA_SEC_t *p = (const DiagTrace_DIA_SEC_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][DIA][SEC] lvl=%02X op=%s errcnt=%u res=%u\r\n",
                             slot->seq, slot->ts_us, (uint32)p->lvl, DiagTrace_StrOr(s_Enum_dia_sec_op, 4u, p->op), (uint32)p->errcnt, (uint32)p->res);
            break;
        }
        case DIAG_EVT_DIA_RID:
        {
            const DiagTrace_DIA_RID_t *p = (const DiagTrace_DIA_RID_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][DIA][RID] rid=0x%X sub=%02X stage=%s nrc=%02X detail=%u\r\n",
                             slot->seq, slot->ts_us, (uint32)p->rid, (uint32)p->sub, DiagTrace_StrOr(s_Enum_dia_rid_stage, 4u, p->stage), (uint32)p->nrc, (uint32)p->detail);
            break;
        }
        case DIAG_EVT_DIA_OTA:
        {
            const DiagTrace_DIA_OTA_t *p = (const DiagTrace_DIA_OTA_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][DIA][OTA] cmd=%s status=%u detail=%u\r\n",
                             slot->seq, slot->ts_us, DiagTrace_StrOr(s_Enum_dia_ota_cmd, 7u, p->cmd), (uint32)p->status, (uint32)p->detail);
            break;
        }
        case DIAG_EVT_DIA_CAL:
        {
            const DiagTrace_DIA_CAL_t *p = (const DiagTrace_DIA_CAL_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][DIA][CAL] ctype=%u stage=%s prog=%u cam=%u code=%u\r\n",
                             slot->seq, slot->ts_us, (uint32)p->ctype, DiagTrace_StrOr(s_Enum_dia_cal_stage, 6u, p->stage), (uint32)p->prog, (uint32)p->cam, (uint32)p->code);
            break;
        }
        case DIAG_EVT_EVM_EC:
        {
            const DiagTrace_EVM_EC_t *p = (const DiagTrace_EVM_EC_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][EVM][EC] prev_m=0x%X cur_m=0x%X\r\n",
                             slot->seq, slot->ts_us, p->prev_m, p->cur_m);
            break;
        }
        case DIAG_EVT_EVM_DTC:
        {
            const DiagTrace_EVM_DTC_t *p = (const DiagTrace_EVM_DTC_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][EVM][DTC] dtc=0x%X old_st=%02X new_st=%02X\r\n",
                             slot->seq, slot->ts_us, p->dtc, (uint32)p->old_st, (uint32)p->new_st);
            break;
        }
        case DIAG_EVT_IPC_ERR:
        {
            const DiagTrace_IPC_ERR_t *p = (const DiagTrace_IPC_ERR_t *)slot->payload;
            LogSyncAcoreOnly("[#%u][%u][IPC][ERR] ins=%u ch=%u err=%s detail=%u len=%u\r\n",
                             slot->seq, slot->ts_us, (uint32)p->ins, (uint32)p->ch, DiagTrace_StrOr(s_Enum_ipc_err_type, 7u, p->err), (uint32)p->detail, (uint32)p->len);
            break;
        }
        case DIAG_EVT_IPC_RX:
        {
            const DiagTrace_IPC_RX_t *p = (const DiagTrace_IPC_RX_t *)slot->payload;
            DiagTrace_BytesToHex(p->data, DiagTrace_MinU8(p->len, 64u), hexBuf);
            LogSyncAcoreOnly("[#%u][%u][IPC][RX] ins=%u ch=%u len=%u data=%s\r\n",
                             slot->seq, slot->ts_us, (uint32)p->ins, (uint32)p->ch, (uint32)p->len, hexBuf);
            break;
        }
        case DIAG_EVT_IPC_TX:
        {
            const DiagTrace_IPC_TX_t *p = (const DiagTrace_IPC_TX_t *)slot->payload;
            DiagTrace_BytesToHex(p->data, DiagTrace_MinU8(p->len, 64u), hexBuf);
            LogSyncAcoreOnly("[#%u][%u][IPC][TX] ins=%u ch=%u len=%u data=%s\r\n",
                             slot->seq, slot->ts_us, (uint32)p->ins, (uint32)p->ch, (uint32)p->len, hexBuf);
            break;
        }
        default:
            break;
    }
}
#endif

void DiagTrace_MainFunction_10ms(void)
{
    uint32 flushed = 0u;
    uint32 drops   = 0u;
    uint32 dropSeq = 0u;

    if (g_DiagTraceCtrl.fmt == DIAG_TRACE_FMT_OFF)
    {
        return;
    }

    SuspendAllInterrupts();
    if (s_RingDropCnt > 0u)
    {
        drops = s_RingDropCnt;
        s_RingDropCnt = 0u;
        dropSeq = s_SeqCounter++;
    }
    ResumeAllInterrupts();

    if (drops > 0u)
    {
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
        {
            DiagTrace_FlushDlt(&dropSlot);
        }
#endif
#if (DIAG_TRACE_SUPPORT_KV == STD_ON)
        if (g_DiagTraceCtrl.fmt == DIAG_TRACE_FMT_KV)
        {
            DiagTrace_FlushKv(&dropSlot);
        }
#endif
    }

    while ((s_RingRdIdx != s_RingWrIdx) && (flushed < DIAG_TRACE_MAX_FLUSH_PER_10MS))
    {
        uint32 idx = s_RingRdIdx & DIAG_TRACE_RING_MASK;
        static DiagTrace_Slot_t localCopy;
        if (s_DiagRing[idx].ready == 0u)
        {
            break;
        }
        localCopy = s_DiagRing[idx];
        s_DiagRing[idx].ready = 0u;
        s_RingRdIdx++;
        flushed++;

#if (DIAG_TRACE_SUPPORT_DLT == STD_ON)
        if (g_DiagTraceCtrl.fmt == DIAG_TRACE_FMT_DLT)
        {
            DiagTrace_FlushDlt(&localCopy);
        }
#endif
#if (DIAG_TRACE_SUPPORT_KV == STD_ON)
        if (g_DiagTraceCtrl.fmt == DIAG_TRACE_FMT_KV)
        {
            DiagTrace_FlushKv(&localCopy);
        }
#endif
    }
}

/* ==================== Layer Instrumentation APIs ==================== */

void DiagTrace_LogCanIfRx(uint32 canId, uint16 pduId, uint8 dlc, const uint8 *data)
{
    DiagTrace_CANIF_RX_t rec;
    uint32 stdId = canId & 0x1FFFFFFFu;
    uint8  n;

    if ((stdId != DIAG_TRACE_CANID_RX_0) &&
        (stdId != DIAG_TRACE_CANID_RX_1) &&
        (stdId != DIAG_TRACE_CANID_RX_2))
    {
        return;
    }
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_CANIF, 2u) == FALSE)
    {
        return;
    }
    if ((g_DiagTraceCtrl.suppress3E80 != 0u) && (data != NULL_PTR) && (dlc >= 3u) &&
        (data[0] == 0x02u) && (data[1] == 0x3Eu) && (data[2] == 0x80u))
    {
        return;
    }

    (void)memset(&rec, 0, sizeof(rec));
    rec.cid = stdId;
    rec.pdu = pduId;
    rec.dlc = dlc;
    if (data != NULL_PTR)
    {
        n = DiagTrace_MinU8((uint16)dlc, 64u);
        (void)memcpy(rec.data, data, n);
    }
    DiagTrace_Emit(DIAG_EVT_CANIF_RX, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogCanIfTxCf(uint32 canId, uint16 pduId, uint8 res)
{
    DiagTrace_CANIF_TXCF_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_CANIF, 2u) == FALSE)
    {
        return;
    }
    rec.cid = canId;
    rec.pdu = pduId;
    rec.res = res;
    DiagTrace_Emit(DIAG_EVT_CANIF_TXCF, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogCanIfBusOff(uint8 ctrlId, uint8 errCode)
{
    DiagTrace_CANIF_BUSO_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_CANIF, 1u) == FALSE)
    {
        return;
    }
    rec.ctrl = ctrlId;
    rec.err  = errCode;
    DiagTrace_Emit(DIAG_EVT_CANIF_BUSO, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogCanTpRx(uint16 sduId, uint16 len, uint8 stage, uint8 res)
{
    DiagTrace_CANTP_RX_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_CANTP, (res != 0u) ? 1u : 2u) == FALSE)
    {
        return;
    }
    rec.sdu   = sduId;
    rec.len   = len;
    rec.stage = stage;
    rec.res   = res;
    DiagTrace_Emit(DIAG_EVT_CANTP_RX, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogCanTpTxCf(uint16 sduId, uint8 res)
{
    DiagTrace_CANTP_TXCF_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_CANTP, (res != 0u) ? 1u : 2u) == FALSE)
    {
        return;
    }
    rec.sdu = sduId;
    rec.res = res;
    DiagTrace_Emit(DIAG_EVT_CANTP_TXCF, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogCanTpErr(uint16 sduId, uint8 errCode)
{
    DiagTrace_CANTP_ERR_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_CANTP, 1u) == FALSE)
    {
        return;
    }
    rec.sdu = sduId;
    rec.err = errCode;
    DiagTrace_Emit(DIAG_EVT_CANTP_ERR, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogPduRRx(uint16 srcPdu, uint16 dstPdu, uint16 len, uint8 ret)
{
    DiagTrace_PDUR_RX_t rec;
    if (ret == 0u)
    {
        s_DiagRxStartUs = DiagTrace_NowUs();
    }
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_PDUR, (ret != 0u) ? 1u : 2u) == FALSE)
    {
        return;
    }
    rec.src = srcPdu;
    rec.dst = dstPdu;
    rec.len = len;
    rec.ret = ret;
    DiagTrace_Emit(DIAG_EVT_PDUR_RX, &rec, (uint8)sizeof(rec));
}

void DiagTrace_NotifyTxResponse(const uint8 *sduData, uint16 sduLen)
{
    if ((sduData != NULL_PTR) && (sduLen >= 3u) && (sduData[0] == 0x7Fu) && (sduData[2] != 0x78u))
    {
        s_DcmLastNrcSid  = sduData[1];
        s_DcmLastNrcCode = sduData[2];
    }
    else if ((sduData != NULL_PTR) && (sduLen >= 1u) && (sduData[0] != 0x7Fu))
    {
        s_DcmLastNrcSid  = 0u;
        s_DcmLastNrcCode = 0u;
    }
}

void DiagTrace_LogPduRTx(uint16 srcPdu, uint16 dstPdu, uint16 len, uint8 path, uint8 ret, const uint8 *data)
{
    DiagTrace_PDUR_TX_t rec;
    uint8 n;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_PDUR, (ret != 0u) ? 1u : 2u) == FALSE)
    {
        return;
    }
    (void)memset(&rec, 0, sizeof(rec));
    rec.src  = srcPdu;
    rec.dst  = dstPdu;
    rec.len  = len;
    rec.path = path;
    rec.ret  = ret;
    if ((data != NULL_PTR) && (len > 0u))
    {
        n = DiagTrace_MinU8(len, 64u);
        (void)memcpy(rec.data, data, n);
    }
    DiagTrace_Emit(DIAG_EVT_PDUR_TX, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogDcmRx(uint16 connId, uint16 len, uint8 sid, uint8 addr,
                        uint8 ses, uint8 sec, const uint8 *data)
{
    DiagTrace_DCM_RX_t rec;
    uint8 n;

    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DCM, 1u) == FALSE)
    {
        return;
    }
    if ((g_DiagTraceCtrl.suppress3E80 != 0u) && (sid == 0x3Eu) &&
        (data != NULL_PTR) && (len >= 1u) && (data[0] == 0x80u))
    {
        return;
    }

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
    {
        n = DiagTrace_MinU8(len, 63u);
        (void)memcpy(&rec.data[1], data, n);
    }
    DiagTrace_Emit(DIAG_EVT_DCM_RX, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogDcmTxCf(uint16 connId, uint8 sid, uint8 addr, uint8 status, uint8 nrc)
{
    DiagTrace_DCM_TXCF_t rec;
    uint32 nowUs;
    uint32 startUs;
    uint8  realNrc = nrc;

    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DCM, 1u) == FALSE)
    {
        return;
    }
    if ((g_DiagTraceCtrl.suppress3E80 != 0u) && (sid == 0x3Eu) && (nrc == 0u))
    {
        return;
    }

    if ((realNrc == 0xFFu) && (s_DcmLastNrcCode != 0u) && (s_DcmLastNrcSid == sid))
    {
        realNrc = s_DcmLastNrcCode;
    }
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
}

void DiagTrace_LogDcmPend(uint16 connId, uint8 sid)
{
    DiagTrace_DCM_PEND_t rec;
    uint32 nowUs;

    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DCM, 1u) == FALSE)
    {
        return;
    }
    nowUs          = DiagTrace_NowUs();
    s_DcmPendCnt++;
    rec.conn       = (connId != 0xFFFFu) ? connId : s_DcmActiveConn;
    rec.sid        = (sid != 0u) ? sid : s_DcmActiveSid;
    rec.cnt        = s_DcmPendCnt;
    rec.elapsed_us = (s_DcmReqStartUs != 0u) ? (nowUs - s_DcmReqStartUs) : 0u;
    DiagTrace_Emit(DIAG_EVT_DCM_PEND, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogDcmFsm(uint8 item, uint8 fromV, uint8 toV, uint8 reason)
{
    DiagTrace_DCM_FSM_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DCM, 1u) == FALSE)
    {
        return;
    }
    rec.item   = item;
    rec.from_v = fromV;
    rec.to_v   = toV;
    rec.reason = reason;
    DiagTrace_Emit(DIAG_EVT_DCM_FSM, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogIpcRx(uint8 ch, uint16 len, uint16 seq, const uint8 *data, uint8 ovw)
{
    DiagTrace_IPCT_RX_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_IPCT, (ovw != 0u) ? 1u : 2u) == FALSE)
    {
        return;
    }
    if ((g_DiagTraceCtrl.suppress3E80 != 0u) && (ch == DIAG_TRACE_IPC_CH_TP) && (ovw == 0u))
    {
        return;
    }
    rec.ch   = ch;
    rec.len  = len;
    rec.seq  = seq;
    rec.sid  = ((data != NULL_PTR) && (len >= 1u)) ? data[0] : 0u;
    rec.sub0 = ((data != NULL_PTR) && (len >= 2u)) ? data[1] : 0u;
    rec.sub1 = ((data != NULL_PTR) && (len >= 3u)) ? data[2] : 0u;
    rec.ovw  = ovw;
    DiagTrace_Emit(DIAG_EVT_IPCT_RX, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogIpcMutx(uint8 ch, uint8 sid, uint8 sub, uint8 owner, uint8 decision)
{
    DiagTrace_IPCT_MUTX_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_IPCT, 1u) == FALSE)
    {
        return;
    }
    rec.ch       = ch;
    rec.sid      = sid;
    rec.sub      = sub;
    rec.owner    = owner;
    rec.decision = decision;
    DiagTrace_Emit(DIAG_EVT_IPCT_MUTX, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogDiaSec(uint8 lvl, uint8 op, uint8 errCnt, uint8 res)
{
    DiagTrace_DIA_SEC_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DIA, 1u) == FALSE)
    {
        return;
    }
    rec.lvl    = lvl;
    rec.op     = op;
    rec.errcnt = errCnt;
    rec.res    = res;
    DiagTrace_Emit(DIAG_EVT_DIA_SEC, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogDiaRid(uint16 rid, uint8 sub, uint8 stage, uint8 nrc, uint8 detail)
{
    DiagTrace_DIA_RID_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DIA, 1u) == FALSE)
    {
        return;
    }
    rec.rid    = rid;
    rec.sub    = sub;
    rec.stage  = stage;
    rec.nrc    = nrc;
    rec.detail = detail;
    DiagTrace_Emit(DIAG_EVT_DIA_RID, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogDiaOta(uint8 cmd, uint8 status, uint16 detail)
{
    DiagTrace_DIA_OTA_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DIA, 1u) == FALSE)
    {
        return;
    }
    rec.cmd    = cmd;
    rec.status = status;
    rec.detail = detail;
    DiagTrace_Emit(DIAG_EVT_DIA_OTA, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogDiaCal(uint8 ctype, uint8 stage, uint8 prog, uint8 cam, uint16 code)
{
    DiagTrace_DIA_CAL_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_DIA, 1u) == FALSE)
    {
        return;
    }
    rec.ctype = ctype;
    rec.stage = stage;
    rec.prog  = prog;
    rec.cam   = cam;
    rec.code  = code;
    DiagTrace_Emit(DIAG_EVT_DIA_CAL, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogEvmEc(uint32 prevMask, uint32 curMask)
{
    DiagTrace_EVM_EC_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_EVM, 1u) == FALSE)
    {
        return;
    }
    rec.prev_m = prevMask;
    rec.cur_m  = curMask;
    DiagTrace_Emit(DIAG_EVT_EVM_EC, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogEvmDtc(uint32 dtcId, uint8 oldSt, uint8 newSt)
{
    DiagTrace_EVM_DTC_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_EVM, 1u) == FALSE)
    {
        return;
    }
    rec.dtc    = dtcId;
    rec.old_st = oldSt;
    rec.new_st = newSt;
    DiagTrace_Emit(DIAG_EVT_EVM_DTC, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogIpcErr(uint8 ins, uint8 ch, uint8 errType, uint8 detail, uint16 len)
{
    DiagTrace_IPC_ERR_t rec;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_IPC, 1u) == FALSE)
    {
        return;
    }
    rec.ins    = ins;
    rec.ch     = ch;
    rec.err    = errType;
    rec.detail = detail;
    rec.len    = len;
    DiagTrace_Emit(DIAG_EVT_IPC_ERR, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogIpcDataRx(uint8 ins, uint8 ch, uint16 len, const uint8 *data)
{
    DiagTrace_IPC_RX_t rec;
    uint8 n;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_IPC, 1u) == FALSE)
    {
        return;
    }
    (void)memset(&rec, 0, sizeof(rec));
    rec.ins = ins;
    rec.ch  = ch;
    rec.len = len;
    if ((data != NULL_PTR) && (len > 0u))
    {
        n = DiagTrace_MinU8(len, 64u);
        (void)memcpy(rec.data, data, n);
    }
    DiagTrace_Emit(DIAG_EVT_IPC_RX, &rec, (uint8)sizeof(rec));
}

void DiagTrace_LogIpcDataTx(uint8 ins, uint8 ch, uint16 len, const uint8 *data)
{
    DiagTrace_IPC_TX_t rec;
    uint8 n;
    if (DiagTrace_IsEnabled(DIAG_TRACE_MOD_IPC, 1u) == FALSE)
    {
        return;
    }
    (void)memset(&rec, 0, sizeof(rec));
    rec.ins = ins;
    rec.ch  = ch;
    rec.len = len;
    if ((data != NULL_PTR) && (len > 0u))
    {
        n = DiagTrace_MinU8(len, 64u);
        (void)memcpy(rec.data, data, n);
    }
    DiagTrace_Emit(DIAG_EVT_IPC_TX, &rec, (uint8)sizeof(rec));
}
