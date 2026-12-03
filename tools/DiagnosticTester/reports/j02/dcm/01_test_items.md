# J02 诊断测试项目清单（阶段 1 · 按 UDS 服务与 ISO 14229-1 顺序）

- **诊断问卷**：`UDS_Diagnostic_Questionnaire_J02.xlsx`（版本 `V1.9`，日期 `2026-12-03`）
- **生成时间**：2026-12-03 17:05:36
- **项目统计**：共 **165** 项（默认启用 **144** 项，默认跳过 **21** 项）

> 每个服务单表展示，行顺序：**① NRC（按该服务在 ISO 14229-1 中的独立判定顺序，严格单一期望 NRC）→ ② 功能寻址 → ③ 抑制肯定响应 → ④ 正向 → ⑤ 时序与持久性**。
> 执行说明：复位/持久性/编程会话项在展示时归属各自服务，但台架执行时通过 `exec_order` 自动排在末尾，不干扰前序服务。

## 按服务汇总

| UDS 服务 | 总计 | NRC | 功能寻址 | 抑制肯定响应 | 正向 | 时序/持久性 | 启用 | 跳过 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 0x10 会话控制 (DiagnosticSessionControl) | 13 | 6 | 1 | 1 | 4 | 1 | 12 | 1 |
| 0x11 ECU 复位 (ECUReset) | 9 | 6 | 0 | 1 | 2 | 0 | 8 | 1 |
| 0x14 清除故障信息 (ClearDiagnosticInformation) | 7 | 5 | 1 | 0 | 1 | 0 | 5 | 2 |
| 0x19 读取故障信息 (ReadDTCInformation) | 7 | 4 | 0 | 0 | 3 | 0 | 7 | 0 |
| 0x22 按标识读数据 (ReadDataByIdentifier) | 52 | 7 | 0 | 0 | 45 | 0 | 49 | 3 |
| 0x27 安全访问 (SecurityAccess) | 11 | 9 | 0 | 0 | 2 | 0 | 9 | 2 |
| 0x28 通讯控制 (CommunicationControl) | 9 | 6 | 1 | 1 | 1 | 0 | 8 | 1 |
| 0x2E 按标识写数据 (WriteDataByIdentifier) | 21 | 9 | 0 | 0 | 11 | 1 | 19 | 2 |
| 0x31 例程控制 (RoutineControl) | 17 | 12 | 0 | 0 | 5 | 0 | 11 | 6 |
| 0x36/0x37/0x38 传输服务 (Transfer/FileTransfer) | 2 | 2 | 0 | 0 | 0 | 0 | 1 | 1 |
| 0x3E 在线保持 (TesterPresent) | 6 | 3 | 1 | 1 | 1 | 0 | 6 | 0 |
| 0x85 控制 DTC 设置 (ControlDTCSetting) | 9 | 6 | 1 | 1 | 1 | 0 | 7 | 2 |
| 通用负响应与功能寻址抑制 (General NRC & Functional) | 2 | 1 | 1 | 0 | 0 | 0 | 2 | 0 |

## 0x10 会话控制 (DiagnosticSessionControl)（13 项）

| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| TC-001 | NRC | ✅ | NRC 0x13（最小长度）：短包 10 -> 7F 10 13 | `0x10 NRC 13 (MinLen)` |  |
| TC-002 | NRC | ✅ | NRC 0x12：不支持的子功能 (10 7F -> 7F 10 12) | `0x10 NRC 12` |  |
| TC-003 | NRC | ✅ | NRC 0x12 优先级校验：10 7F 00（ISO 14229: 12 > 总长度 13 -> 7F 10 12） | `0x10 NRC 12>13` |  |
| TC-004 | NRC | ✅ | NRC 0x7E：默认会话禁止直接切编程会话 (10 02 -> 7F 10 7E) | `0x10 02 (Def=N)` |  |
| TC-005 | NRC | ✅ | NRC 0x13（总长度）：长包 10 01 00 -> 7F 10 13 | `0x10 NRC 13 (TotalLen)` |  |
| TC-006 | NRC | ⏭️ | NRC 0x22：车速超限 (50 km/h) 拒绝切编程会话 (10 02 -> 7F 10 22) | `0x10 NRC 22 (Speed > 3 km/h)` | J02 项目无车速 NRC 0x22 要求 |
| TC-007 | 功能寻址 | ✅ | 功能寻址 10 01 / 10 03 连通性 | `0x10 (P/F)` |  |
| TC-008 | 抑制肯定响应 | ✅ | SPRMIB 抑制肯定响应 (10 81 / 10 83 -> 无响应) | `0x10 (SPRMIB=Y)` |  |
| TC-009 | 正向 | ✅ | 默认会话切换 (10 01) 与 P2/P2* 参数回显 | `0x10 01 / DcmDspSession` |  |
| TC-010 | 正向 | ✅ | 扩展会话切换 (10 03) 与 P2/P2* 参数回显 | `0x10 03 / DcmDspSession` |  |
| TC-011 | 正向 | ✅ | 活动会话 DID 0xF186 一致性校验（默认=01，扩展=03） | `0x10 / DID 0xF186` |  |
| TC-012 | 正向 | ✅ | 扩展会话切编程会话 10 02 并切回默认会话（末尾执行） | `0x10 02 (Ext=Y)` |  |
| TC-013 | 时序与持久性 | ✅ | S3 会话超时校验（扩展+解锁后静默 5.5s 自动回默认会话并重新上锁） | `0x10 S3Server=5000ms` |  |

## 0x11 ECU 复位 (ECUReset)（9 项）

| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| TC-014 | NRC | ✅ | NRC 0x7F：默认会话禁止 0x11 复位 (11 01 -> 7F 11 7F) | `0x11 (Def=N)` |  |
| TC-015 | NRC | ✅ | NRC 0x13（最小长度）：短包 11 -> 7F 11 13 | `0x11 NRC 13 (MinLen)` |  |
| TC-016 | NRC | ✅ | NRC 0x12：不支持的子功能 (11 7F -> 7F 11 12) | `0x11 NRC 12` |  |
| TC-017 | NRC | ✅ | NRC 0x13（总长度）：长包 11 01 00 -> 7F 11 13 | `0x11 NRC 13 (TotalLen)` |  |
| TC-018 | NRC | ✅ | NRC 0x33：扩展会话未解锁禁止 0x11 复位 (11 01 -> 7F 11 33) | `0x11 (Locked=N)` |  |
| TC-019 | NRC | ⏭️ | NRC 0x22：车速超限 (50 km/h) 拒绝 ECU 复位 (11 01 -> 7F 11 22) | `0x11 NRC 22 (Speed > 3 km/h)` | J02 项目无车速 NRC 0x22 要求 |
| TC-020 | 抑制肯定响应 | ✅ | SPRMIB 抑制肯定响应 (11 81 无响应复位并恢复通讯，末尾执行) | `0x11 01 (SPRMIB=Y)` |  |
| TC-021 | 正向 | ✅ | 0x11 01 硬件复位执行与重启恢复通讯（末尾执行） | `0x11 01` |  |
| TC-022 | 正向 | ✅ | 0x11 02 KL15 复位执行与重启恢复通讯（末尾执行） | `0x11 02` |  |

## 0x14 清除故障信息 (ClearDiagnosticInformation)（7 项）

| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| TC-023 | NRC | ✅ | NRC 0x13（最小长度）：短包 14 FF -> 7F 14 13 | `0x14 NRC 13 (MinLen)` |  |
| TC-024 | NRC | ✅ | NRC 0x13（总长度）：长包 14 FF FF FF 00 00 (6B) -> 7F 14 13 | `0x14 NRC 13 (TotalLen)` |  |
| TC-025 | NRC | ✅ | NRC 0x31：不支持的 DTC 组号 (14 12 34 56 -> 7F 14 31) | `0x14 NRC 31` |  |
| TC-026 | NRC | ⏭️ | NRC 0x22：清故障前提条件不满足 | `0x14 NRC 22` | 需构造不允许清除 DTC 的外部车辆条件 |
| TC-027 | NRC | ⏭️ | NRC 0x72：清故障写 NVM 失败 (GeneralProgrammingFailure) | `0x14 NRC 72` | 需 NVM 硬件故障注入，常规台架不触发 |
| TC-028 | 功能寻址 | ✅ | 功能寻址清除诊断故障信息 (0x7DF 14 FF FF FF -> 54) | `0x14 (P/F)` |  |
| TC-029 | 正向 | ✅ | 物理寻址清除全部诊断故障信息 (14 FF FF FF -> 54) | `0x14` |  |

## 0x19 读取故障信息 (ReadDTCInformation)（7 项）

| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| TC-030 | NRC | ✅ | NRC 0x13（最小长度）：短包 19 -> 7F 19 13 | `0x19 NRC 13 (MinLen)` |  |
| TC-031 | NRC | ✅ | NRC 0x12：不支持的子功能 (19 7F -> 7F 19 12) | `0x19 NRC 12` |  |
| TC-032 | NRC | ✅ | NRC 0x13（总长度）：缺掩码 19 02 / 长包 19 02 09 00 -> 7F 19 13 | `0x19 NRC 13 (TotalLen)` |  |
| TC-033 | NRC | ✅ | NRC 0x31：查询不存在的 DTC 快照/扩展数据 (19 04/06 123456 FF -> 7F 19 31) | `0x19 04/06 NRC 31` |  |
| TC-034 | 正向 | ✅ | 0x19 01 读取当前故障数量 (19 01 FF -> 59 01) | `0x19 01` |  |
| TC-035 | 正向 | ✅ | 0x19 02 读取当前/历史 DTC 列表 (19 02 09，联动 dtc_map) | `0x19 02` |  |
| TC-036 | 正向 | ✅ | 0x19 0A 读取支持的所有 DTC 列表 (19 0A -> 59 0A) | `0x19 0A` |  |

## 0x22 按标识读数据 (ReadDataByIdentifier)（52 项）

| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| TC-037 | NRC | ✅ | NRC 0x13（最小长度）：短包 22 / 22 F1 -> 7F 22 13 | `0x22 NRC 13 (MinLen)` |  |
| TC-038 | NRC | ✅ | NRC 0x13（总长度）：单次请求超过 5 DID 上限（发 6 个 DID -> 7F 22 13） | `0x22 NRC 13 (TotalLen)` |  |
| TC-039 | NRC | ✅ | NRC 0x31：读取不存在的 DID (22 FF FE -> 7F 22 31) | `0x22 NRC 31` |  |
| TC-040 | NRC | ✅ | NRC 0x31：不可读 DID 0xF15A Fingerprint 读拒绝校验 (22 F15A -> 7F 22 31) | `DID 0xF15A (Support $22=No)` |  |
| TC-041 | NRC | ⏭️ | NRC 0x33：受安全保护 DID 在锁态读取拒绝 | `0x22 NRC 33` | 当前问卷可读 DID 在 Locked 态均开放读取，暂无锁态拒读 DID |
| TC-042 | NRC | ⏭️ | NRC 0x22：读 DID 前提条件不满足 | `0x22 NRC 22` | 需构造特定外部条件不满足场景 |
| TC-043 | NRC | ⏭️ | NRC 0x14：多 DID 拼接响应长度超限 (ResponseTooLong -> 7F 22 14) | `0x22 NRC 14` | 单次最多 5 DID × 最大 DID(225B+2B) = 1135B < 4094B TX 缓冲区，NRC 0x14 物理不可达 |
| TC-044 | 正向 | ✅ | 读 DID 0x2A0B Internal Voltage Cluster (50B, Hex) | `DID 0x2A0B (iMotionDid)` |  |
| TC-045 | 正向 | ✅ | 读 DID 0x2A0C Internal Temperature Cluster (30B, Hex) | `DID 0x2A0C (iMotionDid)` |  |
| TC-046 | 正向 | ✅ | 读 DID 0x2A0D Dem Event Current Status (225B, Hex) | `DID 0x2A0D (iMotionDid)` |  |
| TC-047 | 正向 | ✅ | 读 DID 0x2A0E Dem Event Current OperationCycle Status (225B, Hex) | `DID 0x2A0E (iMotionDid)` |  |
| TC-048 | 正向 | ✅ | 读 DID 0x2A0F Dem Event History Status (225B, Hex) | `DID 0x2A0F (iMotionDid)` |  |
| TC-049 | 正向 | ✅ | 读 DID 0x2A18 IMotion PCBA SN (12B, ASCII) | `DID 0x2A18 (NvmDid)` |  |
| TC-050 | 正向 | ✅ | 读 DID 0x2A1D FimFid Current Status (25B, Hex) | `DID 0x2A1D (iMotionDid)` |  |
| TC-051 | 正向 | ✅ | 读 DID 0xF289 Supplier Inner Software Version Number (32B, ASCII) | `DID 0xF289 (iMotionDid)` |  |
| TC-052 | 正向 | ✅ | 读 DID 0xF19E ECU Variant ID (26B, ASCII) | `DID 0xF19E (VersionDid)` |  |
| TC-053 | 正向 | ✅ | 读 DID 0xF1A2 ODX File Version (3B, ASCII) | `DID 0xF1A2 (VersionDid)` |  |
| TC-054 | 正向 | ✅ | 读 DID 0xF187 VW Spare Part Number (11B, ASCII) | `DID 0xF187 (VersionDid)` |  |
| TC-055 | 正向 | ✅ | 读 DID 0xF15B Fingerprint And Programming Date (10B, BCD) | `DID 0xF15B (NvmDid)` |  |
| TC-056 | 正向 | ✅ | 读 DID 0xF189 VW Application Software Version Number (4B, ASCII) | `DID 0xF189 (VersionDid)` |  |
| TC-057 | 正向 | ✅ | 读 DID 0xF191 VW ECU Hardware Number (11B, ASCII) | `DID 0xF191 (VersionDid)` |  |
| TC-058 | 正向 | ✅ | 读 DID 0xF197 VW System Name (13B, ASCII) | `DID 0xF197 (VersionDid)` |  |
| TC-059 | 正向 | ✅ | 读 DID 0xF1A3 VW ECU Hardware Version Number (3B, ASCII) | `DID 0xF1A3 (NvmDid)` |  |
| TC-060 | 正向 | ✅ | 读 DID 0xF1D5 FDS_project_information (5B, Hex) | `DID 0xF1D5 (VersionDid)` |  |
| TC-061 | 正向 | ✅ | 读 DID 0xF186 Active Diagnostic Session (1B, Hex) | `DID 0xF186 (DynamicDid)` |  |
| TC-062 | 正向 | ✅ | 读 DID 0xF190 VIN (17B, ASCII) | `DID 0xF190 (NvmDid)` |  |
| TC-063 | 正向 | ✅ | 读 DID 0xF18C ECU Serial Number (20B, ASCII) | `DID 0xF18C (NvmDid)` |  |
| TC-064 | 正向 | ✅ | 读 DID 0x2EE2 Component_ZDC_ID (11B, ASCII) | `DID 0x2EE2 (NvmDid)` |  |
| TC-065 | 正向 | ✅ | 读 DID 0xF192 System Supplier ECU Hardware Number (4B, ASCII) | `DID 0xF192 (VersionDid)` |  |
| TC-066 | 正向 | ✅ | 读 DID 0xF193 System Supplier ECU Hardware Version Number (4B, ASCII) | `DID 0xF193 (DynamicDid)` |  |
| TC-067 | 正向 | ✅ | 读 DID 0xF194 System Supplier ECU Software Number (4B, ASCII) | `DID 0xF194 (VersionDid)` |  |
| TC-068 | 正向 | ✅ | 读 DID 0xF195 System Supplier ECU Software Version Number (48B, ASCII) | `DID 0xF195 (VersionDid)` |  |
| TC-069 | 正向 | ✅ | 读 DID 0xF180 VW BootSoftware Identification (4B, ASCII) | `DID 0xF180 (VersionDid)` |  |
| TC-070 | 正向 | ✅ | 读 DID 0xF1DF ECU Programming Information (1B, Hex) | `DID 0xF1DF (DynamicDid)` |  |
| TC-071 | 正向 | ✅ | 读 DID 0xF1E9 Type Certifacation Software Version (4B, ASCII) | `DID 0xF1E9 (VersionDid)` |  |
| TC-072 | 正向 | ✅ | 读 DID 0xF1E8 Anonymization Algorithm Software Version (4B, ASCII) | `DID 0xF1E8 (VersionDid)` |  |
| TC-073 | 正向 | ✅ | 读 DID 0x4635 E2E Config (2B, Unsigned) | `DID 0x4635 (VersionDid)` |  |
| TC-074 | 正向 | ✅ | 读 DID 0x019C Production mode (1B, Hex) | `DID 0x019C (iMotionDid)` |  |
| TC-075 | 正向 | ✅ | 读 DID 0x2B37 Transport mode (1B, Hex) | `DID 0x2B37 (iMotionDid)` |  |
| TC-076 | 正向 | ✅ | 读 DID 0x2B38 Showroom mode (1B, Hex) | `DID 0x2B38 (iMotionDid)` |  |
| TC-077 | 正向 | ✅ | 读 DID 0x2B39 Dynamometer mode (1B, Hex) | `DID 0x2B39 (iMotionDid)` |  |
| TC-078 | 正向 | ✅ | 读 DID 0x04FC Production mode deactive (3B, Hex) | `DID 0x04FC (NvmDid)` |  |
| TC-079 | 正向 | ✅ | 读 DID 0x04FE Production mode (3B, Hex) | `DID 0x04FE (NvmDid)` |  |
| TC-080 | 正向 | ✅ | 读 DID 0x2B20 Aftermarket calibration status (15B, Hex) | `DID 0x2B20 (NvmDid)` |  |
| TC-081 | 正向 | ✅ | 读 DID 0x2B21 EOL calibration status (15B, Hex) | `DID 0x2B21 (NvmDid)` |  |
| TC-082 | 正向 | ✅ | 读 DID 0x2B40 EOL Target Parameters (14B, Unsigned) | `DID 0x2B40 (NvmDid)` |  |
| TC-083 | 正向 | ✅ | 读 DID 0x2B42 FIM Enable Flag (1B, Hex) | `DID 0x2B42 (NvmDid)` |  |
| TC-084 | 正向 | ✅ | 读 DID 0x2B4A HBAConfig (3B, Unsigned) | `DID 0x2B4A (NvmDid)` |  |
| TC-085 | 正向 | ✅ | 读 DID 0x2B50 Supply voltage (2B, Unsigned) | `DID 0x2B50 (DynamicDid)` |  |
| TC-086 | 正向 | ✅ | 读 DID 0x2B51 Vehicle Speed (2B, Unsigned) | `DID 0x2B51 (DynamicDid)` |  |
| TC-087 | 正向 | ✅ | 读 DID 0x2B52 Odometer (3B, Unsigned) | `DID 0x2B52 (DynamicDid)` |  |
| TC-088 | 正向 | ✅ | 读 DID 0x2B53 Date&Time (5B, Unsigned) | `DID 0x2B53 (DynamicDid)` |  |

## 0x27 安全访问 (SecurityAccess)（11 项）

| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| TC-089 | NRC | ✅ | NRC 0x7F：默认会话禁止 0x27 安全访问 (27 03 -> 7F 27 7F) | `0x27 (Default=N)` |  |
| TC-090 | NRC | ✅ | NRC 0x13（最小长度）：短包 27 -> 7F 27 13 | `0x27 NRC 13 (MinLen)` |  |
| TC-091 | NRC | ✅ | NRC 0x12：不支持的子功能 (27 7F -> 7F 27 12) | `0x27 NRC 12` |  |
| TC-092 | NRC | ✅ | NRC 0x7E：扩展会话禁止 Boot 级取种子 (27 11 -> 7F 27 7E) | `0x27 11 (Ext=N, Prog=Y)` |  |
| TC-093 | NRC | ✅ | NRC 0x13（总长度）：长包 27 03 00 与取种子后错长度密钥 27 04 00 -> 7F 27 13 | `0x27 NRC 13 (TotalLen)` |  |
| TC-094 | NRC | ⏭️ | NRC 0x22：安全访问前提条件不满足 | `0x27 NRC 22` | 需构造不允许安全访问的外部前提条件 |
| TC-095 | NRC | ✅ | NRC 0x24：未取种子直接发密钥 (27 04 <12B> -> 7F 27 24) | `0x27 NRC 24` |  |
| TC-096 | NRC | ✅ | NRC 0x35：单次错误密钥拒绝 + 立即正常解锁清零计数（无损） | `0x27 NRC 35` |  |
| TC-097 | NRC | ⏭️ | NRC 0x36/0x37：连续 3 次错密钥超次锁定验证 (延时 600s) | `0x27 NRC 36/37` | 连续 3 次错密钥后 ECU 锁定 600s，默认关闭；专门测延时锁时再开启 |
| TC-098 | 正向 | ✅ | App 级安全解锁 (27 03/04) + 已解锁再取种子返回全 0 | `0x27 03/04` |  |
| TC-099 | 正向 | ✅ | Develop 级安全解锁 (27 61/62) | `0x27 61/62` |  |

## 0x28 通讯控制 (CommunicationControl)（9 项）

| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| TC-100 | NRC | ✅ | NRC 0x7F：默认会话禁止 0x28 通讯控制 (28 01 01 -> 7F 28 7F) | `0x28 (Def=N)` |  |
| TC-101 | NRC | ✅ | NRC 0x13（最小长度）：短包 28 -> 7F 28 13 | `0x28 NRC 13 (MinLen)` |  |
| TC-102 | NRC | ✅ | NRC 0x12：不支持的子功能 (28 7F 01 -> 7F 28 12) | `0x28 NRC 12` |  |
| TC-103 | NRC | ✅ | NRC 0x13（总长度）：缺字节 28 00 / 长包 28 00 01 00 -> 7F 28 13 | `0x28 NRC 13 (TotalLen)` |  |
| TC-104 | NRC | ✅ | NRC 0x31：非法通讯类型 (28 00 FF -> 7F 28 31) | `0x28 NRC 31` |  |
| TC-105 | NRC | ⏭️ | NRC 0x22：车速超限 (50 km/h) 拒绝通讯控制 (28 01 01 -> 7F 28 22) | `0x28 NRC 22 (Speed > 3 km/h)` | J02 项目无车速 NRC 0x22 要求 |
| TC-106 | 功能寻址 | ✅ | 功能寻址 28 01 01 与 28 00 01 恢复 | `0x28 (P/F)` |  |
| TC-107 | 抑制肯定响应 | ✅ | SPRMIB 抑制肯定响应 (28 80 01 -> 无响应) | `0x28 (SPRMIB=Y)` |  |
| TC-108 | 正向 | ✅ | 扩展会话 28 01 01 / 28 03 01 与 28 00 01 恢复 | `0x28 00/01/03` |  |

## 0x2E 按标识写数据 (WriteDataByIdentifier)（21 项）

| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| TC-109 | NRC | ✅ | NRC 0x7F：默认会话禁止 0x2E 写入 (2E F190 -> 7F 2E 7F) | `0x2E (Def=N)` |  |
| TC-110 | NRC | ✅ | NRC 0x13（最小长度）：短包 2E / 2E F1 -> 7F 2E 13 | `0x2E NRC 13 (MinLen)` |  |
| TC-111 | NRC | ✅ | NRC 0x31：写入不存在的 DID (2E FF FE 00 -> 7F 2E 31) | `0x2E NRC 31` |  |
| TC-112 | NRC | ✅ | NRC 0x31：只读 DID 0xF1A2 ODX File Version 禁止写入 (7F 2E 31) | `DID 0xF1A2 (Support $2E=No)` |  |
| TC-113 | NRC | ✅ | NRC 0x31：编程专用写 DID 0xF15A Fingerprint 扩展会话写拒绝校验 (7F 2E 31) | `DID 0xF15A (Ext 2E=No)` |  |
| TC-114 | NRC | ✅ | NRC 0x33：扩展会话未解锁禁止写 DID 0xF190 (2E F190 -> 7F 2E 33) | `0x2E NRC 33 (Locked=N)` |  |
| TC-115 | NRC | ✅ | NRC 0x13（总长度）：写入长度不匹配 2E F190 (18B) -> 7F 2E 13 | `0x2E NRC 13 (TotalLen)` |  |
| TC-116 | NRC | ⏭️ | NRC 0x22：写入 DID 前提条件不满足 | `0x2E NRC 22` | 需构造不允许写入的外部车辆条件 |
| TC-117 | NRC | ⏭️ | NRC 0x72：NVM 写入失败 (GeneralProgrammingFailure) | `0x2E NRC 72` | 需 NVM/Flash 硬件故障注入，常规台架不触发 |
| TC-118 | 正向 | ✅ | 写 DID 0x2A18 IMotion PCBA SN (12B, develop解锁: NRC33锁态拒绝→写→回读→恢复原值) | `DID 0x2A18 (NvmDid)` |  |
| TC-119 | 正向 | ✅ | 写 DID 0xF1A3 VW ECU Hardware Version Number (3B, develop解锁: NRC33锁态拒绝→写→回读→恢复原值) | `DID 0xF1A3 (NvmDid)` |  |
| TC-120 | 正向 | ✅ | 写 DID 0xF190 VIN (17B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | `DID 0xF190 (NvmDid)` |  |
| TC-121 | 正向 | ✅ | 写 DID 0xF18C ECU Serial Number (20B, develop解锁: NRC33锁态拒绝→写→回读→恢复原值) | `DID 0xF18C (NvmDid)` |  |
| TC-122 | 正向 | ✅ | 写 DID 0x2EE2 Component_ZDC_ID (11B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | `DID 0x2EE2 (NvmDid)` |  |
| TC-123 | 正向 | ✅ | 写 DID 0x4635 E2E Config (2B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | `DID 0x4635 (VersionDid)` |  |
| TC-124 | 正向 | ✅ | 写 DID 0x04FC Production mode deactive (3B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | `DID 0x04FC (NvmDid)` |  |
| TC-125 | 正向 | ✅ | 写 DID 0x04FE Production mode (3B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | `DID 0x04FE (NvmDid)` |  |
| TC-126 | 正向 | ✅ | 写 DID 0x2B40 EOL Target Parameters (14B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | `DID 0x2B40 (NvmDid)` |  |
| TC-127 | 正向 | ✅ | 写 DID 0x2B42 FIM Enable Flag (1B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | `DID 0x2B42 (NvmDid)` |  |
| TC-128 | 正向 | ✅ | 写 DID 0x2B4A HBAConfig (3B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | `DID 0x2B4A (NvmDid)` |  |
| TC-129 | 时序与持久性 | ✅ | NVM 复位持久性校验：写 DID 0x04FC Production mode deactive → 11 01 复位重启 → 回读确认持久 → 恢复原值（末尾执行） | `DID 0x04FC (NvmDid Persistence)` |  |

## 0x31 例程控制 (RoutineControl)（17 项）

| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| TC-130 | NRC | ✅ | NRC 0x7F：RID 0x8510 EOL Calibration 默认会话拒绝 (7F 31 7F) | `RID 0x8510 (Def=N)` |  |
| TC-131 | NRC | ✅ | NRC 0x7F：RID 0x8511 Aftermarket Calibration 默认会话拒绝 (7F 31 7F) | `RID 0x8511 (Def=N)` |  |
| TC-132 | NRC | ✅ | NRC 0x7F：RID 0x0203 Check Programming Preconditions 默认会话拒绝 (7F 31 7F) | `RID 0x0203 (Def=N)` |  |
| TC-133 | NRC | ✅ | NRC 0x13（最小长度）：短包 31 / 31 01 / 31 01 02 -> 7F 31 13 | `0x31 NRC 13 (MinLen)` |  |
| TC-134 | NRC | ✅ | NRC 0x12：不支持的子功能 (31 7F 02 03 -> 7F 31 12) | `0x31 NRC 12` |  |
| TC-135 | NRC | ✅ | NRC 0x31：不支持的 RID (31 01 FF FE -> 7F 31 31) | `0x31 NRC 31` |  |
| TC-136 | NRC | ✅ | NRC 0x33：RID 0x8510 EOL Calibration 扩展会话未解锁拒绝 (7F 31 33) | `RID 0x8510 (Locked=N)` |  |
| TC-137 | NRC | ✅ | NRC 0x33：RID 0x8511 Aftermarket Calibration 扩展会话未解锁拒绝 (7F 31 33) | `RID 0x8511 (Locked=N)` |  |
| TC-138 | NRC | ✅ | NRC 0x13（总长度）：长包 31 01 0203 00 -> 7F 31 13 | `0x31 NRC 13 (TotalLen, RID 0x0203)` |  |
| TC-139 | NRC | ✅ | NRC 0x24：未 Start 直接查询例程结果 (31 03 8510 -> 7F 31 24) | `0x31 NRC 24 (RID 0x8510)` |  |
| TC-140 | NRC | ⏭️ | NRC 0x22：例程执行前提条件不满足 | `0x31 NRC 22` | 需构造例程前提条件不满足的外部信号状态 |
| TC-141 | NRC | ⏭️ | NRC 0x72：例程执行/写 NVM 失败 (GeneralProgrammingFailure) | `0x31 NRC 72` | 需硬件故障注入，常规台架不触发 |
| TC-142 | 正向 | ⏭️ | RID 0x8510 EOL Calibration (0x31 01) 正向执行 | `RID 0x8510 sub=0x01` | 涉及摄像头硬件标定动作，默认关闭；台架需测标定时可开启 |
| TC-143 | 正向 | ⏭️ | RID 0x8510 EOL Calibration (0x31 03) 正向执行 | `RID 0x8510 sub=0x03` | 涉及摄像头硬件标定动作，默认关闭；台架需测标定时可开启 |
| TC-144 | 正向 | ⏭️ | RID 0x8511 Aftermarket Calibration (0x31 01) 正向执行 | `RID 0x8511 sub=0x01` | 涉及摄像头硬件标定动作，默认关闭；台架需测标定时可开启 |
| TC-145 | 正向 | ⏭️ | RID 0x8511 Aftermarket Calibration (0x31 03) 正向执行 | `RID 0x8511 sub=0x03` | 涉及摄像头硬件标定动作，默认关闭；台架需测标定时可开启 |
| TC-146 | 正向 | ✅ | RID 0x0203 Check Programming Preconditions (0x31 01) 正向执行 | `RID 0x0203 sub=0x01` |  |

## 0x36/0x37/0x38 传输服务 (Transfer/FileTransfer)（2 项）

| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| TC-147 | NRC | ⏭️ | NRC 0x70/0x71/0x72/0x73：刷写传输过程异常 NRC（Bootloader 编程会话专用） | `0x36/0x37/0x38 NRC 70/71/72/73` | 需在 Bootloader 编程会话下按完整刷写流程测试 |
| TC-148 | NRC | ✅ | NRC 0x11：DoCAN 不支持刷写传输服务 (0x36/0x37/0x38)，返回 serviceNotSupported | `Service 0x36/0x37/0x38 (DoCAN Unsupported -> NRC 0x11)` |  |

## 0x3E 在线保持 (TesterPresent)（6 项）

| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| TC-149 | NRC | ✅ | NRC 0x13（最小长度）：短包 3E -> 7F 3E 13 | `0x3E NRC 13 (MinLen)` |  |
| TC-150 | NRC | ✅ | NRC 0x12：不支持的子功能 (3E 01 -> 7F 3E 12) | `0x3E NRC 12` |  |
| TC-151 | NRC | ✅ | NRC 0x13（总长度）：长包 3E 00 00 -> 7F 3E 13 | `0x3E NRC 13 (TotalLen)` |  |
| TC-152 | 功能寻址 | ✅ | TesterPresent 功能寻址 (0x7DF 3E 00 -> 7E 00) | `0x3E (P/F)` |  |
| TC-153 | 抑制肯定响应 | ✅ | SPRMIB 抑制肯定响应（物理 3E 80 & 功能寻址 3E 80 均无回复） | `0x3E 00 (SPRMIB=Y)` |  |
| TC-154 | 正向 | ✅ | TesterPresent 物理寻址正响应 (3E 00 -> 7E 00) | `0x3E 00` |  |

## 0x85 控制 DTC 设置 (ControlDTCSetting)（9 项）

| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| TC-155 | NRC | ✅ | NRC 0x7F：默认会话禁止 0x85 控制 DTC 设置 (85 02 -> 7F 85 7F) | `0x85 (Def=N)` |  |
| TC-156 | NRC | ✅ | NRC 0x13（最小长度）：短包 85 -> 7F 85 13 | `0x85 NRC 13 (MinLen)` |  |
| TC-157 | NRC | ✅ | NRC 0x12：不支持的子功能 (85 7F -> 7F 85 12) | `0x85 NRC 12` |  |
| TC-158 | NRC | ✅ | NRC 0x13（总长度）：长包 85 01 00 -> 7F 85 13 | `0x85 NRC 13 (TotalLen)` |  |
| TC-159 | NRC | ⏭️ | NRC 0x31：非法 DTCSettingControlOptionRecord 超范围 | `0x85 NRC 31` | 仅在支持可选 DTCSettingControlOptionRecord 参数时适用 |
| TC-160 | NRC | ⏭️ | NRC 0x22：车速超限 (50 km/h) 拒绝控制 DTC 设置 (85 02 -> 7F 85 22) | `0x85 NRC 22 (Speed > 3 km/h)` | J02 项目无车速 NRC 0x22 要求 |
| TC-161 | 功能寻址 | ✅ | 功能寻址 85 02 关闭与 85 01 开启恢复 | `0x85 (P/F)` |  |
| TC-162 | 抑制肯定响应 | ✅ | SPRMIB 抑制肯定响应 (85 82 / 85 81 -> 无响应) | `0x85 (SPRMIB=Y)` |  |
| TC-163 | 正向 | ✅ | 扩展会话关闭/开启 DTC 设置 (85 02 -> C5 02, 85 01 -> C5 01) | `0x85 01/02` |  |

## 通用负响应与功能寻址抑制 (General NRC & Functional)（2 项）

| 编号 | 类型 | 启用 | 测试项 | 问卷依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| TC-164 | NRC | ✅ | NRC 0x11：物理寻址不支持的服务 (AA 01 -> 7F AA 11) | `ISO 14229 NRC 11` |  |
| TC-165 | 功能寻址 | ✅ | 功能寻址 NRC 抑制校验（0x7DF 触发 NRC 11/12/31/7E/7F 均应静默无回复） | `ISO 14229 Functional NRC Suppression` |  |
