# ⚙️ RX Dem 快照 DID 0x15A2 温度源切换（F4CMC-142 / CMCRXJ6B-42 修订）设计说明文档

| 文档基础属性 | 内容说明 | 架构与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **功能模块名称** | Dem 快照环境数据 SR 数据源（evm_cfg 应用层） | **所属软件层级** | 应用层（EVM）/ Dem SR 回调 |
| **文档状态** | 🟡 待评审 | **安全与质量要求** | MISRA C:2012 ｜ 零警告 |
| **模块负责人 / 作者** | Hua.Yao / Claude | **关联输入/输出** | 📑 [CMCRXJ6B-42](https://jira.imotion.ai:7070/browse/CMCRXJ6B-42)（2026-12-08 修订）｜ 📦 [F4CMC-142](https://jira.imotion.ai:7070/browse/F4CMC-142) |

> **📝 变更记录**
> * `2026-12-08`｜Hua.Yao / Claude｜V1.0｜初版：快照 0x15A2 byte0~1/byte2~3 温度源由 NTC ADC 通道切换为 DID 0xD102/0xD199 定义值
> * `2026-12-08`｜Hua.Yao / Claude｜V1.1｜追加：修正 0x15A2 byte4 车外温度 / byte5~6 车速两处 DBC 转换因子错误（F4CMC-114 遗留）

> 本需求为 evm_cfg 单文件小改动（DEXT 配置与序列化端零变化），按模板精简规则省略部分小节，追溯见 JIRA。

---

## 一、 概述 (Overview)

### 1.1 功能背景与目标

* **业务背景**：CMCRXJ6B-42（Snapshot Data List）2026-12-08 修订：0x15A2 byte0~1 温度源改为 DID 0xD102（J6B 内部温度）、byte2~3 改为 DID 0xD199（相机温度），转换关系同对应 DID 定义。原实现（F4CMC-114 / PR #2178，2026-11-20 合并 develop）使用 NTC ADC 通道（`get_ntc_temperature(NTC_TEMP_CH2/CH3)`，TMON_SYS1/AN20、TMON_SYS2/AN21），代码内遗留 `TODO(F4CMC-100): confirm NTC channel mapping`——本次修订直接取消 NTC 通道，改为复用 DID 数据源。
* **核心目标**：快照 0x15A2 byte0~1 = DID 0xD102 读数值、byte2~3 = DID 0xD199 读数值（同一时刻 22 服务读 DID 与 19 服务读快照结果一致）。
* **设计原则**：仅替换 `Evm_CollectFreezeframeData()` 中温度块的数据源与编码；DEXT/arxml、Dem 生成物、SR 序列化回调（字节布局/大小/字节序）全部不动。

### 1.2 适用范围 (Scope)

* **适用控制器/平台**：CMC RX（J6 平台，仓库 `mcu_app_j6` / `cpj_cmc` 变体 `rx`，M 核）
* **范围边界**：仅 `evm_cfg/var/.../evm_cfg_freezeframe_data.cpp` + `.hpp` 两文件；不涉及 dia_cfg、DEXT 配置、Dem 生成物、其他项目变体。

### 1.4 参考文档

| 编号 | 文档名称/链接 | 版本 | 关联内容 |
| :--- | :--- | :--- | :--- |
| R1 | [CMCRXJ6B-42 Snapshot Data List](https://jira.imotion.ai:7070/browse/CMCRXJ6B-42) | 2026-12-08 修订 | 快照 DID 表（byte0~3 温度源定义） |
| R2 | [F4CMC-114 原实现设计](2026-11-18-F4CMC-100-101-rx-dem-snapshot-extended-data-design.md) | V2.0 | 快照 0x15A2 原布局与实现路径 |
| R3 | CMCRXJ6B-831 / 832 | — | DID 0xD102 / 0xD199 编码定义 |
| R4 | ISO 14229-1 (UDS) | 2020 | 0x19 02/04 快照语义 |

### 1.5 设计约束与假设

* **流程约束**：代码修改经 SSH 在 12.42 执行（scp 推送前 D: 树转 LF）；分支 `feature/F4CMC-142-*`，交付 develop。
* **外部假设**：`Diag_Get_Temperature()`（SysServ/DiagM，`components/bsw/Services/SysServ/DiagM/inc/Diag_Interface.h`）与 `g_CameraTemp_Data[6]`（ipc_cfg PECP 输入，`IpcAdpr_PecpIn.cpp`）运行期可用——与 dia 层 0x22 读 DID 同源，无新增可用性风险。

---

## 二、 架构设计与模块间交互 (Architecture & Interaction)

### 2.1 调用链（全部既有，本次仅换数据源）

```text
采集：Evm_CollectFreezeframeData()（evm 周期/事件上下文）
      → instance.m_J6B_Internal_Temp_u16 / m_Camera_Temp_u16   ← 本次替换的两处数据源
序列化：Dcm_DemGetSRData_SR_ECU_Temp_TMON_SYS1/2()（BE uint16 写出，不变）
      → Dem 冻结帧存储 → 19 02/04 读出
数据源：Diag_Get_Temperature()（SysServ）／ g_CameraTemp_Data（IPC PECP，2A0C byte8~9 同源）
```

### 2.2 需求映射（R1 修订版相关行）

| 0x15A2 字节 | Sub Data Name | 修订后来源 | 编码 |
| :--- | :--- | :--- | :--- |
| byte0~1 | J6B内部温度（0xD102） | DID 0xD102 | `max(J6B_CMN_TS1, J6B_MCU_TS1, J6B_MCU_TS2) + 5000`，其中三路温度为 `Diag_Get_Temperature()` byte2~7 的 3×int16 BE（0.01 °C），结果 `& 0xFFFF`（=(t+50)×100，恰好填满 0~65535 ↔ -50~605.35 °C） |
| byte2~3 | 相机温度（0xD199） | DID 0xD199 | `g_CameraTemp_Data[0]×100 + (g_CameraTemp_Data[1]×100+128)/256`（2A0C byte8/byte9，= (物理值+50)×100） |

两处编码与 `gType_ov_dia_DID_ReadHandler_0xD102 / 0xD199`（`dia_cfg/var/src/vehicle/rx/0x22/ov_dia_0x22_read_data_by_identifier_handler.cpp:193/292`）逐字节一致。

### 2.3 BSW 模块影响分析

| 模块 | 影响点 | 变化 |
| :--- | :--- | :--- |
| evm_cfg | `Evm_CollectFreezeframeData()` 温度块、`evm_cfg_freezeframe_data.hpp` 成员 | NTC 计算删除，改 D102/D199 计算；成员 `m_ECU_Temp_TMON_SYS1/2_u16` 重命名为 `m_J6B_Internal_Temp_u16` / `m_Camera_Temp_u16` |
| Dem（DEXT / 生成物 / SR 回调名） | 无 | SR 元素、DID 布局、20 B 大小、BE 字节序全不变；SR 回调名 `Dcm_DemGetSRData_SR_ECU_Temp_TMON_SYS1/2` 为 arxml SHORT-NAME 派生，保持不动（避免重生成） |
| dia_cfg | 无 | D102/D199 handler 保持原样，仅作为编码参照 |
| 其余 | Dcm / Nvm / PduR / IPC | 不涉及 |

### 2.4 并发与调度上下文

采集路径不变（同一 `Evm_CollectFreezeframeData()` 调用点）；数据源为 SysServ 温度缓存与 IPC PECP 缓存的单次快照读，与 dia 层读 DID 的并发风险等同（uint8 数组两字节读无原子性保证，既有特征，非本次引入）。

---

## 三、 核心逻辑设计

### 3.1 修改方式

SSH 在 12.42 的 feature 分支上直接改两文件（无 DEXT/arxml 改动，无需 ISOLAR 重生成）；`Diag_Get_Temperature` 经 `Diag_Interface.h` 引入，`g_CameraTemp_Data` 沿用 dia 层同款局部 `extern uint8 g_CameraTemp_Data[6];` 声明。

### 3.2 修改点清单（附录）

| # | 文件/位置 | 修改 |
| :--- | :--- | :--- |
| 1 | `cpj_cmc/evm_cfg/var/src/vehicle/rx/evm_cfg_freezeframe_data.cpp` | 删除 NTC 块（含 `TODO(F4CMC-100)` 注释）；新增 D102 计算（`Diag_Get_Temperature()` byte2~7 三路 int16 BE 取 max，+5000）与 D199 计算（`g_CameraTemp_Data` 编码），注释锚定 CMCRXJ6B-831/832 与对应 DID handler |
| 2 | `cpj_cmc/evm_cfg/var/inc/vehicle/rx/evm_cfg/evm_cfg_freezeframe_data.hpp` | 成员重命名 `m_ECU_Temp_TMON_SYS1_u16→m_J6B_Internal_Temp_u16`、`m_ECU_Temp_TMON_SYS2_u16→m_Camera_Temp_u16`（同步 cpp 内引用与 SR 回调读取处） |
| 3 | `cpj_cmc/evm_cfg/CMakeLists.txt` | `target_link_libraries` PRIVATE 列表补 `DIAGM_MODULE`（`Diag_Interface.h` 的 include 来源；首次编译报 cannot open source file "Diag_Interface.h" 后补） |
| 4 | `cpj_cmc/evm_cfg/var/src/vehicle/rx/evm_cfg_freezeframe_data.cpp` | **V1.1 追加**：修正 byte5~6 车速因子（`kmh×50` → `kmh×128`，DBC VEH_SPEED_S_PR factor 1/128）与 byte4 车外温度因子（`°C+40` → `(°C+40)×2`，DBC AMB_TEMP_MET factor 0.5/offset -40），两处均为 F4CMC-114 遗留错误，权威源 `net_cfg/rx/src/NetCom_Route_Can.cpp`（0x328 解包）/`NetCom_Notification_Can.cpp`（0x311 解包） |

### 3.3 追加修正：DBC 转换因子核对（V1.1）

用户复查发现快照 CAN 信号转换系数错误，逐项对照 Com 解包代码（DBC 生成，权威源）：

| 快照字段 | 信号 | DBC 权威转换 | 修正前 | 修正后 |
| :--- | :--- | :--- | :--- | :--- |
| byte5~6 VehicleSpeed | VEH_SPEED_S_PR @0x328 | Factor **1/128** km/h | ×50（0.02） | ×128 |
| byte4 OutSideTemperature | AMB_TEMP_MET @0x311 | Factor **0.5**, Offset -40 | +40（factor 1） | (°C+40)×2 |
| byte1~3 ODO | ODO @0x154 | Factor 0.1 km | ×10 | 不变（正确） |
| byte7~9 SystemRunTime | MTR_ENG_On_Time @0x34E | Factor 1（H/M/S） | H×3600+M×60+S | 不变（正确） |
| byte0 ODO_SCALE / byte14 EngineStatus | @0x154 / @0x101 | Factor 1 | 直取 | 不变（正确） |

车速 SNA 哨兵（0xFFFF）与车外温度 SNA 哨兵（87.5 °C → 0xFF）行为保持；台架上 0x328 因发送端 CRC 错误被 E2E 丢弃，该错误此前被掩盖。

### 3.4 异常容错

不做 clamp、不引入 SNA 哨兵——需求为"转换关系见 DID"，快照与 DID 读数行为逐字节一致（含 D102 温度 < -50 °C 时 raw 环绕的边界，与 DID 相同）；旧 NTC 路径的 0~655.35 clamp 随数据源一并删除。

---

## 六、 验证方案

* DiagnosticTester（复用 `testcase/rx/dem_snapshot/` 环境，`configs/rx/rx_cx.yaml`）：
  1. 触发测试故障 → `19 04 <DTC> FF`：0x15A2 byte0~1 与紧随读取的 `22 F1 02 D102`（去 DID 头后 2 B）一致；byte2~3 与 `22 F1 99 D199` 一致
  2. 回归既有 `dem_snapshot_verify.yaml` 全部断言（其余 18 B 字段不受影响）
  3. **V1.1 追加（DBC 因子）**：DEM 报告 `report dem-run --modules dem_snapshot`（DEM-083）注入 0x154/0x34E/0x311/0x328，双场景快照字段精确匹配（车外温度 25.5/-12.5 °C、车速 100/511.98 km/h、ODO、运行时间）；注入配置见 `configs/rx/rx_cx.yaml` `dem.snapshot_inject`（0x328 需 E2E：CRC8-H1D dataId=0x000 init=0x00 覆盖 byte4~6、滚动计数 byte4 高 4 位，工具侧通用支持 `data_offset/data_length/counter_shift`）
* J6 刷写后用户手动台架验证（阶段 4）。
  * 台架环境使能：台架无 0x311 发送方、0x328 发送方 E2E CRC 错误（已知 BS_328h 问题，不在本单范围），手动验证时可用新增的 `sim` 子命令扮演缺失节点——`python DiagnosticTester.py sim --config configs/rx/rx_cx.yaml`（按 `dem.snapshot_inject` 配置周期发送 0x154/0x34E/0x311/0x328，E2E 计数逐帧 +1，支持 `--scenario/--set/--duration`），使快照 byte4/byte5~6 取到真实值而非 SNA 哨兵。

## 附录B：ADR 摘要

| # | 决策 | 备选方案 | 选择理由 |
| :--- | :--- | :--- | :--- |
| 1 | evm 内以同源同公式镜像 DID 编码（引用处注释锚定 DID handler） | a) evm 直接调 `gType_ov_dia_DID_ReadHandler_0xD102/D199`；b) 抽公共 raw getter | a) 引入 evm→dia 新分层依赖（现状干净、无先例）；b) 需动 dia_cfg 公共结构与注册表，改动面大于收益。镜像 ~10 行编码的风险以注释锚定 DID 定义控制 |
| 2 | 成员重命名，SR 回调名不动 | 全部保持旧名 / 连 SR 回调与 arxml 一起改 | 旧名 TMON_SYS1/2 已与实际数据源不符；SR 回调名由 DEXT SHORT-NAME 派生，改名需 arxml + 重生成，收益不抵成本 |
| 3 | 快照值与 DID 读数完全一致（无 clamp/SNA） | 保留旧 clamp | 需求明确"转换关系见DID"；一致性是本次修订的核心验收点 |
