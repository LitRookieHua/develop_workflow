# J02 UDS 诊断测试报告

## 一、基础信息与测试环境

| 项目 | 内容 |
| :--- | :--- |
| 项目名称 | **J02** |
| 软件版本 | `MCU编译时间:2026-12-01 19:50 / 供应商SW:I210v2 / AppSW:D001 / BootSW:0001` |
| 诊断问卷 | `UDS_Diagnostic_Questionnaire_J02.xlsx`（版本 `V1.8`） |
| 执行时间 | 2026-12-02 17:17:55（耗时 80.44s） |
| CAN 设备 | `CX-USBCANFD` ch0 (CAN FD, 500000/2000000) |
| 诊断寻址 | Req `0x754` / Resp `0x75C` / Func `0x7DF` |
| 原始取证 | 同目录 `run.log` / `result.csv` / `trace.blf` |
| ECU 0xF289 MCU 编译时间 (Build Time) | `2026-12-01 19:50` |
| ECU 0xF195 供应商软件版本 (Supplier SW) | `I210v2` |
| ECU 0xF189 客户应用软件版本 (App SW) | `D001` |
| ECU 0xF180 Boot 软件版本 (Boot SW) | `0001` |
| ECU 0xF1A3 硬件版本 (HW Version) | `H01` |
| ECU 0xF187 零件号 (Spare Part No.) | `JP2980653` |
| ECU 0xF191 硬件号 (ECU HW No.) | `JP2980653` |
| ECU 0xF190 VIN | `-----------------` |

## 二、执行汇总

- **总计**：164 项 ｜ **执行**：144 项 ｜ **PASS**：134 ｜ **FAIL**：10 ｜ **TIMEOUT**：0 ｜ **SKIP**：20 ｜ **通过率**：**93.1%**

| 模块 | 总计 | PASS | FAIL | TIMEOUT | SKIP |
| :--- | :---: | :---: | :---: | :---: | :---: |
| 0x10 会话控制 (DiagnosticSessionControl) | 13 | 11 | 1 | 0 | 1 |
| 0x11 ECU 复位 (ECUReset) | 9 | 7 | 1 | 0 | 1 |
| 0x14 清除故障信息 (ClearDiagnosticInformation) | 7 | 5 | 0 | 0 | 2 |
| 0x19 读取故障信息 (ReadDTCInformation) | 7 | 7 | 0 | 0 | 0 |
| 0x22 按标识读数据 (ReadDataByIdentifier) | 51 | 48 | 1 | 0 | 2 |
| 0x27 安全访问 (SecurityAccess) | 11 | 8 | 1 | 0 | 2 |
| 0x28 通讯控制 (CommunicationControl) | 9 | 7 | 1 | 0 | 1 |
| 0x2E 按标识写数据 (WriteDataByIdentifier) | 21 | 19 | 0 | 0 | 2 |
| 0x31 例程控制 (RoutineControl) | 17 | 8 | 3 | 0 | 6 |
| 0x36/0x37/0x38 传输服务 (Transfer/FileTransfer) | 2 | 0 | 1 | 0 | 1 |
| 0x3E 在线保持 (TesterPresent) | 6 | 6 | 0 | 0 | 0 |
| 0x85 控制 DTC 设置 (ControlDTCSetting) | 9 | 6 | 1 | 0 | 2 |
| 通用负响应与功能寻址抑制 (General NRC & Functional) | 2 | 2 | 0 | 0 | 0 |

## 三、失败 / 超时项清单（10 项）

| 编号 | 模块 | 测试项 | 结果 | 请求 | 期望 | 实际响应 | 说明 |
| :---: | :--- | :--- | :---: | :--- | :--- | :--- | :--- |
| TC-013 | 0x10 会话控制 (DiagnosticSessionControl) | S3 会话超时校验（扩展+解锁后静默 5.5s 自动回默认会话并重新上锁） | **FAIL** | `2703` | `7F277F` | `7F277E` | 期望前缀 7F277F，实际 7F277E |
| TC-014 | 0x11 ECU 复位 (ECUReset) | NRC 0x7F：默认会话禁止 0x11 复位 (11 01 -> 7F 11 7F) | **FAIL** | `1101` | `7F117F` | `7F117E` | 期望前缀 7F117F，实际 7F117E |
| TC-042 | 0x22 按标识读数据 (ReadDataByIdentifier) | NRC 0x14：多 DID 拼接响应长度超限 (ResponseTooLong -> 7F 22 14) | **FAIL** | `222A0D2A0E2A0F2A0BF195F2892A0CF19E2A1DF18C2A0D2A0E2A0F2A0BF195F2892A0CF19E2A1DF18C` | `7F2214` | `7F2213` | 期望前缀 7F2214，实际 7F2213 |
| TC-088 | 0x27 安全访问 (SecurityAccess) | NRC 0x7F：默认会话禁止 0x27 安全访问 (27 03 -> 7F 27 7F) | **FAIL** | `2703` | `7F277F` | `7F277E` | 期望前缀 7F277F，实际 7F277E |
| TC-099 | 0x28 通讯控制 (CommunicationControl) | NRC 0x7F：默认会话禁止 0x28 通讯控制 (28 01 01 -> 7F 28 7F) | **FAIL** | `280101` | `7F287F` | `7F287E` | 期望前缀 7F287F，实际 7F287E |
| TC-129 | 0x31 例程控制 (RoutineControl) | NRC 0x7F：RID 0x8510 EOL Calibration 默认会话拒绝 (7F 31 7F) | **FAIL** | `3101851000` | `7F317F` | `7F3131` | 期望前缀 7F317F，实际 7F3131 |
| TC-130 | 0x31 例程控制 (RoutineControl) | NRC 0x7F：RID 0x8511 Aftermarket Calibration 默认会话拒绝 (7F 31 7F) | **FAIL** | `3101851100` | `7F317F` | `7F3131` | 期望前缀 7F317F，实际 7F3131 |
| TC-131 | 0x31 例程控制 (RoutineControl) | NRC 0x7F：RID 0x0203 Check Programming Preconditions 默认会话拒绝 (7F 31 7F) | **FAIL** | `31010203` | `7F317F` | `7F3131` | 期望前缀 7F317F，实际 7F3131 |
| TC-146 | 0x36/0x37/0x38 传输服务 (Transfer/FileTransfer) | NRC 0x7F：刷写传输服务 (0x36/0x37/0x38) 在扩展会话拒绝 | **FAIL** | `360100` | `7F367F` | `7F3611` | 期望前缀 7F367F，实际 7F3611 |
| TC-154 | 0x85 控制 DTC 设置 (ControlDTCSetting) | NRC 0x7F：默认会话禁止 0x85 控制 DTC 设置 (85 02 -> 7F 85 7F) | **FAIL** | `8502` | `7F857F` | `7F857E` | 期望前缀 7F857F，实际 7F857E |

## 四、分模块测试明细

### 0x10 会话控制 (DiagnosticSessionControl)

| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |
| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |
| TC-001 | NRC | NRC 0x13（最小长度）：短包 10 -> 7F 10 13 | **PASS** | `10` | `7F1013` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 121.7 |
| TC-002 | NRC | NRC 0x12：不支持的子功能 (10 7F -> 7F 10 12) | **PASS** | `107F` | `7F1012` | NRC 0x12 (subFunctionNotSupported) | 144.5 |
| TC-003 | NRC | NRC 0x12 优先级校验：10 7F 00（ISO 14229: 12 > 总长度 13 -> 7F 10 12） | **PASS** | `107F00` | `7F1012` | NRC 0x12 (subFunctionNotSupported) | 128.6 |
| TC-004 | NRC | NRC 0x7E：默认会话禁止直接切编程会话 (10 02 -> 7F 10 7E) | **PASS** | `1002` | `7F107E` | NRC 0x7E (subFunctionNotSupportedInActiveSession) | 245.5 |
| TC-005 | NRC | NRC 0x13（总长度）：长包 10 01 00 -> 7F 10 13 | **PASS** | `100100` | `7F1013` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 123.2 |
| TC-006 | NRC | NRC 0x22：会话切换前提条件不满足（车速/电压超限等） | **SKIP** | `` | `` | 需配合 can_sim 或外部电源构造车速/电压超限条件 | 0.0 |
| TC-007 | 功能寻址 | 功能寻址 10 01 / 10 03 连通性 | **PASS** | `1003` | `5003003201F4` | 6B | 361.8 |
| TC-008 | 抑制肯定响应 | SPRMIB 抑制肯定响应 (10 81 / 10 83 -> 无响应) | **PASS** | `1083` | `` | 按预期无响应 | 843.2 |
| TC-009 | 正向 | 默认会话切换 (10 01) 与 P2/P2* 参数回显 | **PASS** | `1001` | `5001003201F4` | 6B | 125.6 |
| TC-010 | 正向 | 扩展会话切换 (10 03) 与 P2/P2* 参数回显 | **PASS** | `1003` | `5003003201F4` | 6B | 249.9 |
| TC-011 | 正向 | 活动会话 DID 0xF186 一致性校验（默认=01，扩展=03） | **PASS** | `22F186` | `62F18603` | 4B | 610.4 |
| TC-012 | 正向 | 扩展会话切编程会话 10 02 并切回默认会话（末尾执行） | **PASS** | `1002` | `5002003201F4` | 6B | 3670.9 |
| TC-013 | 时序与持久性 | S3 会话超时校验（扩展+解锁后静默 5.5s 自动回默认会话并重新上锁） | **FAIL** | `2703` | `7F277E` | 期望前缀 7F277F，实际 7F277E | 5943.5 |

### 0x11 ECU 复位 (ECUReset)

| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |
| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |
| TC-014 | NRC | NRC 0x7F：默认会话禁止 0x11 复位 (11 01 -> 7F 11 7F) | **FAIL** | `1101` | `7F117E` | 期望前缀 7F117F，实际 7F117E | 240.8 |
| TC-015 | NRC | NRC 0x13（最小长度）：短包 11 -> 7F 11 13 | **PASS** | `11` | `7F1113` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 499.7 |
| TC-016 | NRC | NRC 0x12：不支持的子功能 (11 7F -> 7F 11 12) | **PASS** | `117F` | `7F1112` | NRC 0x12 (subFunctionNotSupported) | 514.0 |
| TC-017 | NRC | NRC 0x13（总长度）：长包 11 01 00 -> 7F 11 13 | **PASS** | `110100` | `7F1113` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 523.6 |
| TC-018 | NRC | NRC 0x33：扩展会话未解锁禁止 0x11 复位 (11 01 -> 7F 11 33) | **PASS** | `1101` | `7F1133` | NRC 0x33 (securityAccessDenied) | 365.9 |
| TC-019 | NRC | NRC 0x22：ECU 复位前提条件不满足（车速超限等） | **SKIP** | `` | `` | 需配合 can_sim 注入车速超限等非允许复位条件 | 0.0 |
| TC-020 | 抑制肯定响应 | SPRMIB 抑制肯定响应 (11 81 无响应复位并恢复通讯，末尾执行) | **PASS** | `1001` | `5001003201F4` | 6B | 5197.8 |
| TC-021 | 正向 | 0x11 01 硬件复位执行与重启恢复通讯（末尾执行） | **PASS** | `1001` | `5001003201F4` | 6B | 5219.5 |
| TC-022 | 正向 | 0x11 02 KL15 复位执行与重启恢复通讯（末尾执行） | **PASS** | `1001` | `5001003201F4` | 6B | 5207.9 |

### 0x14 清除故障信息 (ClearDiagnosticInformation)

| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |
| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |
| TC-023 | NRC | NRC 0x13（最小长度）：短包 14 FF -> 7F 14 13 | **PASS** | `14FF` | `7F1413` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 114.2 |
| TC-024 | NRC | NRC 0x13（总长度）：长包 14 FF FF FF 00 00 (6B) -> 7F 14 13 | **PASS** | `14FFFFFF0000` | `7F1413` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 124.9 |
| TC-025 | NRC | NRC 0x31：不支持的 DTC 组号 (14 12 34 56 -> 7F 14 31) | **PASS** | `14123456` | `7F1431` | NRC 0x31 (requestOutOfRange) | 134.4 |
| TC-026 | NRC | NRC 0x22：清故障前提条件不满足 | **SKIP** | `` | `` | 需构造不允许清除 DTC 的外部车辆条件 | 0.0 |
| TC-027 | NRC | NRC 0x72：清故障写 NVM 失败 (GeneralProgrammingFailure) | **SKIP** | `` | `` | 需 NVM 硬件故障注入，常规台架不触发 | 0.0 |
| TC-028 | 功能寻址 | 功能寻址清除诊断故障信息 (0x7DF 14 FF FF FF -> 54) | **PASS** | `14FFFFFF` | `54` | 1B | 396.8 |
| TC-029 | 正向 | 物理寻址清除全部诊断故障信息 (14 FF FF FF -> 54) | **PASS** | `14FFFFFF` | `54` | 1B | 384.4 |

### 0x19 读取故障信息 (ReadDTCInformation)

| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |
| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |
| TC-030 | NRC | NRC 0x13（最小长度）：短包 19 -> 7F 19 13 | **PASS** | `19` | `7F1913` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 124.8 |
| TC-031 | NRC | NRC 0x12：不支持的子功能 (19 7F -> 7F 19 12) | **PASS** | `197F` | `7F1912` | NRC 0x12 (subFunctionNotSupported) | 115.8 |
| TC-032 | NRC | NRC 0x13（总长度）：缺掩码 19 02 / 长包 19 02 09 00 -> 7F 19 13 | **PASS** | `19020900` | `7F1913` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 240.9 |
| TC-033 | NRC | NRC 0x31：查询不存在的 DTC 快照/扩展数据 (19 04/06 123456 FF -> 7F 19 31) | **PASS** | `1906123456FF` | `7F1931` | NRC 0x31 (requestOutOfRange) | 270.8 |
| TC-034 | 正向 | 0x19 01 读取当前故障数量 (19 01 FF -> 59 01) | **PASS** | `1901FF` | `5901FF010026` | 6B | 187.4 |
| TC-035 | 正向 | 0x19 02 读取当前/历史 DTC 列表 (19 02 09，联动 dtc_map) | **PASS** | `190209` | `5902FF` | 0 个 DTC | 177.6 |
| TC-036 | 正向 | 0x19 0A 读取支持的所有 DTC 列表 (19 0A -> 59 0A) | **PASS** | `190A` | `590AFF9B8017009B8116009B8255509B8355...` | 共 42 个 DTC: 9B8017(0x00), 9B8116(0x00), 9B8255(0x50), 9B8355(0x50), 9B8455(0x50), 9B8555(0x50) ... (+36) | 629.4 |

### 0x22 按标识读数据 (ReadDataByIdentifier)

| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |
| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |
| TC-037 | NRC | NRC 0x13（最小长度）：短包 22 / 22 F1 -> 7F 22 13 | **PASS** | `22F1` | `7F2213` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 250.6 |
| TC-038 | NRC | NRC 0x31：读取不存在的 DID (22 FF FE -> 7F 22 31) | **PASS** | `22FFFE` | `7F2231` | NRC 0x31 (requestOutOfRange) | 116.3 |
| TC-039 | NRC | NRC 0x31：不可读 DID 0xF15A Fingerprint 读拒绝校验 (22 F15A -> 7F 22 31) | **PASS** | `22F15A` | `7F2231` | NRC 0x31 (requestOutOfRange) | 126.5 |
| TC-040 | NRC | NRC 0x33：受安全保护 DID 在锁态读取拒绝 | **SKIP** | `` | `` | 当前问卷可读 DID 在 Locked 态均开放读取，暂无锁态拒读 DID | 0.0 |
| TC-041 | NRC | NRC 0x22：读 DID 前提条件不满足 | **SKIP** | `` | `` | 需构造特定外部条件不满足场景 | 0.0 |
| TC-042 | NRC | NRC 0x14：多 DID 拼接响应长度超限 (ResponseTooLong -> 7F 22 14) | **FAIL** | `222A0D2A0E2A0F2A0BF195F2892A0CF19E2A1DF18C2A0D2A0E2A0F2A0BF195F2892A0CF19E2A1DF18C` | `7F2213` | 期望前缀 7F2214，实际 7F2213 | 114.1 |
| TC-043 | 正向 | 读 DID 0x2A0B Internal Voltage Cluster (50B, Hex) | **PASS** | `222A0B` | `622A0B049C049C01F2014B00B30008000504...` | 50B | 127.0 |
| TC-044 | 正向 | 读 DID 0x2A0C Internal Temperature Cluster (30B, Hex) | **PASS** | `222A0C` | `622A0C0AF00C0F0C3A0BEB0CC7EC78EC7800...` | 30B | 115.7 |
| TC-045 | 正向 | 读 DID 0x2A0D Dem Event Current Status (225B, Hex) | **PASS** | `222A0D` | `622A0D000000000000000000000000000000...` | 225B | 157.6 |
| TC-046 | 正向 | 读 DID 0x2A0E Dem Event Current OperationCycle Status (225B, Hex) | **PASS** | `222A0E` | `622A0E000000000000000000000000000000...` | 225B | 147.0 |
| TC-047 | 正向 | 读 DID 0x2A0F Dem Event History Status (225B, Hex) | **PASS** | `222A0F` | `622A0F000000000000000000000000000000...` | 225B | 157.5 |
| TC-048 | 正向 | 读 DID 0x2A18 IMotion PCBA SN (12B, ASCII) | **PASS** | `222A18` | `622A18000000000000000000000000` | ASCII "............" (12B) | 126.2 |
| TC-049 | 正向 | 读 DID 0x2A1D FimFid Current Status (25B, Hex) | **PASS** | `222A1D` | `622A1D000000000000000000000000000000...` | 25B | 124.6 |
| TC-050 | 正向 | 读 DID 0xF289 Supplier Inner Software Version Number (32B, ASCII) | **PASS** | `22F289` | `62F289323032362D31322D30312031393A35...` | ASCII "2026-12-01 19:50" (32B) | 114.9 |
| TC-051 | 正向 | 读 DID 0xF19E ECU Variant ID (26B, ASCII) | **PASS** | `22F19E` | `62F19E45565F4D464B494D20202020202020...` | ASCII "EV_MFKIM" (26B) | 125.5 |
| TC-052 | 正向 | 读 DID 0xF1A2 ODX File Version (3B, ASCII) | **PASS** | `22F1A2` | `62F1A2303031` | ASCII "001" (3B) | 114.0 |
| TC-053 | 正向 | 读 DID 0xF187 VW Spare Part Number (11B, ASCII) | **PASS** | `22F187` | `62F1874A50323938303635332020` | ASCII "JP2980653" (11B) | 126.0 |
| TC-054 | 正向 | 读 DID 0xF15B Fingerprint And Programming Date (10B, BCD) | **PASS** | `22F15B` | `62F15B00000000000000000000` | 10B | 125.6 |
| TC-055 | 正向 | 读 DID 0xF189 VW Application Software Version Number (4B, ASCII) | **PASS** | `22F189` | `62F18944303031` | ASCII "D001" (4B) | 123.1 |
| TC-056 | 正向 | 读 DID 0xF191 VW ECU Hardware Number (11B, ASCII) | **PASS** | `22F191` | `62F1914A50323938303635332020` | ASCII "JP2980653" (11B) | 125.2 |
| TC-057 | 正向 | 读 DID 0xF197 VW System Name (13B, ASCII) | **PASS** | `22F197` | `62F1974D464B20202020202020202020` | ASCII "MFK" (13B) | 123.5 |
| TC-058 | 正向 | 读 DID 0xF1A3 VW ECU Hardware Version Number (3B, ASCII) | **PASS** | `22F1A3` | `62F1A3483031` | ASCII "H01" (3B) | 122.9 |
| TC-059 | 正向 | 读 DID 0xF1D5 FDS_project_information (5B, Hex) | **PASS** | `22F1D5` | `62F1D50000000060` | 5B | 124.8 |
| TC-060 | 正向 | 读 DID 0xF186 Active Diagnostic Session (1B, Hex) | **PASS** | `22F186` | `62F18601` | 1B | 124.6 |
| TC-061 | 正向 | 读 DID 0xF190 VIN (17B, ASCII) | **PASS** | `22F190` | `62F1902D2D2D2D2D2D2D2D2D2D2D2D2D2D2D...` | ASCII "-----------------" (17B) | 116.3 |
| TC-062 | 正向 | 读 DID 0xF18C ECU Serial Number (20B, ASCII) | **PASS** | `22F18C` | `62F18C000000000000000000000000000000...` | ASCII "...................." (20B) | 126.3 |
| TC-063 | 正向 | 读 DID 0x2EE2 Component_ZDC_ID (11B, ASCII) | **PASS** | `222EE2` | `622EE20000000000000000000000` | ASCII "..........." (11B) | 126.6 |
| TC-064 | 正向 | 读 DID 0xF192 System Supplier ECU Hardware Number (4B, ASCII) | **PASS** | `22F192` | `62F192494A4831` | ASCII "IJH1" (4B) | 123.3 |
| TC-065 | 正向 | 读 DID 0xF193 System Supplier ECU Hardware Version Number (4B, ASCII) | **PASS** | `22F193` | `62F19348303120` | ASCII "H01" (4B) | 115.0 |
| TC-066 | 正向 | 读 DID 0xF194 System Supplier ECU Software Number (4B, ASCII) | **PASS** | `22F194` | `62F194494A5331` | ASCII "IJS1" (4B) | 124.8 |
| TC-067 | 正向 | 读 DID 0xF195 System Supplier ECU Software Version Number (48B, ASCII) | **PASS** | `22F195` | `62F195493231307632202020202020202020...` | ASCII "I210v2" (48B) | 125.7 |
| TC-068 | 正向 | 读 DID 0xF180 VW BootSoftware Identification (4B, ASCII) | **PASS** | `22F180` | `62F18030303031` | ASCII "0001" (4B) | 125.9 |
| TC-069 | 正向 | 读 DID 0xF1DF ECU Programming Information (1B, Hex) | **PASS** | `22F1DF` | `62F1DF40` | 1B | 125.9 |
| TC-070 | 正向 | 读 DID 0xF1E9 Type Certifacation Software Version (4B, ASCII) | **PASS** | `22F1E9` | `62F1E931303030` | ASCII "1000" (4B) | 124.5 |
| TC-071 | 正向 | 读 DID 0xF1E8 Anonymization Algorithm Software Version (4B, ASCII) | **PASS** | `22F1E8` | `62F1E831303030` | ASCII "1000" (4B) | 125.5 |
| TC-072 | 正向 | 读 DID 0x4635 E2E Config (2B, Unsigned) | **PASS** | `224635` | `6246350100` | 2B | 115.3 |
| TC-073 | 正向 | 读 DID 0x019C Production mode (1B, Hex) | **PASS** | `22019C` | `62019C00` | 1B | 126.7 |
| TC-074 | 正向 | 读 DID 0x2B37 Transport mode (1B, Hex) | **PASS** | `222B37` | `622B3700` | 1B | 114.4 |
| TC-075 | 正向 | 读 DID 0x2B38 Showroom mode (1B, Hex) | **PASS** | `222B38` | `622B3800` | 1B | 124.3 |
| TC-076 | 正向 | 读 DID 0x2B39 Dynamometer mode (1B, Hex) | **PASS** | `222B39` | `622B3900` | 1B | 115.5 |
| TC-077 | 正向 | 读 DID 0x04FC Production mode deactive (3B, Hex) | **PASS** | `2204FC` | `6204FCFFFFFF` | 3B | 127.3 |
| TC-078 | 正向 | 读 DID 0x04FE Production mode (3B, Hex) | **PASS** | `2204FE` | `6204FE000000` | 3B | 114.1 |
| TC-079 | 正向 | 读 DID 0x2B20 Aftermarket calibration status (15B, Hex) | **PASS** | `222B20` | `622B20000000000000000000000000000000` | 15B | 125.4 |
| TC-080 | 正向 | 读 DID 0x2B21 EOL calibration status (15B, Hex) | **PASS** | `222B21` | `622B21000000000000000000000000000000` | 15B | 124.8 |
| TC-081 | 正向 | 读 DID 0x2B40 EOL Target Parameters (14B, Unsigned) | **PASS** | `222B40` | `622B400000000000000000000000000000` | 14B | 113.4 |
| TC-082 | 正向 | 读 DID 0x2B42 FIM Enable Flag (1B, Hex) | **PASS** | `222B42` | `622B4203` | 1B | 124.7 |
| TC-083 | 正向 | 读 DID 0x2B4A HBAConfig (3B, Unsigned) | **PASS** | `222B4A` | `622B4A000002` | 3B | 115.7 |
| TC-084 | 正向 | 读 DID 0x2B50 Supply voltage (2B, Unsigned) | **PASS** | `222B50` | `622B500076` | 2B | 127.1 |
| TC-085 | 正向 | 读 DID 0x2B51 Vehicle Speed (2B, Unsigned) | **PASS** | `222B51` | `622B51FFFF` | 2B | 114.0 |
| TC-086 | 正向 | 读 DID 0x2B52 Odometer (3B, Unsigned) | **PASS** | `222B52` | `622B52000000` | 3B | 125.3 |
| TC-087 | 正向 | 读 DID 0x2B53 Date&Time (5B, Unsigned) | **PASS** | `222B53` | `622B530000420000` | 5B | 124.0 |

### 0x27 安全访问 (SecurityAccess)

| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |
| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |
| TC-088 | NRC | NRC 0x7F：默认会话禁止 0x27 安全访问 (27 03 -> 7F 27 7F) | **FAIL** | `2703` | `7F277E` | 期望前缀 7F277F，实际 7F277E | 242.4 |
| TC-089 | NRC | NRC 0x13（最小长度）：短包 27 -> 7F 27 13 | **PASS** | `27` | `7F2713` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 356.0 |
| TC-090 | NRC | NRC 0x12：不支持的子功能 (27 7F -> 7F 27 12) | **PASS** | `277F` | `7F2712` | NRC 0x12 (subFunctionNotSupported) | 365.7 |
| TC-091 | NRC | NRC 0x7E：扩展会话禁止 Boot 级取种子 (27 11 -> 7F 27 7E) | **PASS** | `2711` | `7F277E` | NRC 0x7E (subFunctionNotSupportedInActiveSession) | 368.4 |
| TC-092 | NRC | NRC 0x13（总长度）：长包 27 03 00 与取种子后错长度密钥 27 04 00 -> 7F 27 13 | **PASS** | `270400` | `7F2713` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 619.2 |
| TC-093 | NRC | NRC 0x22：安全访问前提条件不满足 | **SKIP** | `` | `` | 需构造不允许安全访问的外部前提条件 | 0.0 |
| TC-094 | NRC | NRC 0x24：未取种子直接发密钥 (27 04 <12B> -> 7F 27 24) | **PASS** | `2704000000000000000000000000` | `7F2724` | NRC 0x24 (requestSequenceError) | 367.7 |
| TC-095 | NRC | NRC 0x35：单次错误密钥拒绝 + 立即正常解锁清零计数（无损） | **PASS** | `2703+2704` | `6704` | 2B | 637.4 |
| TC-096 | NRC | NRC 0x36/0x37：连续 3 次错密钥超次锁定验证 (延时 600s) | **SKIP** | `` | `` | 连续 3 次错密钥后 ECU 锁定 600s，默认关闭；专门测延时锁时再开启 | 0.0 |
| TC-097 | 正向 | App 级安全解锁 (27 03/04) + 已解锁再取种子返回全 0 | **PASS** | `2703` | `6703000000000000000000000000` | 14B | 504.4 |
| TC-098 | 正向 | Develop 级安全解锁 (27 61/62) | **PASS** | `2761+2762` | `6762` | 2B | 389.2 |

### 0x28 通讯控制 (CommunicationControl)

| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |
| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |
| TC-099 | NRC | NRC 0x7F：默认会话禁止 0x28 通讯控制 (28 01 01 -> 7F 28 7F) | **FAIL** | `280101` | `7F287E` | 期望前缀 7F287F，实际 7F287E | 251.0 |
| TC-100 | NRC | NRC 0x13（最小长度）：短包 28 -> 7F 28 13 | **PASS** | `28` | `7F2813` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 357.2 |
| TC-101 | NRC | NRC 0x12：不支持的子功能 (28 7F 01 -> 7F 28 12) | **PASS** | `287F01` | `7F2812` | NRC 0x12 (subFunctionNotSupported) | 366.8 |
| TC-102 | NRC | NRC 0x13（总长度）：缺字节 28 00 / 长包 28 00 01 00 -> 7F 28 13 | **PASS** | `28000100` | `7F2813` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 480.1 |
| TC-103 | NRC | NRC 0x31：非法通讯类型 (28 00 FF -> 7F 28 31) | **PASS** | `2800FF` | `7F2831` | NRC 0x31 (requestOutOfRange) | 378.2 |
| TC-104 | NRC | NRC 0x22：通讯控制前提条件不满足（车速超限等） | **SKIP** | `` | `` | 需配合 can_sim 注入车速超限等非允许停发条件 | 0.0 |
| TC-105 | 功能寻址 | 功能寻址 28 01 01 与 28 00 01 恢复 | **PASS** | `280001` | `6800` | 2B | 494.0 |
| TC-106 | 抑制肯定响应 | SPRMIB 抑制肯定响应 (28 80 01 -> 无响应) | **PASS** | `288001` | `` | 按预期无响应 | 611.2 |
| TC-107 | 正向 | 扩展会话 28 01 01 / 28 03 01 与 28 00 01 恢复 | **PASS** | `280001` | `6800` | 2B | 635.1 |

### 0x2E 按标识写数据 (WriteDataByIdentifier)

| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |
| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |
| TC-108 | NRC | NRC 0x7F：默认会话禁止 0x2E 写入 (2E F190 -> 7F 2E 7F) | **PASS** | `2EF1900000000000000000000000000000000000` | `7F2E7F` | NRC 0x7F (serviceNotSupportedInActiveSession) | 239.2 |
| TC-109 | NRC | NRC 0x13（最小长度）：短包 2E / 2E F1 -> 7F 2E 13 | **PASS** | `2EF1` | `7F2E13` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 638.5 |
| TC-110 | NRC | NRC 0x31：写入不存在的 DID (2E FF FE 00 -> 7F 2E 31) | **PASS** | `2EFFFE00` | `7F2E31` | NRC 0x31 (requestOutOfRange) | 501.7 |
| TC-111 | NRC | NRC 0x31：只读 DID 0xF1A2 ODX File Version 禁止写入 (7F 2E 31) | **PASS** | `2EF1A2000000` | `7F2E31` | NRC 0x31 (requestOutOfRange) | 501.1 |
| TC-112 | NRC | NRC 0x31：编程专用写 DID 0xF15A Fingerprint 扩展会话写拒绝校验 (7F 2E 31) | **PASS** | `2EF15A000000000000000000` | `7F2E31` | NRC 0x31 (requestOutOfRange) | 516.3 |
| TC-113 | NRC | NRC 0x33：扩展会话未解锁禁止写 DID 0xF190 (2E F190 -> 7F 2E 33) | **PASS** | `2EF1900000000000000000000000000000000000` | `7F2E33` | NRC 0x33 (securityAccessDenied) | 366.4 |
| TC-114 | NRC | NRC 0x13（总长度）：写入长度不匹配 2E F190 (18B) -> 7F 2E 13 | **PASS** | `2EF190000000000000000000000000000000000000` | `7F2E13` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 524.9 |
| TC-115 | NRC | NRC 0x22：写入 DID 前提条件不满足 | **SKIP** | `` | `` | 需构造不允许写入的外部车辆条件 | 0.0 |
| TC-116 | NRC | NRC 0x72：NVM 写入失败 (GeneralProgrammingFailure) | **SKIP** | `` | `` | 需 NVM/Flash 硬件故障注入，常规台架不触发 | 0.0 |
| TC-117 | 正向 | 写 DID 0x2A18 IMotion PCBA SN (12B, develop解锁: NRC33锁态拒绝→写→回读→恢复原值) | **PASS** | `222A18` | `622A18000000000000000000000000` | ASCII "............" (12B) | 1162.6 |
| TC-118 | 正向 | 写 DID 0xF1A3 VW ECU Hardware Version Number (3B, develop解锁: NRC33锁态拒绝→写→回读→恢复原值) | **PASS** | `22F1A3` | `62F1A3483031` | ASCII "H01" (3B) | 1172.9 |
| TC-119 | 正向 | 写 DID 0xF190 VIN (17B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | **PASS** | `22F190` | `62F1902D2D2D2D2D2D2D2D2D2D2D2D2D2D2D...` | ASCII "-----------------" (17B) | 1158.6 |
| TC-120 | 正向 | 写 DID 0xF18C ECU Serial Number (20B, develop解锁: NRC33锁态拒绝→写→回读→恢复原值) | **PASS** | `22F18C` | `62F18C000000000000000000000000000000...` | ASCII "...................." (20B) | 1153.0 |
| TC-121 | 正向 | 写 DID 0x2EE2 Component_ZDC_ID (11B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | **PASS** | `222EE2` | `622EE20000000000000000000000` | ASCII "..........." (11B) | 1160.2 |
| TC-122 | 正向 | 写 DID 0x4635 E2E Config (2B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | **PASS** | `224635` | `6246350100` | 2B | 1122.3 |
| TC-123 | 正向 | 写 DID 0x04FC Production mode deactive (3B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | **PASS** | `2204FC` | `6204FCFFFFFF` | 3B | 1150.2 |
| TC-124 | 正向 | 写 DID 0x04FE Production mode (3B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | **PASS** | `2204FE` | `6204FE000000` | 3B | 1154.9 |
| TC-125 | 正向 | 写 DID 0x2B40 EOL Target Parameters (14B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | **PASS** | `222B40` | `622B400000000000000000000000000000` | 14B | 1171.2 |
| TC-126 | 正向 | 写 DID 0x2B42 FIM Enable Flag (1B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | **PASS** | `222B42` | `622B4203` | 1B | 1144.2 |
| TC-127 | 正向 | 写 DID 0x2B4A HBAConfig (3B, app解锁: NRC33锁态拒绝→写→回读→恢复原值) | **PASS** | `222B4A` | `622B4A000002` | 3B | 1169.3 |
| TC-128 | 时序与持久性 | NVM 复位持久性校验：写 DID 0x04FC Production mode deactive → 11 01 复位重启 → 回读确认持久 → 恢复原值（末尾执行） | **PASS** | `2204FC` | `6204FCFFFFFF` | 3B | 6160.5 |

### 0x31 例程控制 (RoutineControl)

| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |
| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |
| TC-129 | NRC | NRC 0x7F：RID 0x8510 EOL Calibration 默认会话拒绝 (7F 31 7F) | **FAIL** | `3101851000` | `7F3131` | 期望前缀 7F317F，实际 7F3131 | 240.2 |
| TC-130 | NRC | NRC 0x7F：RID 0x8511 Aftermarket Calibration 默认会话拒绝 (7F 31 7F) | **FAIL** | `3101851100` | `7F3131` | 期望前缀 7F317F，实际 7F3131 | 239.8 |
| TC-131 | NRC | NRC 0x7F：RID 0x0203 Check Programming Preconditions 默认会话拒绝 (7F 31 7F) | **FAIL** | `31010203` | `7F3131` | 期望前缀 7F317F，实际 7F3131 | 241.2 |
| TC-132 | NRC | NRC 0x13（最小长度）：短包 31 / 31 01 / 31 01 02 -> 7F 31 13 | **PASS** | `310102` | `7F3113` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 610.5 |
| TC-133 | NRC | NRC 0x12：不支持的子功能 (31 7F 02 03 -> 7F 31 12) | **PASS** | `317F0203` | `7F3112` | NRC 0x12 (subFunctionNotSupported) | 365.6 |
| TC-134 | NRC | NRC 0x31：不支持的 RID (31 01 FF FE -> 7F 31 31) | **PASS** | `3101FFFE` | `7F3131` | NRC 0x31 (requestOutOfRange) | 522.9 |
| TC-135 | NRC | NRC 0x33：RID 0x8510 EOL Calibration 扩展会话未解锁拒绝 (7F 31 33) | **PASS** | `3101851000` | `7F3133` | NRC 0x33 (securityAccessDenied) | 367.0 |
| TC-136 | NRC | NRC 0x33：RID 0x8511 Aftermarket Calibration 扩展会话未解锁拒绝 (7F 31 33) | **PASS** | `3101851100` | `7F3133` | NRC 0x33 (securityAccessDenied) | 365.1 |
| TC-137 | NRC | NRC 0x13（总长度）：长包 31 01 0203 00 -> 7F 31 13 | **PASS** | `3101020300` | `7F3113` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 376.0 |
| TC-138 | NRC | NRC 0x24：未 Start 直接查询例程结果 (31 03 8510 -> 7F 31 24) | **PASS** | `31038510` | `7F3124` | NRC 0x24 (requestSequenceError) | 522.2 |
| TC-139 | NRC | NRC 0x22：例程执行前提条件不满足 | **SKIP** | `` | `` | 需构造例程前提条件不满足的外部信号状态 | 0.0 |
| TC-140 | NRC | NRC 0x72：例程执行/写 NVM 失败 (GeneralProgrammingFailure) | **SKIP** | `` | `` | 需硬件故障注入，常规台架不触发 | 0.0 |
| TC-141 | 正向 | RID 0x8510 EOL Calibration (0x31 01) 正向执行 | **SKIP** | `` | `` | 涉及摄像头硬件标定动作，默认关闭；台架需测标定时可开启 | 0.0 |
| TC-142 | 正向 | RID 0x8510 EOL Calibration (0x31 03) 正向执行 | **SKIP** | `` | `` | 涉及摄像头硬件标定动作，默认关闭；台架需测标定时可开启 | 0.0 |
| TC-143 | 正向 | RID 0x8511 Aftermarket Calibration (0x31 01) 正向执行 | **SKIP** | `` | `` | 涉及摄像头硬件标定动作，默认关闭；台架需测标定时可开启 | 0.0 |
| TC-144 | 正向 | RID 0x8511 Aftermarket Calibration (0x31 03) 正向执行 | **SKIP** | `` | `` | 涉及摄像头硬件标定动作，默认关闭；台架需测标定时可开启 | 0.0 |
| TC-145 | 正向 | RID 0x0203 Check Programming Preconditions (0x31 01) 正向执行 | **PASS** | `31010203` | `71010203` | 4B | 373.0 |

### 0x36/0x37/0x38 传输服务 (Transfer/FileTransfer)

| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |
| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |
| TC-146 | NRC | NRC 0x7F：刷写传输服务 (0x36/0x37/0x38) 在扩展会话拒绝 | **FAIL** | `360100` | `7F3611` | 期望前缀 7F367F，实际 7F3611 | 603.7 |
| TC-147 | NRC | NRC 0x70/0x71/0x72/0x73：刷写传输过程异常 NRC（Bootloader 编程会话专用） | **SKIP** | `` | `` | 需在 Bootloader 编程会话下按完整刷写流程测试 | 0.0 |

### 0x3E 在线保持 (TesterPresent)

| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |
| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |
| TC-148 | NRC | NRC 0x13（最小长度）：短包 3E -> 7F 3E 13 | **PASS** | `3E` | `7F3E13` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 114.5 |
| TC-149 | NRC | NRC 0x12：不支持的子功能 (3E 01 -> 7F 3E 12) | **PASS** | `3E01` | `7F3E12` | NRC 0x12 (subFunctionNotSupported) | 124.1 |
| TC-150 | NRC | NRC 0x13（总长度）：长包 3E 00 00 -> 7F 3E 13 | **PASS** | `3E0000` | `7F3E13` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 127.0 |
| TC-151 | 功能寻址 | TesterPresent 功能寻址 (0x7DF 3E 00 -> 7E 00) | **PASS** | `3E00` | `7E00` | 2B | 123.4 |
| TC-152 | 抑制肯定响应 | SPRMIB 抑制肯定响应（物理 3E 80 & 功能寻址 3E 80 均无回复） | **PASS** | `3E80` | `` | 按预期无响应 | 708.3 |
| TC-153 | 正向 | TesterPresent 物理寻址正响应 (3E 00 -> 7E 00) | **PASS** | `3E00` | `7E00` | 2B | 120.6 |

### 0x85 控制 DTC 设置 (ControlDTCSetting)

| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |
| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |
| TC-154 | NRC | NRC 0x7F：默认会话禁止 0x85 控制 DTC 设置 (85 02 -> 7F 85 7F) | **FAIL** | `8502` | `7F857E` | 期望前缀 7F857F，实际 7F857E | 251.1 |
| TC-155 | NRC | NRC 0x13（最小长度）：短包 85 -> 7F 85 13 | **PASS** | `85` | `7F8513` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 363.0 |
| TC-156 | NRC | NRC 0x12：不支持的子功能 (85 7F -> 7F 85 12) | **PASS** | `857F` | `7F8512` | NRC 0x12 (subFunctionNotSupported) | 363.2 |
| TC-157 | NRC | NRC 0x13（总长度）：长包 85 01 00 -> 7F 85 13 | **PASS** | `850100` | `7F8513` | NRC 0x13 (incorrectMessageLengthOrInvalidFormat) | 361.5 |
| TC-158 | NRC | NRC 0x31：非法 DTCSettingControlOptionRecord 超范围 | **SKIP** | `` | `` | 仅在支持可选 DTCSettingControlOptionRecord 参数时适用 | 0.0 |
| TC-159 | NRC | NRC 0x22：控制 DTC 设置前提条件不满足 | **SKIP** | `` | `` | 需构造不允许关闭 DTC 设置的外部车辆条件 | 0.0 |
| TC-160 | 功能寻址 | 功能寻址 85 02 关闭与 85 01 开启恢复 | **PASS** | `8501` | `C501` | 2B | 482.9 |
| TC-161 | 抑制肯定响应 | SPRMIB 抑制肯定响应 (85 82 / 85 81 -> 无响应) | **PASS** | `8581` | `` | 按预期无响应 | 962.4 |
| TC-162 | 正向 | 扩展会话关闭/开启 DTC 设置 (85 02 -> C5 02, 85 01 -> C5 01) | **PASS** | `8501` | `C501` | 2B | 483.3 |

### 通用负响应与功能寻址抑制 (General NRC & Functional)

| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |
| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |
| TC-163 | NRC | NRC 0x11：物理寻址不支持的服务 (AA 01 -> 7F AA 11) | **PASS** | `AA01` | `7FAA11` | NRC 0x11 (serviceNotSupported) | 115.3 |
| TC-164 | 功能寻址 | 功能寻址 NRC 抑制校验（0x7DF 触发 NRC 11/12/31/7E/7F 均应静默无回复） | **PASS** | `8502` | `` | 按预期无响应 | 1677.8 |
