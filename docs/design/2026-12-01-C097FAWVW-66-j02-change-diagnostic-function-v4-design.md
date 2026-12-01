# ⚙️ J02 Change Diagnostic Function V4 需求与设计说明文档

| 文档基础属性 | 内容说明 | 架构与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **功能模块名称** | J02 诊断功能变更第四批次（7 个 NVM Block + 11 个新增 DID） | **所属软件层级** | BSW (NvM / Fee / Dcm) + PDM / ov_dia |
| **文档状态** | 🟢 开发中 | **安全与质量要求** | QM ｜ GHS 编译零新增警告 |
| **模块负责人 / 作者** | @Hua.Yao | **关联输入/输出** | 📑 C097FAWVW-66（关联 11 张 C097FAWVWREQ） ｜ 📊 `J02_NVM_List.xlsx`、`UDS_Diagnostic_Questionnaire_J02.xlsx` |

> **📝 变更记录**
> * `2026-12-01`｜@Hua.Yao｜V1.0｜完成 7 个 NVM Block 建模与 11 个 DID 配置/实现设计（承接 V3 C097FAWVW-39）

---

## 一、 概述 (Overview)

### 1.1 功能背景与目标

* **业务背景**：J02（FAWVW C097）诊断功能按客户诊断规范迭代。前序 V1（C097FAWVW-24）、V2（C097FAWVW-38）、V3（C097FAWVW-39）已完成基础识别 DID、安全访问延时、mode DID、Dem 快照/扩展数据与 CanTP 时序。本批次（V4）补齐客户需求树中剩余 11 个未配置的 DID（导致 27 条自动化测试单 Failed）。
* **核心目标**：
  1. **NvM / PDM**：通过 `Nvm_AutoGen` 新增 7 个 NVM Block（`Pdm_Z015` ~ `Pdm_Z021`，合计 51 字节，全部立即写 `iPdm_ReadWriteImmediately`），支撑 7 个 NVM DID 的持久化读写。
  2. **Dcm / ov_dia**：通过 `Dcm_AutoGen` 更新问卷，新增全部 11 个 DID（7 个 NvmDid + 4 个 DynamicDid），其中 4 个动态测量 DID（`0x2B50~0x2B53`）直接复用 V3 已实现的 `Dcm_DemGetSRData_SR_*` 采集回调。
  3. **双分支交付**：先在 `develop` 完成生成、编译与台架验证，再 cherry-pick 交付至 `release/FAWVW/J02_C097/DV`。
* **设计原则**：
  1. **表驱动生成**：NVM 配置以 `J02_NVM_List.xlsx` 为真源（经 `Nvm_AutoGen`），DID 配置以 `UDS_Diagnostic_Questionnaire_J02.xlsx` 为真源（经 `Dcm_AutoGen`），问卷同步维护工具副本与仓库副本。
  2. **先 NvM 后 Dcm**：先运行 `Nvm_AutoGen` 生成 `pdm_cfg.h` 与 NvM/Fee ARXML，再运行 `Dcm_AutoGen` 让 `gen_did_code.py` 完成 `pdm_cfg.h` 宏与长度校验并生成 0x22/0x2E handler。
  3. **无冗余复制**：`0x2B50~0x2B53` 的 `$22` ReadHandler 复用 V3 `evm_cfg_freezeframe_data.cpp` 回调，保证 `$22` 与 `$19 04` 快照口径一致。

### 1.2 适用范围 (Scope)

* **适用控制器/平台**：FAWVW C097 / J02（J6 平台，`mcu_app_j6_v2` 仓库 `cpj_fawvw/veh_j02`）。
* **核心职责**：7 个 NVM Block 定义与生成、11 个 DID 问卷定义与生成、4 个动态 DID 读回调接线、`gen_did_code.py` `NVM_BLOCK_MAP` 扩充。
* **范围边界（用户 2026-12-01 确认）**：
  * **不做业务联动**：`0x2B42`（FIM Enable Flag）、`0x04FE`（Production mode）、`0x04FC`（Production mode deactive）及全部 7 个 NVM Block 均暂不接入下游业务模块（不联动 `0x019C` / FIM / HBA / 标定 8510/8511 / `BDU_ProdModActvnSts` 总线检测），仅实现标准 UDS `$22`/`$2E` 与 NVM 存储接口。
  * **不改动 `version_did` 与 `zos_msg` 仓库**。

### 1.3 术语与缩略语

| 缩略语/术语 | 全称 | 本文中含义 |
| :--- | :--- | :--- |
| PDM | Persistent Data Management | 平台非易失数据管理适配层，封装 NvM Block 读写（`Pdm_Zxxx`） |
| NvmDid | NVM Data Identifier | 问卷 Data Source 类型，由 `gen_did_code.py` 映射 `NVM_BLOCK_MAP` 自动生成 `$22`/`$2E` NVM 读写代码 |
| DynamicDid | Dynamic Data Identifier | 问卷 Data Source 类型，运行时动态采集（本批次 `0x2B50~0x2B53`） |
| Level1 / Level2 / iMotion | Security Level | Level1 = App 解锁（27 03/04）；Level2 = Boot 解锁（27 11/12）；iMotion = 研发解锁（27 61/62） |

### 1.4 参考文档

| 编号 | 文档名称/链接 | 版本 | 关联内容 |
| :--- | :--- | :--- | :--- |
| R1 | JIRA Story C097FAWVW-66 及 11 张需求单（REQ-730/731/732/735/736/737/738/1401/1402/1403/1404） | — | 本批次需求规格与默认值定义 |
| R2 | `docs/design/2026-11-12-C097FAWVW-24-j02-change-did-function-design.md` | V1.0 | J02 Nvm/Dcm 生成链、BSW 生成物收敛策略（ADR-3）、`NVM_RB_EXPLICIT_SYNC_READ_WITH_CONST` 保留规则（ADR-4） |
| R3 | `docs/design/2026-11-26-C097FAWVW-38-j02-change-diagnostic-function-v2-design.md` | V1.0 | J02 双分支问卷同步规则（ADR-5）、patch 标记管理 |
| R4 | `docs/design/2026-11-27-C097FAWVW-39-j02-change-diagnostic-function-v3-design.md` | V1.0 | `0x2B50~0x2B53` 数据采集与位打包实现（`evm_cfg_freezeframe_data.cpp`） |
| R5 | `.claude/references/autosar-code-generation.md` | — | 10.0.13.10 远程生成流程、ISOLAR BSW 收敛规则、问卷副本同步规则 |

### 1.5 设计约束与假设

* **技术约束**：
  * AUTOSAR 代码生成一律在 `10.0.13.10` 执行，产物经 `scp` 同步到 `10.0.12.42` 编译提交；`Y:` 盘禁止执行 git 或写源码。
  * ISOLAR BSW 重生成会覆盖全套 BswRta，须按 R2 ADR-3/ADR-4 与 R5 §1.5 收敛产物：仅保留 NvM/Fee/Dcm/PDM/dia_cfg 目标改动，恢复无关模块，确保 `NvM_Cfg.h` 中 `NVM_RB_EXPLICIT_SYNC_READ_WITH_CONST = STD_ON` 不被回退。
  * `ov_dia_0x22_read_data_by_identifier_handler.cpp` 中手工实现的 `0x2B50~0x2B53` 读函数须包裹 `<J02PATCH P7>`（已有最大编号 P6），防止后续重生成丢失。
* **外部假设**：
  * `0x2B42` 默认值按需求单 `REQ-1404` 取 `0x03`、`0x04FC` 默认值按需求单 `REQ-1402` 取 `0xFFFFFF`（已于 2026-12-01 与用户确认）。
  * `Dcm_DemGetSRData_SR_*` 回调已通过 V3 编译与台架验证，具备 `extern "C"` 符号可直接调用。
* **假设的验证方式**：10.0.12.42 GHS 编译通过 + J6 刷写 + `DiagnosticTester` 自动化读取/写入/掉电重启持久性验证 + 用户台架确认。

---

## 二、 架构设计与模块间交互 (Architecture & Interaction)

### 2.1 模块依赖关系与调用链

* **配置生成链**：
  ```text
  Step 1: J02_NVM_List.xlsx (+Z015..Z021)
            ──Nvm_AutoGen.py (--config j02, on 10.0.13.10)──▶
            pdm_cfg.h / pdm_cfg_dataitem_config.cpp / pdm_cfg_BswAdapter.c/.h
            + J6B_NvM_EcucValues.arxml + Fee/NvM BSW 生成物

  Step 2: UDS_Diagnostic_Questionnaire_J02.xlsx (+11 DIDs) + gen_did_code.py (NVM_BLOCK_MAP)
            ──Dcm_AutoGen.py (--config j02, on 10.0.13.10)──▶
            ov_dia_did_lookup_table.cpp
            + ov_dia_0x22_read_data_by_identifier_handler.hpp/.cpp
            + ov_dia_0x2e_write_data_by_identifier_handler.hpp/.cpp
            + J6B_Dcm_EcucValues.arxml + Dcm BSW 生成物
  ```
* **运行时调用链**：
  * **7 个 NvmDid（`$22` / `$2E`）**：`Tester` ➡️ `Dcm` ➡️ `ov_dia_did_lookup_table`（会话/安全门控） ➡️ `gType_ov_dia_DID_ReadHandler_0xXXXX` / `WriteHandler_0xXXXX` ➡️ `idiaIdBasedReadWrite(NvMConf_NvMBlockDescriptor_SWC_NVM_ID_Z01x_...)` ➡️ `iPdm` ➡️ `NvM / Fee`
  * **4 个 DynamicDid（`$22`）**：`Tester` ➡️ `Dcm` ➡️ `ov_dia_did_lookup_table` ➡️ `gType_ov_dia_DID_ReadHandler_0x2B5x` ➡️ `evm::Dcm_DemGetSRData_SR_*`（`evm_cfg_freezeframe_data.cpp`） ➡️ `GetVoltValue` / `g_CAN0_*_st`

### 2.2 接口规范定义 (APIs & Callouts)

| 接口类型 | 函数原型 / 接口名称 | 输入/输出 | 核心职责与调用时机 |
| :--- | :--- | :--- | :--- |
| **DID Read (NvmDid ×7)** | `gType_ov_dia_DID_ReadHandler_0x2B40/2B21/2B20/04FE/04FC/2B4A/2B42(...)` | 输出对应长度字节 | 由 `gen_did_code.py` 自动生成，调用 `idiaIdBasedReadWrite(E_DIA_READ_REQUEST)` 读对应 `Z015~Z021` |
| **DID Write (NvmDid ×5)** | `gType_ov_dia_DID_WriteHandler_0x2B40/04FE/04FC/2B4A/2B42(...)` | 输入对应长度字节 | 由 `gen_did_code.py` 自动生成，调用 `gType_ov_dia_DID_WriteHandler(E_DIA_WRITE_REQUEST)` 立即写 `Z015~Z019` |
| **DID Read (DynamicDid ×4)** | `gType_ov_dia_DID_ReadHandler_0x2B50/2B51/2B52/2B53(...)` | 输出 2/2/3/5B | `<J02PATCH P7>` 复用 V3 `Dcm_DemGetSRData_SR_*` 回调 |
| **复用的 EVM 回调** | `Dcm_DemGetSRData_SR_Supply_Voltage` / `SR_Vehicle_Speed` / `SR_Odometer_Reserved` / `SR_Odometer_Mileage` / `SR_Date_Time_TimeStamp` / `SR_Date_Time_Second` | `uint8* Buffer` | `evm_cfg_freezeframe_data.cpp` 既有 `extern "C"` 接口，按大端写入目标缓冲区 |

### 2.3 并发与调度上下文

| 接口 / 共享资源 | 执行上下文 | 临界区保护方式 | 备注 |
| :--- | :--- | :--- | :--- |
| `0x22` / `0x2E` Handler | Dcm 任务上下文（`Dcm_MainFunction` 链路） | NVM 读写由 `idiaIdBasedReadWrite` + pending 轮询保证；总线信号读单值原子 | 与既有 J02 DID 实现完全一致 |
| `NvM` Block RAM Mirror | `Pdm_Z015..Z021_Ram` | NvM/Fee 栈内管理 | `iPdm_ReadWriteImmediately` 保证 `$2E` 落盘后再返回正响应 |

### 2.4 初始化时序

* 新增 `Pdm_Z015` ~ `Pdm_Z021` 均配置 `Select Block For Read All = true`、`Select Block For Write All = true`，上电阶段由 `NvM_ReadAll` 自动从 Fee 加载；若首次刷写/未写入过（CRC/Block 无效），NvM 自动加载 `ROM Block` 初始值（`Init Value`）。

---

## 三、 核心配置与参数规则 (Core Logic & Parameters)

### 3.1 NVM Block 清单（`J02_NVM_List.xlsx` → V2.0）

现有 `Z001 ~ Z014` 保持不变，新增 `Z015 ~ Z021`（全部 `ReadAll=true, WriteAll=true, Priority=127, User=DID, iPdm_ReadWriteImmediately`）：

| Index | Block Name | Length (B) | Init Value (Hex) | 对应 DID | 关联需求单 |
| :---: | :--- | :---: | :--- | :---: | :--- |
| 15 | `Pdm_Z015_EolTargetParameters` | 14 | `ALL-00` | `0x2B40` | C097FAWVWREQ-730 |
| 16 | `Pdm_Z016_FimEnableFlag` | 1 | `03` | `0x2B42` | C097FAWVWREQ-1404 |
| 17 | `Pdm_Z017_HbaConfig` | 3 | `00 00 02` | `0x2B4A` | C097FAWVWREQ-1403 |
| 18 | `Pdm_Z018_ProductionMode` | 3 | `00 00 00` | `0x04FE` | C097FAWVWREQ-1401 |
| 19 | `Pdm_Z019_ProductionModeDeactive` | 3 | `FF FF FF` | `0x04FC` | C097FAWVWREQ-1402 |
| 20 | `Pdm_Z020_AftermarketCalibStatus` | 15 | `ALL-00` | `0x2B20` | C097FAWVWREQ-732 |
| 21 | `Pdm_Z021_EolCalibStatus` | 15 | `ALL-00` | `0x2B21` | C097FAWVWREQ-731 |

### 3.2 诊断问卷 DID List 变更（`UDS_Diagnostic_Questionnaire_J02.xlsx` V1.6 → V1.7）

新增 11 行（`Default Session`、`Programming Session`、`Extended Session`、`Locked`、`Boot(Level2)`、`App(Level1)`、`iMotion` 严格对齐 11 张需求单）：

| DID | Name | $22 | $2E | Data Type | Data Source | Default Value | Len | Def | Prog | Ext | Locked | L2 (Boot) | L1 (App) | iMotion | NVM |
| :---: | :--- | :---: | :---: | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `0x04FC` | Production mode deactive | Yes | Yes | Hex | NvmDid | `0xFFFFFF` | 3 | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:Y | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:Y | 22:Y 2E:Y | Yes |
| `0x04FE` | Production mode | Yes | Yes | Hex | NvmDid | `0x000000` | 3 | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:Y | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:Y | 22:Y 2E:Y | Yes |
| `0x2B20` | Aftermarket calibration status | Yes | No | Hex | NvmDid | — | 15 | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:N | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:N | 22:Y 2E:N | Yes |
| `0x2B21` | EOL calibration status | Yes | No | Hex | NvmDid | — | 15 | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:N | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:N | 22:Y 2E:N | Yes |
| `0x2B40` | EOL Target Parameters | Yes | Yes | Unsigned | NvmDid | `0x00` | 14 | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:Y | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:Y | 22:Y 2E:Y | Yes |
| `0x2B42` | FIM Enable Flag | Yes | Yes | Hex | NvmDid | `0x03` | 1 | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:Y | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:Y | 22:Y 2E:Y | Yes |
| `0x2B4A` | HBAConfig | Yes | Yes | Unsigned | NvmDid | `0x000002` | 3 | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:Y | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:Y | 22:Y 2E:Y | Yes |
| `0x2B50` | Supply voltage | Yes | No | Unsigned | DynamicDid | — | 2 | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:N | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:N | 22:Y 2E:N | No |
| `0x2B51` | Vehicle Speed | Yes | No | Unsigned | DynamicDid | — | 2 | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:N | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:N | 22:Y 2E:N | No |
| `0x2B52` | Odometer | Yes | No | Unsigned | DynamicDid | — | 3 | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:N | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:N | 22:Y 2E:N | No |
| `0x2B53` | Date&Time | Yes | No | Unsigned | DynamicDid | — | 5 | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:N | 22:Y 2E:N | 22:N 2E:N | 22:Y 2E:N | 22:Y 2E:N | No |

> 权限组合校验：5 个可写 DID 的读安全组合为 `E_DIA_SECLEVEL_LOCK_NORMAL_DEVELOPMENT_UNLOCK`，写安全组合为 `E_DIA_SECLEVEL_NORMAL_DEVELOPMENT_UNLOCK`，均在 `VALID_SEC` 及 `ov_dia_did_lookup_table.hpp` 已有定义中，无需扩充枚举。

---

## 四、 模块详细设计 (Detailed Design)

### 4.1 修改点清单

| 子模块 / 文件 | 改动方式 | 说明 |
| :--- | :--- | :--- |
| `cpj_fawvw/veh_j02/pdm_cfg/Pdm_Script/J02_NVM_List.xlsx` | 手工脚本 | 新增 `Z015 ~ Z021` 7 行 + History V2.0 |
| `cpj_fawvw/veh_j02/pdm_cfg/` + `autosar/BswRta/.../NvM,Fee` | `Nvm_AutoGen` | 生成 `pdm_cfg.h`、`pdm_cfg_dataitem_config.cpp`、`pdm_cfg_BswAdapter.c/.h`、NvM/Fee 配置与 ARXML（恢复 `NVM_RB_EXPLICIT_SYNC_READ_WITH_CONST = STD_ON`） |
| `tools/autosar_gen/Dcm_AutoGen/Dcm_AutoGen_User/gen_did_code.py` | 手工 | `NVM_BLOCK_MAP` 增加 7 个新 DID → `Z015~Z021` 映射 |
| `cpj_fawvw/veh_j02/dia_cfg/doc/UDS_Diagnostic_Questionnaire_J02.xlsx` + tools 副本 | 手工脚本 | DID List 新增 11 行 + History V1.7（DV 同步保留 0x11 差异行） |
| `cpj_fawvw/veh_j02/dia_cfg/` + `autosar/BswRta/.../Dcm` | `Dcm_AutoGen` | 重新生成 lookup table、0x22/0x2E handler 及 Dcm ARXML/BSW 配置 |
| `cpj_fawvw/veh_j02/dia_cfg/src/0x22/ov_dia_0x22_read_data_by_identifier_handler.cpp` | `<J02PATCH P7>` | 4 个动态 DID 复用 `evm_cfg_freezeframe_data.cpp` 的 `Dcm_DemGetSRData_SR_*` |

### 4.2 4 个动态 DID 的 ReadHandler 实现（`<J02PATCH P7>`）

在 `ov_dia_0x22_read_data_by_identifier_handler.cpp` 中声明并调用 V3 既有 `extern "C"` 回调（`evm_cfg_freezeframe_data.cpp` 定义于 `namespace evm { extern "C" { ... } }`，C 链接符号全局唯一）：

```cpp
/* <J02PATCH P7> C097FAWVWREQ-735/736/737/738: reuse V3 Dem snapshot callbacks */
extern "C" {
    Std_ReturnType Dcm_DemGetSRData_SR_Supply_Voltage(uint8* Buffer);
    Std_ReturnType Dcm_DemGetSRData_SR_Vehicle_Speed(uint8* Buffer);
    Std_ReturnType Dcm_DemGetSRData_SR_Odometer_Reserved(uint8* Buffer);
    Std_ReturnType Dcm_DemGetSRData_SR_Odometer_Mileage(uint8* Buffer);
    Std_ReturnType Dcm_DemGetSRData_SR_Date_Time_TimeStamp(uint8* Buffer);
    Std_ReturnType Dcm_DemGetSRData_SR_Date_Time_Second(uint8* Buffer);
}
/* </J02PATCH P7> */
```

各 ReadHandler 处理逻辑：
- `0x2B50`（2B）：`(void)Dcm_DemGetSRData_SR_Supply_Voltage(f_readDataBuffer_u8_p); return idia::E_DID_OK;`
- `0x2B51`（2B）：`(void)Dcm_DemGetSRData_SR_Vehicle_Speed(f_readDataBuffer_u8_p); return idia::E_DID_OK;`
- `0x2B52`（3B）：`Dcm_DemGetSRData_SR_Odometer_Reserved(&f_readDataBuffer_u8_p[0]); Dcm_DemGetSRData_SR_Odometer_Mileage(&f_readDataBuffer_u8_p[1]); return idia::E_DID_OK;`
- `0x2B53`（5B）：`Dcm_DemGetSRData_SR_Date_Time_TimeStamp(&f_readDataBuffer_u8_p[0]); Dcm_DemGetSRData_SR_Date_Time_Second(&f_readDataBuffer_u8_p[4]); return idia::E_DID_OK;`

---

## 五、 异常处理、容错与安全机制 (Error Handling & Safety)

| 异常/边界场景 | 潜在风险 | 防御与降级策略 |
| :--- | :--- | :--- |
| 未解锁 / 错误会话下调用 `$2E` | 未授权篡改 NVM 参数 | 由 `ov_dia_did_lookup_table` 生成门控拦截（Default 会话拒绝 NRC 0x31/0x7F；Locked 拒绝 NRC 0x33；只读 DID 调 `$2E` 拒绝 NRC 0x31） |
| `$2E` 写入长度不匹配 | 缓冲区越界 | Dcm/ov_dia 长度表严格按 `DID_LENGTH_0xXXXX` 校验，不匹配返回 NRC 0x13 |
| ISOLAR BSW 重生成覆盖未标记手改 | 编译失败或功能回退（如 `NVM_RB_EXPLICIT_SYNC_READ_WITH_CONST` 回退 STD_OFF） | 生成后严格按 `git diff --stat` 收敛至目标模块（NvM/Fee/Dcm），核查并保留 `STD_ON` |
| `0x2B50~0x2B53` 总线未收帧 | 读出未初始化垃圾值 | 复用 V3 `evm_cfg_freezeframe_data.cpp` 防御逻辑（车速未更新返 `0xFFFF`，电压钳位 0~250，时间字段边界钳位） |

---

## 六、 验证、测试与集成要求 (Verification & Integration)

### 6.1 资源消耗与性能基线

| 指标 | 预算/基线 | 测量方法 |
| :--- | :--- | :--- |
| NVM / Fee 占用 | 新增 7 个 Block 共 51 字节用户数据 + Fee 头开销 | 检查 Fee 块分配表与编译 map 文件 |
| 编译 | GHS 零错误、零新增警告 | 10.0.12.42 `imobuilder build mcu_app_j6_v2 -r -x parking_dr uper_app` |

### 6.2 验收标准

- [ ] `Nvm_AutoGen` + `Dcm_AutoGen` 在 `10.0.13.10` 成功执行，BSW 生成物按 §1.5 收敛，无无关模块污染
- [ ] `develop` 分支编译通过（BUILD_EXIT=0）
- [ ] 刷写固件后 `DiagnosticTester` 自动化用例覆盖全部 11 个 DID：
  - 7 个 NVM DID 初始默认值读回与需求单一致（`2B40` 全 0、`2B42`=`03`、`2B4A`=`000002`、`04FE`=`000000`、`04FC`=`FFFFFF`、`2B20`/`2B21` 全 0）
  - 5 个可写 DID：未解锁 `$2E` 拒 NRC 0x33；Level1 解锁后 `$2E` 写入 → 读回生效 → 断电重启后仍保持写入值 → 写回恢复默认值
  - 2 个只读标定 DID & 4 个动态 DID：默认/扩展会话 `$22` 正常返回预期字节长度（15/15/2/2/3/5B）；`$2E` 拒绝
- [ ] 用户台架手动验证确认通过
- [ ] `release/FAWVW/J02_C097/DV` 分支 cherry-pick 无误并同步提交双 PR

---

## 附录A：需求追溯矩阵

| 需求编号 | DID | 需求摘要 | 设计章节 | 验证 |
| :--- | :---: | :--- | :--- | :--- |
| C097FAWVWREQ-730 | 0x2B40 | EOL Target Parameters (14B NVM) | §3.1 (`Z015`) / §3.2 | §6.2 |
| C097FAWVWREQ-731 | 0x2B21 | EOL calibration status (15B NVM) | §3.1 (`Z021`) / §3.2 | §6.2 |
| C097FAWVWREQ-732 | 0x2B20 | Aftermarket calibration status (15B NVM) | §3.1 (`Z020`) / §3.2 | §6.2 |
| C097FAWVWREQ-735 | 0x2B50 | Supply voltage (2B Dynamic) | §3.2 / §4.2 | §6.2 |
| C097FAWVWREQ-736 | 0x2B51 | Vehicle Speed (2B Dynamic) | §3.2 / §4.2 | §6.2 |
| C097FAWVWREQ-737 | 0x2B52 | Odometer (3B Dynamic) | §3.2 / §4.2 | §6.2 |
| C097FAWVWREQ-738 | 0x2B53 | Date&Time (5B Dynamic) | §3.2 / §4.2 | §6.2 |
| C097FAWVWREQ-1401 | 0x04FE | Production mode (3B NVM) | §3.1 (`Z018`) / §3.2 | §6.2 |
| C097FAWVWREQ-1402 | 0x04FC | Production mode deactive (3B NVM) | §3.1 (`Z019`) / §3.2 | §6.2 |
| C097FAWVWREQ-1403 | 0x2B4A | HBAConfig (3B NVM) | §3.1 (`Z017`) / §3.2 | §6.2 |
| C097FAWVWREQ-1404 | 0x2B42 | FIM Enable Flag (1B NVM) | §3.1 (`Z016`) / §3.2 | §6.2 |

## 附录B：设计决策记录 (ADR 摘要)

| # | 决策 | 备选方案 | 选择理由 |
| :--- | :--- | :--- | :--- |
| 1 | 7 个 NVM DID 新建独立块 `Z015~Z021` | 复用旧模板残留块 `Z005`/`Z010` | 避免长度/默认值/旧引用冲突，命名清晰且总增容仅 51B |
| 2 | `0x2B42` 默认值 `0x03`、`0x04FC` 默认值 `0xFFFFFF` | 按旧测试单 `0x04` / `0x000000` | 用户明确以 JIRA 需求单为权威输入（2026-12-01 确认） |
| 3 | 7 个 NVM Block 暂不做业务联动 | 联动 `0x019C` / FIM / HBA / 标定模块 | 用户明确本批次无业务关联，保持边界干净、降低风险 |
| 4 | `0x2B50~0x2B53` `$22` 直接调用 V3 `Dcm_DemGetSRData_SR_*` | 在 `ov_dia_0x22` 重写一套采集代码 | 零重复实现，保证 `$22` 与 `$19 04` 快照读值完全一致 |

## 附录C：开放问题 (Open Issues)

| # | 问题描述 | 影响 | 责任方 | 跟踪截止时间 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | 测试单 `REQ-1363`（2B42 基线写 `04`）与 `REQ-1375`（04FC 基线写 `000000`）与 JIRA 需求单默认值不一致 | 回归测试时测试单预期值需同步更新 | 测试 / 需求方（zane.zhang） | 阶段 5 通知报告人时同步知会 |
