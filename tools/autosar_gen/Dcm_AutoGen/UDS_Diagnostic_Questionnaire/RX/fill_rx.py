# -*- coding: utf-8 -*-
"""根据 RX (J6B) 当前实现填充 RX/UDS_Diagnostic_Questionnaire_RX.xlsx 的全部 sheet。

数据来源 (develop HEAD 2026-12-02):
- J6B_Dcm_EcucValues.arxml      Service List 会话 / DcmDspSecurity / DcmDspSession
- J6B_CanTp_EcucValues.arxml    CanTp 参数 (arxml 单位秒, 问卷按 ms)
- ov_dia_did_lookup_table.cpp   46 个 DID 的长度 / 读写 handler / 会话 / 安全枚举
- ov_dia_0x31_routine ...cpp    7 个 RID 的 control / 请求响应长度 / NRC
- RX_NVM_List.xlsx              NVM block 名称 / 长度 / 初值 / 绑定 DID
- version_did JSON (C088)       VersionDid 默认值

约定:
- 权限列 "22:Yes 2E:No"; 会话 D/P/E, 安全 L(App 等级1)/A/B(等级9)/IM(等级49)
- RX Dcm 未配置任何安全引用 -> Service List 全部 Locked=Y, 生成时抑制安全引用
- $2E 写会话只有 PROGRAMMING (F15A) / EXTENDED (其余)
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
# (sid, name, sub_hex, sub_name, callback, nrc, nrc22, sprmib, addr, D, P, E)
S = [
    ('0x10', 'SessionControl', '0x01', 'Default Session', '', '12>13>22>7E', 'N', 'Y', 'P/F', 'Y', 'Y', 'Y'),
    ('0x10', 'SessionControl', '0x02', 'Programming Session', '', '12>13>22>7E', 'Y', 'Y', 'P/F', 'N', 'Y', 'Y'),
    ('0x10', 'SessionControl', '0x03', 'Extended Diagnostic Session', '', '12>13>22>7E', 'N', 'Y', 'P/F', 'Y', 'N', 'Y'),
    ('0x11', 'EcuReset', '0x01', 'ECU Hard Reset', 'idia_ecu_reset', '12>13>22', 'Y', 'Y', 'P/F', 'Y', 'Y', 'Y'),
    ('0x11', 'EcuReset', '0x02', 'ECU KeyOffOn Reset', 'idia_ecu_reset', '12>13>22', 'Y', 'Y', 'P/F', 'N', 'N', 'N'),
    ('0x11', 'EcuReset', '0x03', 'ECU Soft Reset', 'idia_ecu_reset', '12>13>22', 'Y', 'Y', 'P/F', 'Y', 'Y', 'Y'),
    ('0x14', 'ClearDiagnosticInformation', '/', '/', '', '13>22>31>72', 'N', 'N', 'P/F', 'Y', 'N', 'Y'),
    ('0x19', 'ReadDtcInformation', '0x01', 'ReportNumberOfDTCByStatusMask', '', '12>13>31', 'N', 'N', 'P/F', 'Y', 'N', 'Y'),
    ('0x19', 'ReadDtcInformation', '0x02', 'ReportDTCByStatusMask', '', '12>13>31', 'N', 'N', 'P/F', 'Y', 'N', 'Y'),
    ('0x19', 'ReadDtcInformation', '0x04', 'ReportDTCSnapshotRecordByDTCNumber', '', '12>13>31', 'N', 'N', 'P/F', 'Y', 'N', 'Y'),
    ('0x19', 'ReadDtcInformation', '0x06', 'ReportDTCExtendedDataRecordByDTCNumber', '', '12>13>31', 'N', 'N', 'P/F', 'Y', 'N', 'Y'),
    ('0x19', 'ReadDtcInformation', '0x0A', 'ReportSupportedDTC', '', '12>13>31', 'N', 'N', 'P/F', 'Y', 'N', 'Y'),
    ('0x22', 'ReadDataByIdentifier', '/', '/', 'idia_read_data_by_identifier', '13>14>22>31>33', 'N', 'N', 'P/F', 'Y', 'Y', 'Y'),
    ('0x27', 'SecurityAccess', '0x01', 'Application Seed', '', '12>13>22>24>35>36>37', 'Y', 'N', 'P', 'N', 'N', 'Y'),
    ('0x27', 'SecurityAccess', '0x02', 'Application Key', '', '12>13>22>24>35>36>37', 'Y', 'N', 'P', 'N', 'N', 'Y'),
    ('0x27', 'SecurityAccess', '0x11', 'Bootloader Seed', '', '12>13>22>24>35>36>37', 'N', 'N', 'P', 'N', 'Y', 'N'),
    ('0x27', 'SecurityAccess', '0x12', 'Bootloader Key', '', '12>13>22>24>35>36>37', 'N', 'N', 'P', 'N', 'Y', 'N'),
    ('0x27', 'SecurityAccess', '0x61', 'Development Seed', '', '12>13>22>24>35>36>37', 'N', 'N', 'P', 'N', 'N', 'Y'),
    ('0x27', 'SecurityAccess', '0x62', 'Development Key', '', '12>13>22>24>35>36>37', 'N', 'N', 'P', 'N', 'N', 'Y'),
    ('0x28', 'CommunicationControl', '0x00', 'EnableRxAndTx', '', '12>13>22>31', 'Y', 'Y', 'P/F', 'N', 'Y', 'Y'),
    ('0x28', 'CommunicationControl', '0x03', 'DisableRxAndTx', '', '12>13>22>31', 'Y', 'Y', 'P/F', 'N', 'Y', 'Y'),
    ('0x2E', 'WriteDataByIdentifier', '/', '/', 'idia_write_data_by_identifier', '13>22>31>33>72', 'Y', 'N', 'P', 'N', 'Y', 'Y'),
    ('0x31', 'RoutineControl', '/', '/', 'idia_routine_control', '12>13>22>24>31>33>72', 'N', 'N', 'P', 'N', 'Y', 'Y'),
    ('0x3E', 'TesterPresent', '0x00', 'TesterPresent', '', '12>13', 'N', 'Y', 'P/F', 'N', 'N', 'N'),
    ('0x85', 'ControlDtcSetting', '0x01', 'DTCLoggingOn', '', '12>13>22>31', 'Y', 'Y', 'P/F', 'N', 'N', 'Y'),
    ('0x85', 'ControlDtcSetting', '0x02', 'DTCLoggingOff', '', '12>13>22>31', 'Y', 'Y', 'P/F', 'N', 'N', 'Y'),
]
REMARKS_SERVICE = {
    ('0x11', '0x02'): '当前 arxml 无会话引用 (子服务禁用)',
    ('0x3E', '0x00'): '当前 arxml 无会话引用',
    ('0x27', '0x01'): 'App 安全等级 1',
    ('0x27', '0x02'): 'App 安全等级 1',
    ('0x27', '0x11'): 'Boot 安全等级 9',
    ('0x27', '0x12'): 'Boot 安全等级 9',
    ('0x27', '0x61'): 'Develop 安全等级 49',
    ('0x27', '0x62'): 'Develop 安全等级 49',
}
ws = wb['Service List']
clear_from(ws, 3)
for i, row in enumerate(S):
    r = 3 + i
    vals = list(row) + ['N', 'N', 'N', 'N', '', REMARKS_SERVICE.get((row[0], row[2]), '')]
    for cidx, v in enumerate(vals, 1):
        if v != '':
            ws.cell(row=r, column=cidx).value = v
print('Service List: %d rows' % len(S))

# ============================== DID List ==============================
# (did, name, type, source, default, length, read_sess, write_sess, read_sec, write_sec, remark)
# sess: D/P/E ; sec: L(locked)/A(app)/B(boot)/IM(iMotion)
D = [
    ('0x0110', 'Manufactory Mode', 'Hex', 'NvmDid', '', 1, 'DE', 'E', 'L A IM', 'A', 'NVM Z016_ManufactoryMode'),
    ('0x2A0B', 'Internal Voltage', 'Hex', 'iMotionDid', '', 50, 'DE', '', 'L A IM', '', 'Diag_Get_Voltage'),
    ('0x2A0C', 'Internal Temperature', 'Hex', 'iMotionDid', '', 30, 'DE', '', 'L A IM', '', 'Diag_Get_Temperature + camera temp'),
    ('0x2A0D', 'Dem Internal Event Active Status', 'Hex', 'iMotionDid', '', 225, 'DE', '', 'L A IM', '', 'Evm_GetInternalEventActiveStatus'),
    ('0x2A0E', 'Dem Internal Event Operation Cycle Active Status', 'Hex', 'iMotionDid', '', 225, 'DE', '', 'L A IM', '', 'Evm_GetInternalEventOpActiveStatus'),
    ('0x2A0F', 'Dem Internal Event History Status', 'Hex', 'iMotionDid', '', 225, 'DE', '', 'L A IM', '', 'Evm_GetInternalEventHistoryStatus'),
    ('0x2A1D', 'FIM Status', 'Hex', 'iMotionDid', '', 25, 'DE', '', 'L A IM', '', 'CFimManager::getFimidStatus'),
    ('0x2A80', 'Dem Debug Mode', 'Hex', 'DynamicDid', '', 1, 'E', 'E', 'IM', 'IM', 'g_demDebugMode_u8'),
    ('0x2A82', 'Dem Enable Condition Status', 'Hex', 'DynamicDid', '', 32, 'E', 'E', 'IM', 'IM', 'Dem_GetEnableCondition'),
    ('0xD101', 'ECU Ambient Temperature', 'Hex', 'iMotionDid', '', 2, 'DE', '', 'L A IM', '', '2A0C bytes 0-1, signed 0.01C'),
    ('0xD102', 'J6B Internal Temperature', 'Hex', 'iMotionDid', '', 2, 'DE', '', 'L A IM', '', 'max(J6B TS1/MCU TS1/TS2)'),
    ('0xD107', 'SOC Software Version', 'ASCII', 'VersionDid', 'V1.0.0', 8, 'DE', '', 'L A IM', '', 'right-aligned 0x20'),
    ('0xD113', 'After-sales Calibration Result', 'Hex', 'NvmDid', '', 7, 'DE', '', 'L A IM', '', 'NVM Z040'),
    ('0xD117', 'Calibration Status', 'Hex', 'NvmDid', '', 1, 'DE', '', 'L A IM', '', 'NVM Z041'),
    ('0xD118', 'After-sales Calibration AVM Progress', 'Hex', 'iMotionDid', '', 1, 'DE', '', 'L A IM', '', 'CalibrationSchmPrograss 0-100'),
    ('0xD119', 'KL30 Power Voltage', 'Hex', 'iMotionDid', '', 1, 'DE', '', 'L A IM', '', '0.1V/LSB, saturate 25.5V'),
    ('0xD124', 'EOL Calibration Result', 'Hex', 'NvmDid', '', 7, 'DE', '', 'L A IM', '', 'NVM Z042'),
    ('0xD199', 'Camera Temperature', 'Hex', 'iMotionDid', '', 2, 'DE', '', 'L A IM', '', '2A0C bytes 8-9 custom encoding'),
    ('0xD19A', 'AVM Software Version', 'ASCII', 'VersionDid', 'Z030v1', 8, 'DE', '', 'L A IM', '', 'right-aligned 0x20'),
    ('0xD201', 'EDR FCW Latest', 'Hex', 'NvmDid', '', 42, 'DE', '', 'L A IM', '', 'NVM Z045'),
    ('0xD202', 'EDR FCW Oldest', 'Hex', 'NvmDid', '', 42, 'DE', '', 'L A IM', '', 'NVM Z046'),
    ('0xD203', 'EDR JERK Latest', 'Hex', 'NvmDid', '', 42, 'DE', '', 'L A IM', '', 'NVM Z047'),
    ('0xD204', 'EDR JERK Oldest', 'Hex', 'NvmDid', '', 42, 'DE', '', 'L A IM', '', 'NVM Z048'),
    ('0xD205', 'EDR EBA Latest', 'Hex', 'NvmDid', '', 42, 'DE', '', 'L A IM', '', 'NVM Z049'),
    ('0xD206', 'EDR EBA Oldest', 'Hex', 'NvmDid', '', 42, 'DE', '', 'L A IM', '', 'NVM Z050'),
    ('0xD207', 'EDR AEB Latest', 'Hex', 'NvmDid', '', 42, 'DE', '', 'L A IM', '', 'NVM Z051'),
    ('0xD208', 'EDR AEB Oldest', 'Hex', 'NvmDid', '', 42, 'DE', '', 'L A IM', '', 'NVM Z052'),
    ('0xF010', 'Function Configuration', 'Hex', 'NvmDid', '', 1, 'DE', 'E', 'L A IM', 'A', 'NVM Z001'),
    ('0xF013', 'VIN1 Original', 'ASCII', 'NvmDid', '', 17, 'DE', 'E', 'L A IM', 'A', 'NVM Z043'),
    ('0xF014', 'VIN2 Current', 'ASCII', 'NvmDid', '', 17, 'DE', 'E', 'L A IM', 'A', 'NVM Z044'),
    ('0xF016', 'ECU CAN Communication Array Version Number', 'BCD', 'VersionDid', '0x5Fu, 0x2Du, 0x26u, 0x05u, 0x18u', 5, 'DE', '', 'L A IM', '', 'ASCII "-" + BCD 2026-05-18'),
    ('0xF017', 'Network Management Version', 'ASCII', 'VersionDid', '__', 2, 'DE', '', 'L A IM', '', 'right-padded 0x20'),
    ('0xF018', 'Diagnostic Protocol Version', 'ASCII', 'VersionDid', '_D', 2, 'DE', '', 'L A IM', '', 'right-padded 0x20'),
    ('0xF019', 'CAN Communication Requirement Specification Version', 'ASCII', 'VersionDid', '_H', 2, 'DE', '', 'L A IM', '', 'right-padded 0x20'),
    ('0xF15A', 'Fingerprint', 'BCD', 'NvmDid', '', 9, 'DPE', 'P', 'L A B IM', 'B', 'NVM Z004; $2E in programming session'),
    ('0xF15B', 'Fingerprint And Programming Date', 'BCD', 'NvmDid', '', 10, 'DPE', '', 'L A B IM', '', 'reads Z004 (9B), 10th byte 0x00'),
    ('0xF17F', 'ECU Hardware Version', 'ASCII', 'DynamicDid', '', 17, 'DE', '', 'L A IM', '', 'hw_read_imo_version_u8'),
    ('0xF186', 'Active Diagnostic Session', 'Hex', 'DynamicDid', '', 1, 'DE', '', 'L A IM', '', 'Dcm_GetSesCtrlType'),
    ('0xF187', 'VW Spare Part Number', 'ASCII', 'VersionDid', 'MN215042', 12, 'DE', '', 'L A IM', '', 'right-aligned 0x20'),
    ('0xF18A', 'System Supplier ECU Software Number', 'ASCII', 'VersionDid', 'IMOTIONJ6B', 10, 'DE', '', 'L A IM', '', 'exact 10B'),
    ('0xF18B', 'ECU Manufacturing Date', 'BCD', 'NvmDid', '', 4, 'DE', 'E', 'L A IM', 'A', 'NVM Z039'),
    ('0xF18C', 'ECU Serial Number', 'ASCII', 'NvmDid', '', 16, 'DE', 'E', 'L A IM', 'A', 'NVM Z002'),
    ('0xF193', 'System Supplier ECU Hardware Version Number', 'ASCII', 'VersionDid', 'HWC.0.00', 9, 'DE', '', 'L A IM', '', 'right-aligned 0x20'),
    ('0xF195', 'System Supplier ECU Software Version Number', 'ASCII', 'VersionDid', 'SW3.0.00', 9, 'DE', '', 'L A IM', '', 'right-aligned 0x20'),
    ('0xF197', 'VW System Name', 'ASCII', 'VersionDid', 'J6BIFC', 10, 'DE', '', 'L A IM', '', 'right-padded 0x20'),
    ('0xF289', 'ECU Build Date UTC+8', 'ASCII', 'DynamicDid', '', 32, 'DE', '', 'L A IM', '', 'DIA_ZX_VERSION_BUILD_DATE_UTC8'),
]


def perm(read_sess, write_sess, token):
    return '22:%s 2E:%s' % ('Yes' if token in read_sess else 'No',
                            'Yes' if token in write_sess else 'No')


ws = wb['DID List']
clear_from(ws, 3)
for i, row in enumerate(D):
    (did, name, dtype, source, default, length,
     rs, wsess, rsec, wsec, remark) = row
    cells = [
        did, name,
        'Yes' if (rs or rsec) else 'No',
        'Yes' if (wsess or wsec) else 'No',
        dtype, source, default, length,
        perm(rs, wsess, 'D'), perm(rs, wsess, 'P'), perm(rs, wsess, 'E'),
        perm(rsec, wsec, 'L'), perm(rsec, wsec, 'A'),
        perm(rsec, wsec, 'B'), perm(rsec, wsec, 'IM'),
        '', remark,
    ]
    r = 3 + i
    for cidx, v in enumerate(cells, 1):
        if v != '':
            ws.cell(row=r, column=cidx).value = v

# 扩展下拉范围并补充 iMotionDid
ws.data_validations = DataValidationList()
for formula, cells in [
    ('"Yes,No"', 'C3:D60'), ('"Hex,ASCII,BCD"', 'E3:E60'),
    ('"NvmDid,VersionDid,DynamicDid,iMotionDid"', 'F3:F60'),
    ('"22:Yes 2E:No,22:Yes 2E:Yes,22:No 2E:No,22:No 2E:Yes"', 'I3:K60'),
    ('"22:Yes 2E:No,22:Yes 2E:Yes,22:No 2E:No,22:No 2E:Yes"', 'L3:O60'),
]:
    dv = DataValidation(type='list', formula1=formula, allow_blank=True, errorStyle='warning')
    ws.add_data_validation(dv)
    dv.add(cells)
print('DID List: %d rows' % len(D))

# ============================== RID List ==============================
# (rid, name, ctrl, req_desc, req_size, resp_desc, resp_size, D, P, E, locked, app, boot, imotion, remark)
R = [
    ('0xF001', 'Check Memory', '0x01（StartRoutine）',
     '4B: Memory Address + Length (0x00000000-0xFFFFFFFF)', 4,
     'RoutineStatusRecord: 0x00 Correct / 0x01 Incorrect', 1,
     'N', 'Y', 'Y', 'N', 'N', 'N', 'N', ''),
    ('0xF002', 'Check Program Validation', '0x01（StartRoutine）',
     '/', 0, 'RoutineStatusRecord: 0x00 Correct / 0x01 Incorrect', 1,
     'N', 'Y', 'Y', 'N', 'N', 'N', 'N', ''),
    ('0xFE00', 'After Sales Calibration', '0x01（StartRoutine）',
     '/', 0, 'RoutineStatusRecord: 0x00 Running / 0x01 Success / 0x02 Failure', 1,
     'N', 'N', 'Y', 'N', 'Y', 'N', 'N', 'NRC33 requires App security Level 1'),
    ('0xFE00', 'After Sales Calibration', '0x03（RequestRoutineResults）',
     '/', 0, 'RoutineStatusRecord: 0x00 Running / 0x01 Success / 0x02 Failure', 1,
     'N', 'N', 'Y', 'N', 'Y', 'N', 'N', ''),
    ('0xFE01', 'EOL Calibration', '0x01（StartRoutine）',
     '/', 0, '/ (no status byte)', 0,
     'N', 'N', 'Y', 'N', 'Y', 'N', 'N', 'NRC22 pre-condition check; NRC33 requires App Level 1'),
    ('0xFE01', 'EOL Calibration', '0x03（RequestRoutineResults）',
     '/', 0, 'RoutineStatusRecord: 0x00 Running / 0x01 Success / 0x02 Failure', 1,
     'N', 'N', 'Y', 'N', 'Y', 'N', 'N', ''),
    ('0xFF00', 'Erase Memory', '0x01（StartRoutine）',
     '8B: 0x44 + 4B Memory Address + 4B Length', 8,
     'RoutineStatusRecord: 0x00 Correct / 0x01 Incorrect', 1,
     'N', 'Y', 'Y', 'N', 'N', 'N', 'N', ''),
    ('0xFF01', 'Check Programming Dependencies', '0x01（StartRoutine）',
     '/', 0, 'RoutineStatusRecord: 0x00 Correct / 0x01 Incorrect', 1,
     'N', 'Y', 'Y', 'N', 'N', 'N', 'N', ''),
    ('0x2A81', 'Dem Debug Event', '0x01（StartRoutine）',
     '3B: Event ID (2B) + Event Status (1B)', 3,
     '/', 0,
     'N', 'N', 'Y', 'N', 'N', 'N', 'Y',
     'NRC33 requires iMotion security Level 49; NRC22 requires DemDebugMode=0x01'),
]
ws = wb['RID List']
clear_from(ws, 3)
for i, row in enumerate(R):
    r = 3 + i
    vals = list(row[:14]) + ['', row[14]]
    for cidx, v in enumerate(vals, 1):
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
