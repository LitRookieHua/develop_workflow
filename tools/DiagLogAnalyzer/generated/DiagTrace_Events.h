/* ==========================================================================
 * AUTO-GENERATED FILE — DO NOT EDIT MANUALLY
 * Source: tools/trace/schema/diag_trace_schema.yaml
 * ========================================================================== */
#ifndef DIAG_TRACE_EVENTS_H_
#define DIAG_TRACE_EVENTS_H_

#include "Std_Types.h"

#define DIAG_TRACE_ECU_ID_STR       "J02R"
#define DIAG_TRACE_MAX_PAYLOAD_LEN  (72u)

/* ---------------- Enumerations ---------------- */
/* cantp_stage */
#define DIAG_TRACE_CANTP_STAGE_SF           (0u)
#define DIAG_TRACE_CANTP_STAGE_FF           (1u)
#define DIAG_TRACE_CANTP_STAGE_RX_END       (2u)
#define DIAG_TRACE_CANTP_STAGE_FC           (3u)

/* cantp_err */
#define DIAG_TRACE_CANTP_ERR_OK           (0u)
#define DIAG_TRACE_CANTP_ERR_N_AS         (1u)
#define DIAG_TRACE_CANTP_ERR_N_BS         (2u)
#define DIAG_TRACE_CANTP_ERR_N_CR         (3u)
#define DIAG_TRACE_CANTP_ERR_OVFLW        (4u)
#define DIAG_TRACE_CANTP_ERR_WAIT_MAX     (5u)
#define DIAG_TRACE_CANTP_ERR_UNEXP        (6u)

/* pdur_path */
#define DIAG_TRACE_PDUR_PATH_CAN          (0u)
#define DIAG_TRACE_PDUR_PATH_IPC          (1u)

/* addr_mode */
#define DIAG_TRACE_ADDR_MODE_PHYS         (0u)
#define DIAG_TRACE_ADDR_MODE_FUNC         (1u)

/* dcm_status */
#define DIAG_TRACE_DCM_STATUS_POS_OK       (0u)
#define DIAG_TRACE_DCM_STATUS_POS_NOT_OK   (1u)
#define DIAG_TRACE_DCM_STATUS_NEG_OK       (2u)
#define DIAG_TRACE_DCM_STATUS_NEG_NOT_OK   (3u)

/* fsm_item */
#define DIAG_TRACE_FSM_ITEM_SES          (0u)
#define DIAG_TRACE_FSM_ITEM_SEC          (1u)

/* fsm_reason */
#define DIAG_TRACE_FSM_REASON_REQ          (0u)
#define DIAG_TRACE_FSM_REASON_S3_TOUT      (1u)
#define DIAG_TRACE_FSM_REASON_RESET        (2u)
#define DIAG_TRACE_FSM_REASON_ERR          (3u)

/* ipc_ch */
#define DIAG_TRACE_IPC_CH_UDS          (0u)
#define DIAG_TRACE_IPC_CH_TP           (1u)

/* mutex_decision */
#define DIAG_TRACE_MUTEX_DECISION_OK           (0u)
#define DIAG_TRACE_MUTEX_DECISION_NRC21        (1u)
#define DIAG_TRACE_MUTEX_DECISION_NRC78_FIFO   (2u)
#define DIAG_TRACE_MUTEX_DECISION_DROP         (3u)

/* dia_sec_op */
#define DIAG_TRACE_DIA_SEC_OP_SEED         (0u)
#define DIAG_TRACE_DIA_SEC_OP_KEY_OK       (1u)
#define DIAG_TRACE_DIA_SEC_OP_KEY_FAIL     (2u)
#define DIAG_TRACE_DIA_SEC_OP_LOCKED       (3u)

/* dia_rid_stage */
#define DIAG_TRACE_DIA_RID_STAGE_START        (0u)
#define DIAG_TRACE_DIA_RID_STAGE_STOP         (1u)
#define DIAG_TRACE_DIA_RID_STAGE_RESULT       (2u)
#define DIAG_TRACE_DIA_RID_STAGE_REJECT       (3u)

/* dia_cal_stage */
#define DIAG_TRACE_DIA_CAL_STAGE_START        (0u)
#define DIAG_TRACE_DIA_CAL_STAGE_PROG         (1u)
#define DIAG_TRACE_DIA_CAL_STAGE_OK           (2u)
#define DIAG_TRACE_DIA_CAL_STAGE_FAIL         (3u)
#define DIAG_TRACE_DIA_CAL_STAGE_TOUT         (4u)
#define DIAG_TRACE_DIA_CAL_STAGE_CAM_ERR      (5u)

/* dia_ota_cmd */
#define DIAG_TRACE_DIA_OTA_CMD_PRECOND      (0u)
#define DIAG_TRACE_DIA_OTA_CMD_STOP_DTC     (1u)
#define DIAG_TRACE_DIA_OTA_CMD_START_DTC    (2u)
#define DIAG_TRACE_DIA_OTA_CMD_STOP_COM     (3u)
#define DIAG_TRACE_DIA_OTA_CMD_START_COM    (4u)
#define DIAG_TRACE_DIA_OTA_CMD_RESET        (5u)
#define DIAG_TRACE_DIA_OTA_CMD_CHKSUM_ERR   (6u)

/* ipc_err_type */
#define DIAG_TRACE_IPC_ERR_TYPE_OPEN_FAIL    (0u)
#define DIAG_TRACE_IPC_ERR_TYPE_SEND_FAIL    (1u)
#define DIAG_TRACE_IPC_ERR_TYPE_SIZE_ERR     (2u)
#define DIAG_TRACE_IPC_ERR_TYPE_FIFO_FULL    (3u)
#define DIAG_TRACE_IPC_ERR_TYPE_WDG_RST      (4u)
#define DIAG_TRACE_IPC_ERR_TYPE_UNSOL_RX     (5u)
#define DIAG_TRACE_IPC_ERR_TYPE_PARSE_ERR    (6u)

/* ---------------- Event MsgIDs (32-bit DLT Non-Verbose ID) ---------------- */
#define DIAG_EVT_SYS_DROP       (0xDD000F01u)  /* DiagTrace RingBuffer overflow drop counter */
#define DIAG_EVT_CANIF_RX       (0xDD010101u)  /* Diagnostic CAN frame received at CanIf_RxIndication */
#define DIAG_EVT_CANIF_TXCF     (0xDD010201u)  /* Diagnostic CAN frame TxConfirmation */
#define DIAG_EVT_CANIF_BUSO     (0xDD010F01u)  /* CAN Controller BusOff */
#define DIAG_EVT_CANTP_RX       (0xDD020101u)  /* CanTp SF/FF/RxEnd milestone */
#define DIAG_EVT_CANTP_TXCF     (0xDD020201u)  /* CanTp TxConfirmation */
#define DIAG_EVT_CANTP_ERR      (0xDD020F01u)  /* CanTp timeout or flow control error */
#define DIAG_EVT_PDUR_RX        (0xDD030101u)  /* PduR diagnostic Rx routing to DCM */
#define DIAG_EVT_PDUR_TX        (0xDD030201u)  /* PduR DCM response routing (DoCAN vs DoIP IPC) with total len + first 8B */
#define DIAG_EVT_DCM_RX         (0xDD040101u)  /* DCM service request received at DSD */
#define DIAG_EVT_DCM_TXCF       (0xDD040201u)  /* DCM service confirmation (positive or negative response) */
#define DIAG_EVT_DCM_PEND       (0xDD040301u)  /* DCM NRC 0x78 ResponsePending sent */
#define DIAG_EVT_DCM_FSM        (0xDD040401u)  /* DCM session or security state transition */
#define DIAG_EVT_IPCT_RX        (0xDD050101u)  /* DoIP UDS/TP frame enqueued in Cat1 MDMA ISR */
#define DIAG_EVT_IPCT_MUTX      (0xDD050201u)  /* DoIP/DoCAN channel mutex decision */
#define DIAG_EVT_DIA_SEC        (0xDD060101u)  /* 0x27 SecurityAccess seed/key verification milestone */
#define DIAG_EVT_DIA_RID        (0xDD060201u)  /* 0x31 RoutineControl & calibration milestone/rejection */
#define DIAG_EVT_DIA_OTA        (0xDD060301u)  /* Download/OTA precondition, DTC/Com control, reset and checksum error */
#define DIAG_EVT_DIA_CAL        (0xDD060401u)  /* Camera/EOL/AFT calibration lifecycle (start/progress/ok/fail/timeout/per-cam error) */
#define DIAG_EVT_EVM_EC         (0xDD070101u)  /* DEM EnableCondition bitmask transition (on-change only) */
#define DIAG_EVT_EVM_DTC        (0xDD070201u)  /* DTC status transition callback */
#define DIAG_EVT_IPC_ERR        (0xDD080101u)  /* Unified IPC error/anomaly (open/send/size/fifo/watchdog/unsolicited) */
#define DIAG_EVT_IPC_RX         (0xDD080201u)  /* IPC diagnostic/OTA/control frame received (total len + first 8B) */
#define DIAG_EVT_IPC_TX         (0xDD080301u)  /* IPC diagnostic/OTA/control frame transmitted (total len + first 8B) */

/* ---------------- Packed Event Payload Structs (<= 72 Bytes) ---------------- */
/* SYS_DROP (4 bytes) */
typedef struct __attribute__((packed)) {
    uint32 drop_cnt;
} DiagTrace_SYS_DROP_t;

/* CANIF_RX (71 bytes) */
typedef struct __attribute__((packed)) {
    uint32 cid;
    uint16 pdu;
    uint8 dlc;
    uint8 data[64];
} DiagTrace_CANIF_RX_t;

/* CANIF_TXCF (7 bytes) */
typedef struct __attribute__((packed)) {
    uint32 cid;
    uint16 pdu;
    uint8 res;
} DiagTrace_CANIF_TXCF_t;

/* CANIF_BUSO (2 bytes) */
typedef struct __attribute__((packed)) {
    uint8 ctrl;
    uint8 err;
} DiagTrace_CANIF_BUSO_t;

/* CANTP_RX (6 bytes) */
typedef struct __attribute__((packed)) {
    uint16 sdu;
    uint16 len;
    uint8 stage;
    uint8 res;
} DiagTrace_CANTP_RX_t;

/* CANTP_TXCF (3 bytes) */
typedef struct __attribute__((packed)) {
    uint16 sdu;
    uint8 res;
} DiagTrace_CANTP_TXCF_t;

/* CANTP_ERR (3 bytes) */
typedef struct __attribute__((packed)) {
    uint16 sdu;
    uint8 err;
} DiagTrace_CANTP_ERR_t;

/* PDUR_RX (7 bytes) */
typedef struct __attribute__((packed)) {
    uint16 src;
    uint16 dst;
    uint16 len;
    uint8 ret;
} DiagTrace_PDUR_RX_t;

/* PDUR_TX (72 bytes) */
typedef struct __attribute__((packed)) {
    uint16 src;
    uint16 dst;
    uint16 len;
    uint8 path;
    uint8 ret;
    uint8 data[64];
} DiagTrace_PDUR_TX_t;

/* DCM_RX (72 bytes) */
typedef struct __attribute__((packed)) {
    uint16 conn;
    uint16 len;
    uint8 sid;
    uint8 addr;
    uint8 ses;
    uint8 sec;
    uint8 data[64];
} DiagTrace_DCM_RX_t;

/* DCM_TXCF (10 bytes) */
typedef struct __attribute__((packed)) {
    uint16 conn;
    uint8 sid;
    uint8 addr;
    uint8 status;
    uint8 nrc;
    uint32 cost_us;
} DiagTrace_DCM_TXCF_t;

/* DCM_PEND (8 bytes) */
typedef struct __attribute__((packed)) {
    uint16 conn;
    uint8 sid;
    uint8 cnt;
    uint32 elapsed_us;
} DiagTrace_DCM_PEND_t;

/* DCM_FSM (4 bytes) */
typedef struct __attribute__((packed)) {
    uint8 item;
    uint8 from_v;
    uint8 to_v;
    uint8 reason;
} DiagTrace_DCM_FSM_t;

/* IPCT_RX (9 bytes) */
typedef struct __attribute__((packed)) {
    uint8 ch;
    uint16 len;
    uint16 seq;
    uint8 sid;
    uint8 sub0;
    uint8 sub1;
    uint8 ovw;
} DiagTrace_IPCT_RX_t;

/* IPCT_MUTX (5 bytes) */
typedef struct __attribute__((packed)) {
    uint8 ch;
    uint8 sid;
    uint8 sub;
    uint8 owner;
    uint8 decision;
} DiagTrace_IPCT_MUTX_t;

/* DIA_SEC (4 bytes) */
typedef struct __attribute__((packed)) {
    uint8 lvl;
    uint8 op;
    uint8 errcnt;
    uint8 res;
} DiagTrace_DIA_SEC_t;

/* DIA_RID (6 bytes) */
typedef struct __attribute__((packed)) {
    uint16 rid;
    uint8 sub;
    uint8 stage;
    uint8 nrc;
    uint8 detail;
} DiagTrace_DIA_RID_t;

/* DIA_OTA (4 bytes) */
typedef struct __attribute__((packed)) {
    uint8 cmd;
    uint8 status;
    uint16 detail;
} DiagTrace_DIA_OTA_t;

/* DIA_CAL (6 bytes) */
typedef struct __attribute__((packed)) {
    uint8 ctype;
    uint8 stage;
    uint8 prog;
    uint8 cam;
    uint16 code;
} DiagTrace_DIA_CAL_t;

/* EVM_EC (8 bytes) */
typedef struct __attribute__((packed)) {
    uint32 prev_m;
    uint32 cur_m;
} DiagTrace_EVM_EC_t;

/* EVM_DTC (6 bytes) */
typedef struct __attribute__((packed)) {
    uint32 dtc;
    uint8 old_st;
    uint8 new_st;
} DiagTrace_EVM_DTC_t;

/* IPC_ERR (6 bytes) */
typedef struct __attribute__((packed)) {
    uint8 ins;
    uint8 ch;
    uint8 err;
    uint8 detail;
    uint16 len;
} DiagTrace_IPC_ERR_t;

/* IPC_RX (68 bytes) */
typedef struct __attribute__((packed)) {
    uint8 ins;
    uint8 ch;
    uint16 len;
    uint8 data[64];
} DiagTrace_IPC_RX_t;

/* IPC_TX (68 bytes) */
typedef struct __attribute__((packed)) {
    uint8 ins;
    uint8 ch;
    uint16 len;
    uint8 data[64];
} DiagTrace_IPC_TX_t;

/* ---------------- Event Metadata Table (APID / CTID / Level) ---------------- */
typedef struct {
    uint32      msgId;
    const char *mod;
    const char *evt;
    char        apid[4];
    char        ctid[4];
    uint8       noar;
    uint8       level;      /* 1=L1, 2=L2 */
    uint8       dltLogLvl;  /* 2=ERR, 3=WARN, 4=INFO */
    uint8       payloadLen;
} DiagTrace_EvtMeta_t;

#define DIAG_TRACE_EVENT_COUNT (24u)
static const DiagTrace_EvtMeta_t g_DiagTraceEvtMeta[DIAG_TRACE_EVENT_COUNT] = {
    { 0xDD000F01u, "SYS", "DROP", { 'S', 'Y', 'S', ' ' }, { 'D', 'R', 'O', 'P' }, 1u, 1u, 3u, 4u },
    { 0xDD010101u, "CANIF", "RX", { 'C', 'A', 'N', 'I' }, { 'R', 'X', ' ', ' ' }, 4u, 2u, 4u, 71u },
    { 0xDD010201u, "CANIF", "TXCF", { 'C', 'A', 'N', 'I' }, { 'T', 'X', ' ', ' ' }, 3u, 2u, 4u, 7u },
    { 0xDD010F01u, "CANIF", "BUSO", { 'C', 'A', 'N', 'I' }, { 'E', 'R', 'R', ' ' }, 2u, 1u, 2u, 2u },
    { 0xDD020101u, "CANTP", "RX", { 'C', 'N', 'T', 'P' }, { 'R', 'X', ' ', ' ' }, 4u, 2u, 4u, 6u },
    { 0xDD020201u, "CANTP", "TXCF", { 'C', 'N', 'T', 'P' }, { 'T', 'X', ' ', ' ' }, 2u, 2u, 4u, 3u },
    { 0xDD020F01u, "CANTP", "ERR", { 'C', 'N', 'T', 'P' }, { 'T', 'O', 'U', 'T' }, 2u, 1u, 2u, 3u },
    { 0xDD030101u, "PDUR", "RX", { 'P', 'D', 'U', 'R' }, { 'R', 'X', ' ', ' ' }, 4u, 2u, 4u, 7u },
    { 0xDD030201u, "PDUR", "TX", { 'P', 'D', 'U', 'R' }, { 'T', 'X', ' ', ' ' }, 6u, 2u, 4u, 72u },
    { 0xDD040101u, "DCM", "RX", { 'D', 'C', 'M', ' ' }, { 'R', 'X', ' ', ' ' }, 7u, 1u, 4u, 72u },
    { 0xDD040201u, "DCM", "TXCF", { 'D', 'C', 'M', ' ' }, { 'T', 'X', ' ', ' ' }, 6u, 1u, 4u, 10u },
    { 0xDD040301u, "DCM", "PEND", { 'D', 'C', 'M', ' ' }, { 'P', 'E', 'N', 'D' }, 4u, 1u, 3u, 8u },
    { 0xDD040401u, "DCM", "FSM", { 'D', 'C', 'M', ' ' }, { 'F', 'S', 'M', ' ' }, 4u, 1u, 4u, 4u },
    { 0xDD050101u, "IPCT", "RX", { 'I', 'P', 'C', 'T' }, { 'R', 'X', ' ', ' ' }, 7u, 2u, 4u, 9u },
    { 0xDD050201u, "IPCT", "MUTX", { 'I', 'P', 'C', 'T' }, { 'M', 'U', 'T', 'X' }, 5u, 1u, 4u, 5u },
    { 0xDD060101u, "DIA", "SEC", { 'D', 'I', 'A', ' ' }, { 'S', 'E', 'C', ' ' }, 4u, 1u, 4u, 4u },
    { 0xDD060201u, "DIA", "RID", { 'D', 'I', 'A', ' ' }, { 'R', 'I', 'D', ' ' }, 5u, 1u, 4u, 6u },
    { 0xDD060301u, "DIA", "OTA", { 'D', 'I', 'A', ' ' }, { 'O', 'T', 'A', ' ' }, 3u, 1u, 4u, 4u },
    { 0xDD060401u, "DIA", "CAL", { 'D', 'I', 'A', ' ' }, { 'C', 'A', 'L', ' ' }, 5u, 1u, 4u, 6u },
    { 0xDD070101u, "EVM", "EC", { 'E', 'V', 'M', ' ' }, { 'E', 'C', ' ', ' ' }, 2u, 1u, 4u, 8u },
    { 0xDD070201u, "EVM", "DTC", { 'E', 'V', 'M', ' ' }, { 'D', 'T', 'C', ' ' }, 3u, 1u, 4u, 6u },
    { 0xDD080101u, "IPC", "ERR", { 'I', 'P', 'C', ' ' }, { 'E', 'R', 'R', ' ' }, 5u, 1u, 2u, 6u },
    { 0xDD080201u, "IPC", "RX", { 'I', 'P', 'C', ' ' }, { 'R', 'X', ' ', ' ' }, 4u, 1u, 4u, 68u },
    { 0xDD080301u, "IPC", "TX", { 'I', 'P', 'C', ' ' }, { 'T', 'X', ' ', ' ' }, 4u, 1u, 4u, 68u },
};

#endif /* DIAG_TRACE_EVENTS_H_ */
