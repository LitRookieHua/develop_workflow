# -*- coding: utf-8 -*-
"""根据 JIRA CMCRXJ6B 需求树填充 RX/UDS_Diagnostic_Questionnaire_RX.xlsx 的全部 sheet。

需求来源 (JIRA easeRequirements, CMCRXJ6B 项目, folder 28979 "Diagnostic", 2026-12-04 拉取):
- CMCRXJ6B-26/27/28/29/30/31/32/33/34/35/36/37/38/39  Service List (NRC 优先级/会话/安全矩阵)
- CMCRXJ6B-44..58/95/97/107..115/817..832  DID List (37 个需求 DID 的会话/安全矩阵)
- CMCRXJ6B-829/59/60/61/824/825     RID List
- CMCRXJ6B-1418                    Dem Debug Mode (DID 2A80/2A82, RID 2A81)
- CMCRXJ6B-25                      P2/P2* 时序 (General sheet)

约定:
- 会话 D/P/E; 安全 L(Locked)/A(Level1 OEM)/B(Level3 FBL)/IM(Imotion)
- 权限格子值与需求原文一致 ("22:Yes 2E:No" / "22:No 2E:No")
- JIRA 需求树未覆盖的实现内部 DID (2A0B/2A0C/2A0D/2A0E/2A0F/2A1D/F289) 保留并在 Remark/JIRA 列标注
"""
import shutil
from pathlib import Path

import openpyxl
from openpyxl.worksheet.datavalidation import DataValidation, DataValidationList

BASE = Path(__file__).resolve().parent.parent
TEMPLATE = BASE / 'UDS_Diagnostic_Questionnaire_Template.xlsx'
OUT = Path(__file__).resolve().parent / 'UDS_Diagnostic_Questionnaire_RX.xlsx'

shutil.copyfile(TEMPLATE, OUT)
wb = openpyxl.load_workbook(OUT)


def clear_from(ws, row):
    for r in range(row, ws.max_row + 1):
        for c in range(1, ws.max_column + 1):
            ws.cell(row=r, column=c).value = None


# ============================== History ==============================
ws = wb['History']
ws['A3'] = 'V1.0'
ws['B3'] = '2026-12-02'
ws['C3'] = 'Hua Yao / 姚华'
ws['D3'] = ('Initialized from RX implementation (J6B Dcm/CanTp arxml, ov_dia DID handler/lookup '
            'table, NVM list, version_did JSON; develop HEAD 2026-12-02): General + Service(11 svc/26 rows) '
            '+ DID(46) + RID(7 RIDs/9 rows) + NVM(19 rows)')
ws['A4'] = 'V1.1'
ws['B4'] = '2026-12-04'
ws['C4'] = 'Hua Yao / 姚华'
ws['D4'] = ('Revised per JIRA CMCRXJ6B requirement tree (folder 28979 Diagnostic, 2026-12-04): '
            'Service NRC priority/session/security matrix updated; 0x11 0x02/0x03 removed (CMCRXJ6B-27 '
            'defines 0x01 only); added 0x34/0x36/0x37 and 0x27 0x61/0x62 (Level49, CMCRXJ6B-1418); '
            'DID 37 requirement rows session/security matrix aligned, 0x2A80/0x2A82 added (1418); '
            'RID F001/F002/FF00/FF01/FE00/FE01 session/security aligned, StopRoutine rows and '
            '0x2A81 Dem Debug Event added; implementation-only DIDs retained with JIRA column marked')

# ============================== General ==============================
G = {
    'Communication Protocol': 'CANFD',
    'CAN Baudrate': '500000bps',
    'CP_CANFDBaudrate': '2000000bps',
    'CP_CANFDTxMaxDataLength': 'TX_DL = 64, CANFD',
    'CP_CANFDBitSamplePoint': 'N/A (not configured in Can arxml)',
    'CP_CANFDSyncJumpWidth': 'N/A (not configured in Can arxml)',
    'Physical Request CAN ID': '0x712',
    'Functional Request CAN ID': '0x7DF',
    'Physical Response CAN ID': '0x713',
    'DoIP Edge Node Address': 'Not Supported',
    'Physical Request DoIP ID': 'Not Supported',
    'Functional Request DoIP ID': 'Not Supported',
    'Remote Tester Logical Address': 'Not Supported',
    'IP': 'Not Supported',
    'P2Server': '50ms',
    'P2*Server': '2000ms',
    'ΔP2': '150ms',
    'S3Server': '5000ms',
    'P2Client': '200ms',
    'P2*Client': '2150ms',
    'P3Client_Phys': '400ms',
    'P3Client_Func': '400ms',
    'S3Client': '2000ms',
    'PNRC0x21_Repetition_Time': 'N/A (CAN only)',
    'PNRC0x21_CompletionTimeout': 'N/A (CAN only)',
    'PNRC0x78_CompletionTimeout': 'N/A (CAN only)',
    'P6Client': '200ms',
    'P6*Client': '2150ms',
    'ΔP6': '150ms',
    'N_Ar': '70ms',
    'N_As': '70ms',
    'N_Br': '10ms',
    'N_Bs': '150ms',
    'N_Cr': '150ms',
    'N_Cs': '10ms',
    'CP_StMin (Application software)': '20ms',
    'CP_StMin (Boot software)': 'N/A',
    'CP_BlockSize': '8',
    'A_DoIP_Ctrl': 'Not Supported',
    'A_DoIP_Announce_Wait': 'Not Supported',
    'A_DoIP_Announce_Interval': 'Not Supported',
    'A_DoIP_Announce_Num': 'Not Supported',
    'A_DoIP_Diagnostic_Message': 'Not Supported',
    'T_TCP_General_Inactivity': 'Not Supported',
    'T_TCP_Initial_Inactivity': 'Not Supported',
    'T_TCP_Alive_Check': 'Not Supported',
    'A_Processing_Time': '2000ms',
    'A_Vehicle_Discovery_Timer': 'Not Supported',
}
ws = wb['General']
filled = 0
for r in range(3, ws.max_row + 1):
    item = ws.cell(row=r, column=3).value
    if item in G:
        ws.cell(row=r, column=4).value = G[item]
        filled += 1
missing = set(G) - {ws.cell(row=r, column=3).value for r in range(3, ws.max_row + 1)}
print('General: filled %d, unmatched: %s' % (filled, missing or 'none'))

# ============================== CanTp ==============================
# (connection, pad_byte, pad_act, period, bs, stmin, nas, nbs, ncs, nar, nbr, ncr, remark)
C = [
    ('CanTpGeneral', '0xAA', 'ON', None, None, None, None, None, None, None, None, None,
     '全局: PaddingByte=0xAA, PaddingActivation 同时写 2 Rx + 2 Tx 容器'),
    ('CanTpConfig', None, None, 10, None, None, None, None, None, None, None, None,
     'CanTpMainFunctionPeriod = 10ms (arxml 0.01s)'),
    ('RX_UdsRxPhy_Can_Network_Channel', None, None, None, 8, 20, None, None, None, 70, 10, 150,
     'CanTpRxNSdu: Bs/STmin/N_Ar/N_Br/N_Cr (arxml 0.02/0.07/0.01/0.15s)'),
    ('RX_UdsRxFnc_Can_Network_Channel', None, None, None, 8, 20, None, None, None, 70, 10, 150,
     'CanTpRxNSdu: Bs/STmin/N_Ar/N_Br/N_Cr (functional)'),
    ('TX_UdsTxPhy_Can_Network_Channel', None, None, None, None, None, 70, 150, 10, None, None, None,
     'CanTpTxNSdu: N_As/N_Bs/N_Cs (arxml 0.07/0.15/0.01s)'),
    ('CanTpTxNSdu_Diag_Func_CAN1', None, None, None, None, None, 70, 150, 10, None, None, None,
     'CanTpTxNSdu: N_As/N_Bs/N_Cs (functional, CAN1)'),
]
ws = wb['CanTp']
clear_from(ws, 2)
for i, row in enumerate(C):
    r = 2 + i
    for cidx, v in enumerate(row, 1):
        if v is not None:
            ws.cell(row=r, column=cidx).value = v
print('CanTp: %d rows' % len(C))

# ============================== Service List ==============================
# 依据 JIRA CMCRXJ6B-26..39; 列: sid, name, sub, sub_name, callback, nrc, nrc22, sprmib,
# addr, D, P, E, Locked, App(Level1), Boot(Level3), iMotion, jira, remark
SPEED22 = 'Vehicle speed>5km/h; 车速丢失/无效时可用0km/h'
SPEEDV22 = 'Voltage<9V; Voltage>16V; Vehicle speed>5km/h; 车速丢失/无效时可用0km/h'
S = [
    ('0x10', 'SessionControl', '0x01', 'Default Session', '', '13>12>22', '', 'Y', 'P/F', 'Y', 'Y', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-26', ''),
    ('0x10', 'SessionControl', '0x02', 'Programming Session', '', '13>12>22', SPEEDV22, 'N', 'P', 'N', 'Y', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-26', ''),
    ('0x10', 'SessionControl', '0x03', 'Extended Diagnostic Session', '', '13>12>22', '', 'Y', 'P/F', 'Y', 'N', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-26', ''),
    ('0x11', 'EcuReset', '0x01', 'ECU Hard Reset', 'idia_ecu_reset', '13>12>22', SPEED22, 'Y', 'P/F', 'Y', 'Y', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-27', 'JIRA 仅定义 0x11 0x01'),
    ('0x14', 'ClearDiagnosticInformation', '/', '/', '', '13>31>22>72', '', 'Y', 'P/F', 'Y', 'N', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-34', '仅支持 DTC 组 0xFFFFFF (CMCRXJ6B-41)'),
    ('0x19', 'ReadDtcInformation', '0x01', 'ReportNumberOfDTCByStatusMask', '', '13>12>31', '', 'N', 'P/F', 'Y', 'N', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-35', ''),
    ('0x19', 'ReadDtcInformation', '0x02', 'ReportDTCByStatusMask', '', '13>12>31', '', 'N', 'P/F', 'Y', 'N', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-35', ''),
    ('0x19', 'ReadDtcInformation', '0x04', 'ReportDTCSnapshotRecordByDTCNumber', '', '13>12>31', '', 'N', 'P', 'Y', 'N', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-35', ''),
    ('0x19', 'ReadDtcInformation', '0x06', 'ReportDTCExtendedDataRecordByDTCNumber', '', '13>12>31', '', 'N', 'P', 'Y', 'N', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-35', ''),
    ('0x19', 'ReadDtcInformation', '0x0A', 'ReportSupportedDTC', '', '13>12>31', '', 'N', 'P/F', 'Y', 'N', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-35', ''),
    ('0x22', 'ReadDataByIdentifier', '/', '/', 'idia_read_data_by_identifier', '13>33>22>31>14', '', 'N', 'P/F', 'Y', 'Y', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-32', ''),
    ('0x27', 'SecurityAccess', '0x01', 'Application Seed (Level1)', '', '13>12>37>22', SPEED22, 'N', 'P', 'N', 'N', 'Y', 'Y', 'Y', 'N', '', 'CMCRXJ6B-28', 'Level1 客户解锁'),
    ('0x27', 'SecurityAccess', '0x02', 'Application Key (Level1)', '', '13>12>24>35>36>22', SPEED22, 'N', 'P', 'N', 'N', 'Y', 'Y', 'Y', 'N', '', 'CMCRXJ6B-28', 'Level1 客户解锁'),
    ('0x27', 'SecurityAccess', '0x11', 'Bootloader Seed (Level3)', '', '13>12>37>22', SPEED22, 'N', 'P', 'N', 'Y', 'N', 'Y', 'N', 'Y', '', 'CMCRXJ6B-28', 'Level3 FBL 解锁'),
    ('0x27', 'SecurityAccess', '0x12', 'Bootloader Key (Level3)', '', '13>12>24>35>36>22', SPEED22, 'N', 'P', 'N', 'Y', 'N', 'Y', 'N', 'Y', '', 'CMCRXJ6B-28', 'Level3 FBL 解锁'),
    ('0x27', 'SecurityAccess', '0x61', 'Imotion Seed (Level49)', '', '13>12>37>22', SPEED22, 'N', 'P', 'N', 'N', 'Y', 'N', 'N', 'Y', 'CMCRXJ6B-1418', 'CMCRXJ6B-1418 要求 Imotion 解锁; CMCRXJ6B-28 未列出, 待需求澄清'),
    ('0x27', 'SecurityAccess', '0x62', 'Imotion Key (Level49)', '', '13>12>24>35>36>22', SPEED22, 'N', 'P', 'N', 'N', 'Y', 'N', 'N', 'Y', 'CMCRXJ6B-1418', 'CMCRXJ6B-1418 要求 Imotion 解锁; CMCRXJ6B-28 未列出, 待需求澄清'),
    ('0x28', 'CommunicationControl', '0x00', 'EnableRxAndTx', '', '13>12>31>22', SPEED22, 'Y', 'P/F', 'N', 'N', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-29', ''),
    ('0x28', 'CommunicationControl', '0x03', 'DisableRxAndTx', '', '13>12>31>22', SPEED22, 'Y', 'P/F', 'N', 'N', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-29', ''),
    ('0x2E', 'WriteDataByIdentifier', '/', '/', 'idia_write_data_by_identifier', '13>31>33>22>72', SPEED22, 'N', 'P', 'N', 'Y', 'Y', 'N', 'Y', 'Y', '', 'CMCRXJ6B-33', ''),
    ('0x31', 'RoutineControl', '0x01', 'StartRoutine', 'idia_routine_control', '13>31>33>12>13>22>24', '', 'N', 'P/F', 'N', 'Y', 'Y', 'N', 'Y', 'Y', '', 'CMCRXJ6B-36', 'JIRA 原文 NRC 列为 13>31>33>12>13>22>24 (13 重复), 待需求澄清'),
    ('0x31', 'RoutineControl', '0x02', 'StopRoutine', 'idia_routine_control', '13>31>33>12>13>22>24', '', 'N', 'P/F', 'N', 'Y', 'Y', 'N', 'Y', 'Y', '', 'CMCRXJ6B-36', ''),
    ('0x31', 'RoutineControl', '0x03', 'RequestRoutineResults', 'idia_routine_control', '13>31>33>12>13>22>24', '', 'N', 'P/F', 'N', 'Y', 'Y', 'N', 'Y', 'Y', '', 'CMCRXJ6B-36', ''),
    ('0x34', 'RequestDownload', '/', '/', '', '13>31>34>33>22>70', SPEEDV22, 'N', 'P', 'N', 'Y', 'N', 'N', 'N', 'Y', '', 'CMCRXJ6B-37', 'dataFormatIdentifier=00; addressAndLengthFormatIdentifier=44'),
    ('0x36', 'TransferData', '/', '/', '', '13>24>71>73>31>72>92/93', '', 'N', 'P', 'N', 'Y', 'N', 'N', 'N', 'Y', '', 'CMCRXJ6B-38', ''),
    ('0x37', 'RequestTransferExit', '/', '/', '', '24>13>31>72', '', 'N', 'P', 'N', 'Y', 'N', 'N', 'N', 'Y', '', 'CMCRXJ6B-39', ''),
    ('0x3E', 'TesterPresent', '0x00', 'TesterPresent', '', '13>12', '', 'Y', 'P/F', 'Y', 'Y', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-31', ''),
    ('0x85', 'ControlDtcSetting', '0x01', 'DTCLoggingOn', '', '13>12>22', SPEED22, 'Y', 'P/F', 'N', 'N', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-30', ''),
    ('0x85', 'ControlDtcSetting', '0x02', 'DTCLoggingOff', '', '13>12>22', SPEED22, 'Y', 'P/F', 'N', 'N', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-30', ''),
]
ws = wb['Service List']
clear_from(ws, 3)
for i, row in enumerate(S):
    r = 3 + i
    for cidx, v in enumerate(row, 1):
        if v != '':
            ws.cell(row=r, column=cidx).value = v
print('Service List: %d rows' % len(S))

# ============================== DID List ==============================
# 依据 JIRA CMCRXJ6B-44..58/95/97/107..115/817..832 + 1418;
# 列: did, name, $22, $2E, type, source, default, length, D, P, E, Locked, App(L1), Boot(L3), iMotion, jira, remark
D = [
    ('0x0110', 'Manufactory Mode', 'Yes', 'Yes', 'Hex', 'NvmDid', '0xFF', '1', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:Yes', '22:Yes 2E:No', '22:Yes 2E:Yes', '22:No 2E:No', '22:Yes 2E:Yes', 'CMCRXJ6B-55', 'NVM Z016_ManufactoryMode'),
    ('0x2A0B', 'Internal Voltage', 'Yes', 'No', 'Hex', 'iMotionDid', '', 50, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '—', 'Diag_Get_Voltage; 实现内部 DID, JIRA 需求树未覆盖'),
    ('0x2A0C', 'Internal Temperature', 'Yes', 'No', 'Hex', 'iMotionDid', '', 30, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-830/831/832', 'Diag_Get_Temperature + camera temp; D101/D102/D199 需求引用其温度信号'),
    ('0x2A0D', 'Dem Internal Event Active Status', 'Yes', 'No', 'Hex', 'iMotionDid', '', 225, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '—', 'Evm_GetInternalEventActiveStatus; 实现内部 DID, JIRA 需求树未覆盖'),
    ('0x2A0E', 'Dem Internal Event Operation Cycle Active Status', 'Yes', 'No', 'Hex', 'iMotionDid', '', 225, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '—', 'Evm_GetInternalEventOpActiveStatus; 实现内部 DID, JIRA 需求树未覆盖'),
    ('0x2A0F', 'Dem Internal Event History Status', 'Yes', 'No', 'Hex', 'iMotionDid', '', 225, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '—', 'Evm_GetInternalEventHistoryStatus; 实现内部 DID, JIRA 需求树未覆盖'),
    ('0x2A1D', 'FIM Status', 'Yes', 'No', 'Hex', 'iMotionDid', '', 25, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '—', 'CFimManager::getFimidStatus; 实现内部 DID, JIRA 需求树未覆盖'),
    ('0x2A80', 'Dem Debug Mode', 'Yes', 'Yes', 'Hex', 'DynamicDid', '', 1, '22:No 2E:No', '22:No 2E:No', '22:Yes 2E:Yes', '22:No 2E:No', '22:No 2E:No', '22:No 2E:No', '22:Yes 2E:Yes', 'CMCRXJ6B-1418', 'g_demDebugMode_u8; DebugMode=0x00 时 2E 返回 NRC22'),
    ('0x2A82', 'Dem Enable Condition Status', 'Yes', 'Yes', 'Hex', 'DynamicDid', '', 32, '22:No 2E:No', '22:No 2E:No', '22:Yes 2E:Yes', '22:No 2E:No', '22:No 2E:No', '22:No 2E:No', '22:Yes 2E:Yes', 'CMCRXJ6B-1418', 'Dem_GetEnableCondition; DebugMode=0x00 时 2E 返回 NRC22'),
    ('0xD101', 'ECU Ambient Temperature', 'Yes', 'No', 'Hex', 'iMotionDid', '', 2, '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-830', '2A0C bytes 0-1, signed 0.01C'),
    ('0xD102', 'J6B Internal Temperature', 'Yes', 'No', 'Hex', 'iMotionDid', '', 2, '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-831', 'max(J6B TS1/MCU TS1/TS2)'),
    ('0xD107', 'SOC Software Version', 'Yes', 'No', 'ASCII', 'VersionDid', 'V1.0.0', 8, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-818', 'right-aligned 0x20'),
    ('0xD113', 'After-sales Calibration Result', 'Yes', 'No', 'Hex', 'NvmDid', '', 7, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-827', 'NVM Z040'),
    ('0xD117', 'Calibration Status', 'Yes', 'No', 'Hex', 'NvmDid', '', 1, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-56', 'NVM Z041'),
    ('0xD118', 'After-sales Calibration AVM Progress', 'Yes', 'No', 'Hex', 'iMotionDid', '', 1, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-828', 'CalibrationSchmPrograss 0-100'),
    ('0xD119', 'KL30 Power Voltage', 'Yes', 'No', 'Hex', 'iMotionDid', '', 1, '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-53', '0.1V/LSB, saturate 25.5V'),
    ('0xD124', 'EOL Calibration Result', 'Yes', 'No', 'Hex', 'NvmDid', '', 7, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-826', 'NVM Z042'),
    ('0xD199', 'Camera Temperature', 'Yes', 'No', 'Hex', 'iMotionDid', '', 2, '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-832', '2A0C bytes 8-9 custom encoding'),
    ('0xD19A', 'AVM Software Version', 'Yes', 'No', 'ASCII', 'VersionDid', 'Z030v1', 8, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-817', 'right-aligned 0x20'),
    ('0xD201', 'EDR FCW Latest', 'Yes', 'No', 'Hex', 'NvmDid', '', 42, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-107', 'NVM Z045'),
    ('0xD202', 'EDR FCW Oldest', 'Yes', 'No', 'Hex', 'NvmDid', '', 42, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-108', 'NVM Z046'),
    ('0xD203', 'EDR JERK Latest', 'Yes', 'No', 'Hex', 'NvmDid', '', 42, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-109', 'NVM Z047'),
    ('0xD204', 'EDR JERK Oldest', 'Yes', 'No', 'Hex', 'NvmDid', '', 42, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-110', 'NVM Z048'),
    ('0xD205', 'EDR EBA Latest', 'Yes', 'No', 'Hex', 'NvmDid', '', 42, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-111', 'NVM Z049'),
    ('0xD206', 'EDR EBA Oldest', 'Yes', 'No', 'Hex', 'NvmDid', '', 42, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-112', 'NVM Z050'),
    ('0xD207', 'EDR AEB Latest', 'Yes', 'No', 'Hex', 'NvmDid', '', 42, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-113', 'NVM Z051'),
    ('0xD208', 'EDR AEB Oldest', 'Yes', 'No', 'Hex', 'NvmDid', '', 42, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-115', 'NVM Z052'),
    ('0xF010', 'Function Configuration', 'Yes', 'Yes', 'Hex', 'NvmDid', '0xFF', 1, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:Yes', '22:Yes 2E:No', '22:Yes 2E:Yes', '22:No 2E:No', '22:Yes 2E:Yes', 'CMCRXJ6B-57', 'NVM Z001'),
    ('0xF013', 'VIN1 Original', 'Yes', 'Yes', 'ASCII', 'NvmDid', '全0x00', 17, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:Yes', '22:Yes 2E:No', '22:Yes 2E:Yes', '22:No 2E:No', '22:Yes 2E:Yes', 'CMCRXJ6B-821', 'NVM Z043'),
    ('0xF014', 'VIN2 Current', 'Yes', 'Yes', 'ASCII', 'NvmDid', '全0x00', 17, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:Yes', '22:Yes 2E:No', '22:Yes 2E:Yes', '22:No 2E:No', '22:Yes 2E:Yes', 'CMCRXJ6B-822', 'NVM Z044'),
    ('0xF016', 'ECU CAN Communication Array Version Number', 'Yes', 'No', 'ASCII', 'VersionDid', '_-260518', 5, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-44', 'ASCII "-" + BCD 260518 (JIRA 原文 ASCII and BCD)'),
    ('0xF017', 'Network Management Version', 'Yes', 'No', 'ASCII', 'VersionDid', '__', 2, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-58', 'right-padded 0x20; 不支持 NM, 默认 0x5F 0x5F'),
    ('0xF018', 'Diagnostic Protocol Version', 'Yes', 'No', 'ASCII', 'VersionDid', '_D', 2, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-819', 'right-padded 0x20'),
    ('0xF019', 'CAN Communication Requirement Specification Version', 'Yes', 'No', 'ASCII', 'VersionDid', '_H', 2, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-820', 'right-padded 0x20'),
    ('0xF15A', 'Fingerprint', 'Yes', 'Yes', 'BCD', 'NvmDid', '全0x00', 9, '22:Yes 2E:No', '22:Yes 2E:Yes', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:Yes', '22:Yes 2E:No', 'CMCRXJ6B-97', 'NVM Z004; $2E in programming session (JIRA 原文 HEX and BCD)'),
    ('0xF15B', 'Fingerprint And Programming Date', 'Yes', 'No', 'BCD', 'NvmDid', '全0x00', 10, '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-823', 'reads Z004 (9B), 10th byte 0x00 (JIRA 原文 HEX and BCD)'),
    ('0xF17F', 'ECU Hardware Version', 'Yes', 'No', 'ASCII', 'DynamicDid', '', 17, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-95', 'hw_read_imo_version_u8'),
    ('0xF186', 'Active Diagnostic Session', 'Yes', 'No', 'Hex', 'DynamicDid', 'N.A', 1, '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-49', 'Dcm_GetSesCtrlType'),
    ('0xF187', 'VW Spare Part Number', 'Yes', 'No', 'ASCII', 'VersionDid', 'MN215042', 12, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-45', 'right-aligned 0x20'),
    ('0xF18A', 'System Supplier ECU Software Number', 'Yes', 'No', 'ASCII', 'VersionDid', 'IMOTIONJ6B', 10, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-47', 'exact 10B'),
    ('0xF18B', 'ECU Manufacturing Date', 'Yes', 'Yes', 'BCD', 'NvmDid', '全0x00', 4, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:Yes', '22:Yes 2E:No', '22:Yes 2E:Yes', '22:No 2E:No', '22:Yes 2E:Yes', 'CMCRXJ6B-46', 'NVM Z039'),
    ('0xF18C', 'ECU Serial Number', 'Yes', 'Yes', 'ASCII', 'NvmDid', '全0x00', 16, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:Yes', '22:Yes 2E:No', '22:Yes 2E:Yes', '22:No 2E:No', '22:Yes 2E:Yes', 'CMCRXJ6B-48', 'NVM Z002'),
    ('0xF193', 'System Supplier ECU Hardware Version Number', 'Yes', 'No', 'ASCII', 'VersionDid', 'HWC.0.00', 9, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-50', 'JIRA 初版默认值 HWC.1.00; 实现当前 HWC.0.00'),
    ('0xF195', 'System Supplier ECU Software Version Number', 'Yes', 'No', 'ASCII', 'VersionDid', 'SW3.0.00', 9, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-51', 'JIRA 初版默认值 SW1.0.00; 实现当前 SW3.0.00'),
    ('0xF197', 'VW System Name', 'Yes', 'No', 'ASCII', 'VersionDid', 'J6BIFC', 10, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', 'CMCRXJ6B-54', 'right-padded 0x20'),
    ('0xF289', 'ECU Build Date UTC+8', 'Yes', 'No', 'ASCII', 'DynamicDid', '', 32, '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:Yes 2E:No', '22:No 2E:No', '22:Yes 2E:No', '—', 'DIA_ZX_VERSION_BUILD_DATE_UTC8; 实现内部 DID, JIRA 需求树未覆盖'),
]
ws = wb['DID List']
clear_from(ws, 3)
for i, row in enumerate(D):
    r = 3 + i
    for cidx, v in enumerate(row, 1):
        if v != '':
            ws.cell(row=r, column=cidx).value = v

ws.data_validations = DataValidationList()
for formula, cells in [
    ('"Yes,No"', 'C3:D60'), ('"Hex,ASCII,BCD"', 'E3:E60'),
    ('"NvmDid,VersionDid,DynamicDid,iMotionDid"', 'F3:F60'),
    ('"22:Yes 2E:No,22:Yes 2E:Yes,22:No 2E:No,22:No 2E:Yes"', 'I3:O60'),
]:
    dv = DataValidation(type='list', formula1=formula, allow_blank=True, errorStyle='warning')
    ws.add_data_validation(dv)
    dv.add(cells)
print('DID List: %d rows' % len(D))

# ============================== RID List ==============================
# 依据 JIRA CMCRXJ6B-829/59/60/61/824/825 + 1418;
# 列: rid, name, ctrl, req_desc, req_size, resp_desc, resp_size, D, P, E, Locked, App(L1), Boot(L3), iMotion, jira, remark
STATUS = '1Byte(RoutineStatusRecord): 0x01 Running / 0x02 Finished OK / 0x03 Finished Error'
OKBAD = '1Byte(RoutineStatusRecord): 0x00 Correct / 0x01 Incorrect'
R = [
    ('0xF001', 'Check Memory', '0x01（StartRoutine）', '4Byte: 0x00000000-0xFFFFFFFF', 4, OKBAD, 1,
     'N', 'Y', 'N', 'N', 'N', 'Y', '', 'CMCRXJ6B-829', ''),
    ('0xF002', 'Check Program Validation', '0x01（StartRoutine）', '/', 0, OKBAD, 1,
     'N', 'N', 'Y', 'Y', 'Y', 'Y', '', 'CMCRXJ6B-59', 'NRC22: ECU 电压不在 9~16V 内 or 车速大于 5km/h'),
    ('0xFE00', 'After Sales Calibration', '0x01（StartRoutine）', '/', 0, '/', 0,
     'N', 'N', 'Y', 'N', 'Y', 'N', '', 'CMCRXJ6B-825', ''),
    ('0xFE00', 'After Sales Calibration', '0x02（StopRoutine）', '/', 0, '/', 0,
     'N', 'N', 'Y', 'N', 'Y', 'N', '', 'CMCRXJ6B-825', ''),
    ('0xFE00', 'After Sales Calibration', '0x03（RequestRoutineResults）', '/', 0, STATUS, 1,
     'N', 'N', 'Y', 'N', 'Y', 'N', '', 'CMCRXJ6B-825', ''),
    ('0xFE01', 'EOL Calibration', '0x01（StartRoutine）', '/', 0, '/', 0,
     'N', 'N', 'Y', 'N', 'Y', 'N', '', 'CMCRXJ6B-824', ''),
    ('0xFE01', 'EOL Calibration', '0x02（StopRoutine）', '/', 0, '/', 0,
     'N', 'N', 'Y', 'N', 'Y', 'N', '', 'CMCRXJ6B-824', ''),
    ('0xFE01', 'EOL Calibration', '0x03（RequestRoutineResults）', '/', 0, STATUS, 1,
     'N', 'N', 'Y', 'N', 'Y', 'N', '', 'CMCRXJ6B-824', ''),
    ('0xFF00', 'Erase Memory', '0x01（StartRoutine）', '0x44 + 4B Memory Address + 4B Length (9B)', 9, OKBAD, 1,
     'N', 'Y', 'N', 'N', 'N', 'Y', '', 'CMCRXJ6B-60', ''),
    ('0xFF01', 'Check Programming Dependencies', '0x01（StartRoutine）', '/', 0, OKBAD, 1,
     'N', 'Y', 'N', 'N', 'N', 'Y', '', 'CMCRXJ6B-61', ''),
    ('0x2A81', 'Dem Debug Event', '0x01（StartRoutine）', '3B: Event ID (2B) + Event Status (1B)', 3, '/', 0,
     'N', 'N', 'Y', 'N', 'N', 'N', 'Y', 'CMCRXJ6B-1418', 'NRC33 需 Imotion 解锁(Level49); NRC22 需 DemDebugMode=0x01; 长度!=6B 返回 NRC13'),
]
ws = wb['RID List']
clear_from(ws, 3)
for i, row in enumerate(R):
    r = 3 + i
    for cidx, v in enumerate(row, 1):
        if v != '':
            ws.cell(row=r, column=cidx).value = v
ws.data_validations = DataValidationList()
dv = DataValidation(type='list', formula1='"Y,N"', allow_blank=True, errorStyle='warning')
ws.add_data_validation(dv)
dv.add('H3:N40')
print('RID List: %d rows' % len(R))

# ============================== NVM List ==============================
# (index, name, length, readall, writeall, priority, user, init, type, did, remark)
N = [
    (1, 'Pdm_Z016_ManufactoryMode', 1, 'N', 'N', '', 'Dcm', 'FF', 'iPdm_ReadWriteImmediately', '0x0110', '工厂模式; init FF'),
    (2, 'Pdm_Z001_FunctionConfiguration', 1, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteImmediately', '0xF010', '功能配置'),
    (3, 'Pdm_Z002_ECUSerialNumber', 16, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteImmediately', '0xF18C', 'ECU 序列号'),
    (4, 'Pdm_Z004_FingerPrint', 9, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteImmediately', '0xF15A', '编程指纹'),
    (5, 'Pdm_Z004_FingerPrint', 9, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteImmediately', '0xF15B', 'F15B 读 Z004 9B, DID 长度 10B (第 10 字节 0x00)'),
    (6, 'Pdm_Z039_ECUManufacturingDate', 4, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteImmediately', '0xF18B', 'ECU 生产日期'),
    (7, 'Pdm_Z040_AfterSalesCalibrationResult', 7, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteImmediately', '0xD113', '售后标定结果'),
    (8, 'Pdm_Z041_CalibrationStatus', 1, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteImmediately', '0xD117', '标定状态'),
    (9, 'Pdm_Z042_EOLCalibrationResult', 7, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteImmediately', '0xD124', 'EOL 标定结果'),
    (10, 'Pdm_Z043_VIN1Original', 17, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteImmediately', '0xF013', '原始 VIN'),
    (11, 'Pdm_Z044_VIN2Current', 17, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteImmediately', '0xF014', '当前 VIN'),
    (12, 'Pdm_Z045_EdrFcwLatest', 42, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteNormal', '0xD201', 'EDR FCW 最新'),
    (13, 'Pdm_Z046_EdrFcwOldest', 42, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteNormal', '0xD202', 'EDR FCW 最旧'),
    (14, 'Pdm_Z047_EdrJerkLatest', 42, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteNormal', '0xD203', 'EDR JERK 最新'),
    (15, 'Pdm_Z048_EdrJerkOldest', 42, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteNormal', '0xD204', 'EDR JERK 最旧'),
    (16, 'Pdm_Z049_EdrEbaLatest', 42, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteNormal', '0xD205', 'EDR EBA 最新'),
    (17, 'Pdm_Z050_EdrEbaOldest', 42, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteNormal', '0xD206', 'EDR EBA 最旧'),
    (18, 'Pdm_Z051_EdrAebLatest', 42, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteNormal', '0xD207', 'EDR AEB 最新'),
    (19, 'Pdm_Z052_EdrAebOldest', 42, 'N', 'N', '', 'Dcm', '', 'iPdm_ReadWriteNormal', '0xD208', 'EDR AEB 最旧'),
]
ws = wb['NVM List']
clear_from(ws, 3)
for i, row in enumerate(N):
    r = 3 + i
    for cidx, v in enumerate(row, 1):
        if v != '':
            ws.cell(row=r, column=cidx).value = v
print('NVM List: %d rows' % len(N))

# 模板中 Service List / RID List 下拉范围扩展
ws = wb['Service List']
ws.data_validations = DataValidationList()
for formula, cells in [('"Y,N"', 'G3:G40'), ('"Y,N"', 'H3:H40'),
                       ('"P,F,P/F"', 'I3:I40'), ('"Y,N"', 'J3:P40')]:
    dv = DataValidation(type='list', formula1=formula, allow_blank=True, errorStyle='warning')
    ws.add_data_validation(dv)
    dv.add(cells)

wb.save(OUT)
print('saved:', OUT)
