# ⚙️ RX E2E V3.1 导入 + A/R 核 FiMFID V0.0.2 导入 + FiMFID_EcuReset 降级策略 需求与设计说明文档

| 文档基础属性 | 内容说明 | 架构与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **功能模块名称** | Dem E2E 配置 / HCT IPC FiMFID 上报 / EVM EcuReset 降级 | **所属软件层级** | BSW (Dem) / 诊断集成层 (`hct_ipc_diag` / `evm_cfg` / `pdm_cfg`) |
| **文档状态** | 🟡 开发中 | **安全与质量要求** | MISRA C:2012 ｜ 零警告 |
| **模块负责人 / 作者** | Hua.Yao / Antigravity | **关联输入/输出** | 🔗 [F4CMC-129](https://jira.imotion.ai:7070/browse/F4CMC-129) ｜ 📑 [CMCRXJ6B-1416](https://jira.imotion.ai:7070/browse/CMCRXJ6B-1416) / [147](https://jira.imotion.ai:7070/browse/CMCRXJ6B-147) / [1417](https://jira.imotion.ai:7070/browse/CMCRXJ6B-1417) |

> **📝 变更记录**
> * `2026-12-01`｜Hua.Yao / Antigravity｜V1.0｜初版：三项关联需求整合设计（E2E V3.1 + FiMFID V0.0.2 + EcuReset 降级）

---

## 一、 概述 (Overview)

### 1.1 功能背景与目标

CMC_RX_J6B 一体机项目三项关联需求一并交付（`mcu_app_j6` / `cpj_cmc`，`develop` 分支）：

1. **CMCRXJ6B-147（E2E 导入 V3.1）**：导入 `IDC_EVM_Config_CMC_RX_V3.1_20261118.xlsx`，更新 Event 定义、Event↔DTC mapping、ECG、FiMFID 生成物（J6B 项目不改 `zos_msg`）。
2. **CMCRXJ6B-1416（故障码FiMFID 页签导入）**：导入 `CMC_RX：ZX&HCT 故障诊断A_R核交互规范_V0.0.2_20261201.xlsx` 的「故障码FiMFID」页签（76 项），对齐 `Ins1ch3`（GroupId `0x0103`，SubFunc `0x0001`，100ms 周期）R 核故障周期上报通道。
3. **CMCRXJ6B-1417（FiMFID_EcuReset 降级策略）**：当 `FiMFID_EcuReset == 1`（由 E2E V3.1 `DemEvent_ModuleMcu_Mapped_Wwdt1_CF` 触发）时，ECU 尝试异常重启（重启前 `Dem_Shutdown` + `NvMWriteAll` 记录 DTC 与重启次数），累计重启 3 次后仍无法恢复则不再重启；正常周期清零计数。

4. **CMCRXJ6B-1418（Dem Debug Mode）**：新增 DID `0x2A80`（`22/2E`，1B，扩展会话 + Imotion 解锁）与 RID `0x2A81`（`31 01 2A 81 event_id[2B] event_status[1B]`）；`g_demDebugMode_u8 == 0x01` 时在 `Dem_EventFHandling.c`（`RXPATCH P1`）拦截正常 `Dem_SetEventStatus`/`Dem_SetEventStatusWithMonitorData`，仅允许 `31 01 2A81` 通过 `Dem_SetEventStatus_Debug` 上报。

### 1.2 适用范围 (Scope)

* **适用控制器/平台**：CMC_RX_J6B 一体机（`02_Workspace_J6/src/mcu_app_j6/cpj_cmc`，preset `CMC/RX_C088/mcu/develop`）
* **范围边界**：
  * E2E V3.1 仅更新 `mcu_app_j6`，不修改 `zos_msg`（J6B 项目硬规则）。
  * `hct_ipc_diag` 仅更新 `Ins1ch3` 周期上报的 `ToHctFimFidTable`（73→76 项）及对应状态采集逻辑，`Ins3ch1` A 核上报映射表 `HctEventTable`（F4CMC-109）保持不变。

### 1.3 参考文档

| 编号 | 文档名称/链接 | 版本 | 关联内容 |
| :--- | :--- | :--- | :--- |
| R1 | [CMCRXJ6B-147](https://jira.imotion.ai:7070/browse/CMCRXJ6B-147) / [146](https://jira.imotion.ai:7070/browse/CMCRXJ6B-146) | V3.1 | `IDC_EVM_Config_CMC_RX_V3.1_20261118.xlsx` |
| R2 | [CMCRXJ6B-1416](https://jira.imotion.ai:7070/browse/CMCRXJ6B-1416) | V0.0.2 | `CMC_RX：ZX&HCT 故障诊断A_R核交互规范_V0.0.2_20261201.xlsx` |
| R3 | [CMCRXJ6B-1417](https://jira.imotion.ai:7070/browse/CMCRXJ6B-1417) | — | `FiMFID_EcuReset` 降级策略矩阵 |
| R4 | `docs/design/2026-10-30-F4CMC-70-rx-e2e-v3-import-d107-soc-version-did-design.md` | V1.0 | E2E V3.0 导入先例 |
| R5 | `docs/design/2026-11-17-F4CMC-109-rx-a-core-dtc-mapping-import-design.md` | V1.0 | `hct_ipc_diag` 基线 |
| R6 | `cpj_gac/evm_cfg/src/evm_cfg_fim_function.cpp` & `cpj_gac/pdm_cfg/t88/src/pdm_cfg_function.cpp` | — | `FiMFID_EcuReset` 降级参考实现 |

---

## 二、 架构与详细设计 (Architecture & Design)

### 2.1 E2E V3.1 导入（CMCRXJ6B-147）

1. **表格替换**：`cpj_cmc/tools/rx/e2e_dem/` 下删除 V3.0 xlsx，放入 `IDC_EVM_Config_CMC_RX_V3.1_20261118.xlsx`。
2. **V3.1 核心变更**（对比 V3.0）：
   * `PF_Event`：`IMOAcore` 去 DTC 映射（`0x658348` → `N.A`）；删除 7 个 `FiMFID_VDDIO_*` / `VDD_*` 列，新增 `FiMFID_HCT_FuSa_Voltage_Fault`。
   * `RCore_Event_d310`：5 个事件新增 `Pre_AvailableCondition_Action = Y` 与 `FiMFIDMapping`（`McuSystem`→`Fusa_MCU_BSW_Fault`、`PMIC`→`FuSa_PMIC_HWFault`、`Safetylib`→`FuSa_SafetyLib_Fault`、`Temperature`→`FuSa_Thermal_Shutdown`、`Voltage`→`KL30_OV_Fault`）；`DemEvent_ModuleMcu_Mapped_Wwdt1_CF` 映射 `FiMFID_EcuReset`。
   * `CPJ_Event_Net`：`EMS` 的 `ECG` 从 `ECG_NET_ACAN` 改为 `ECG_NET_EMS`。
   * `04_ECG`：`ECG_Voltage` 移除 `85 01` 并替换为 `EC_DiagStart`；新增 `ECG_NET_EMS`（`EC_VoltageNormal`、`EC_NetDiagStart_ACAN`、`EC_NetDiagStart_FRCAN`）。
3. **代码生成**：在 `10.0.13.10` 执行 `gen_e2e_dem.bat` 生成 Dem arxml、`Dem_PrjSpecificControl.c`、`evm_cfg_iSysFidCfg.cpp`、`evm_cfg_FidCfg.hpp`、`zx_sys_evm_cfg_fimcfg.hpp`，并同步 ISOLAR 生成产物到 `10.0.12.42`（注意保留 `PduR` 等既有 RXPATCH）。

### 2.2 故障码FiMFID V0.0.2 导入与 Ins1ch3 周期上报（CMCRXJ6B-1416）

V0.0.2「故障码FiMFID」页签共 **76 项**（`LENGTH_FIMFID_DATA` 73 → **76**），按三类数据源更新 `ToHctFimFidTableType`、`ToHctFimFidTable` 及 `updateFimFidToHct()`：

1. **Part 1 — EVM FiMFID（8 项）**：
   * `KL30_OV_Fault` (`0x44030001`) ← `m_EvmPf_FuncPermission.m_FiMFID_HCT_KL30_OV_Fault`
   * `KL30_UV_Fault` (`0x44030002`) ← `m_EvmPf_FuncPermission.m_FiMFID_HCT_KL30_UV_Fault`
   * `FuSa_PMIC_HWFault` (`0x44030003`) ← `m_EvmPf_FuncPermission.m_FiMFID_HCT_FuSa_PMIC_HWFault`
   * `Fusa_MCU_BSW_Fault` (`0x44090003`) ← `m_EvmPf_FuncPermission.m_FiMFID_HCT_Fusa_MCU_BSW_Fault`
   * `Fusa_IPCCom_TimeOut` (`0x44090004`) ← `m_EvmPf_FuncPermission.m_FiMFID_HCT_Fusa_IPCCom_TimeOut`
   * `FuSa_SafetyLib_Fault` (`0x44040005`) ← `m_EvmPf_FuncPermission.m_FiMFID_HCT_FuSa_SafetyLib_Fault`
   * `FuSa_Thermal_Shutdown` (`0x44090006`) ← `m_EvmPf_FuncPermission.m_FiMFID_HCT_FuSa_Thermal_Shutdown`
   * `FuSa_Voltage_Fault` (`0x44031001`) ← `m_EvmPf_FuncPermission.m_FiMFID_HCT_FuSa_Voltage_Fault`
2. **Part 2 — Dem DTC / Event（64 项）**：
   * 前 60 项（`0x44012001`..`0x44018007`）：均在 E2E V3.1 中有对应 DTC，通过 `DemCallbackDTCStatusChanged_User` 更新 `dtcMappingTable[]`（TF && !TNCTOC → 1，否则 0）。
   * 后 4 项温度事件（无 DTC，直接读 Dem Event 状态：`TF && !TNCTOC`）：
     * `DemEvent_TEMPERATURE_NTC_TEMP_AD_TOO_HIGH` (`0x0600007C`)
     * `DemEvent_TEMPERATURE_J6B_CMN_TS1_TOO_HIGH` (`0x0600007D`)
     * `DemEvent_TEMPERATURE_J6B_MCU_TS1_TOO_HIGH` (`0x0600007E`)
     * `DemEvent_TEMPERATURE_J6B_MCU_TS2_TOO_HIGH` (`0x0600007F`)
3. **Part 3 — RTE `MonFuncStateType`（4 项）**：
   * `Monitor_DrivingSysSts` (`0x44011004`) ← `(Mon_PP_functionSysfltState.ACCSysSts == 0) ? 0 : 1`
   * `Monitor_LDPSysSts` (`0x44011006`) ← `(Mon_PP_functionSysfltState.LDPSysSts == 0) ? 0 : 1`
   * `Monitor_FAEBSysSts` (`0x44011008`) ← `(Mon_PP_functionSysfltState.FAEBSysSts == 0) ? 0 : 1`
   * `Monitor_ICASysSts` (`0x44011017`) ← `(Mon_PP_functionSysfltState.ICASysSts == 0) ? 0 : 1`

### 2.3 FiMFID_EcuReset 降级策略（CMCRXJ6B-1417）

完全复用 `cpj_gac` 成熟框架与 `cpj_cmc` 既有 NvM 块 `NvMConf_NvMBlockDescriptor_SWC_NVM_ID_Z008_EcuResetNumber`：

```
CFimManager::run() (启动 10000ms 后: GetCounterValue(Rte_TickCounter) >= 10000u)
  └─> CFimFunction::fim_function_ecuResetHandle()
        ├─ 检查 CFimManager::getFimidEcuResetStatus() (m_FiMFID_EcuReset != 0)
        ├─ 读 NvM_Z008_EcuResetNumber；调用 pdm_set_ecu_reset_flag_v(PDM_ECU_ABNORMAL)
        └─ 若 E_READ_COMPLETED && l_EcuResetNum_u8 < 3 && !g_systemIssueResetFlagIsTrue：
             l_EcuResetNum_u8++ → 写回 Z008_EcuResetNumber → 置 g_systemIssueResetFlagIsTrue = true
               └─> idia CECUResetProcessing::l_ECUReset_cyclic() 自动执行：
                     Dem_Shutdown()（保存 DTC）→ Debounce → m_pdmImmediatelyNvMWriteAll() → ECU 复位
```

* 正常上电未触发 `FiMFID_EcuReset` 时，`pdm_get_ecu_reset_flag_enm() == PDM_ECU_NORMAL`，关机路径 `CPdmFunction::cleanEcuResetNumber()` 将 `Z008_EcuResetNumber` 清零。

### 2.4 Dem Debug Mode（CMCRXJ6B-1418）

* **模式控制（`22/2E 2A80`，1B）**：全局变量 `g_demDebugMode_u8`（默认 `0x00`），扩展会话 + Imotion 解锁；`0x00` 正常上报，`0x01` 开启调试隔离。
* **隔离与旁路（`Dem.h` / `Dem_EventFHandling.c` / `Dem_EnableCondition.c`，`/* <RXPATCH P1> */`）**：`g_demDebugMode_u8 != 0` 时，`Dem_SetEventStatus`、`Dem_SetEventStatusWithMonitorData`、`Dem_SetEnableCondition` 直接返回 `E_OK` 拦截正常调用；仅调试接口分别调用 `Dem_SetEventStatus_Debug` 与 `Dem_SetEnableCondition_Debug`。
* **模拟 Event 上报（`31 01 2A81`，3B 大端 `[event_id_2B, status_1B]`）**：`g_demDebugMode_u8 == 0` 返回 NRC `0x22`，校验 `1..DEM_EVENTID_COUNT` 与 `0x00..0x03`。
* **Enable Condition 读写（`22/2E 2A82`，32B，1 字节/EC）**：`22 2A82` 读 `Dem_GetEnableCondition(0..count-1)`；`2E 2A82` 在 `g_demDebugMode_u8 == 0` 返回 NRC `0x22`，字节 `> 0x01` 返回 NRC `0x31`，`mode == 0x01` 时调用 `Dem_SetEnableCondition_Debug` 设置各 EC 状态。

---

## 三、 修改点清单（附录）

| # | 仓库 | 文件 | 改动 |
| :--- | :--- | :--- | :--- |
| 1 | mcu_app_j6 | `cpj_cmc/tools/rx/e2e_dem/` | 新增 V3.1 xlsx，删 V3.0 两 xlsx |
| 2 | mcu_app_j6 | `cpj_cmc/autosar/rx/BswRta/...` + `evm_cfg/var/...` | E2E V3.1 生成产物 |
| 3 | mcu_app_j6 | `cpj_cmc/dia_cfg/var/.../hct_ipc_diag/` (`types.hpp`, `table.hpp`, `table.cpp`, `FaultMgr.cpp`) | 对齐 V0.0.2 故障码FiMFID（76 项） |
| 4 | mcu_app_j6 | `cpj_cmc/evm_cfg/` (`CMakeLists.txt`, `evm_cfg_fim_manager.hpp/cpp`, 新增 `evm_cfg_fim_function.hpp/cpp`) | 启用 `EVM_CFG_FIM_ECU_RESET_ENABLED` 与 `fim_function_ecuResetHandle` |
| 5 | mcu_app_j6 | `cpj_cmc/pdm_cfg/rx/src/pdm_cfg_function.cpp` | 实现 `cleanEcuResetNumber()` |
| 6 | mcu_app_j6 | `Dem.h`, `Dem_EventFHandling.c`, `Dem_EnableCondition.c`, `ov_dia_0x22/0x2e/0x31`, `ov_dia_did_lookup_table.cpp` | 实现 Dem Debug Mode（`22/2E 2A80`、`31 01 2A81`、`22/2E 2A82`） |
