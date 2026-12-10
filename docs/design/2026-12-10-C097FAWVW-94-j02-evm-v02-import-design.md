# ⚙️ J02 EVM/DTC 表 V0.2 导入（ECG_NET_BDU）需求与设计说明文档

| 文档基础属性 | 内容说明 | 架构与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **功能模块名称** | Dem 使能条件组（ECG）增量导入（EVM 问卷表 V0.2） | **所属软件层级** | BSW (Dem / 诊断应用层 evm_cfg) |
| **文档状态** | 🟢 开发中 | **安全与质量要求** | GHS 零警告 ｜ 生成器一致性 |
| **模块负责人 / 作者** | Hua.Yao / Claude | **关联输入/输出** | 📊 `IDC_EVM_Config_Jieda_J02_V0.2_20261204.xlsx` ｜ 📑 [C097FAWVWREQ-1811](https://jira.imotion.ai:7070/browse/C097FAWVWREQ-1811) / [C097FAWVW-94](https://jira.imotion.ai:7070/browse/C097FAWVW-94) |

> **📝 变更记录**
> * `2026-12-10`｜Hua.Yao / Claude｜V1.0｜初版：V0.2 增量导入设计（ECG_NET_BDU + 3 事件 ECG 切换；本机 ETAS 生成）

> 本需求为 EVM 配置表增量导入，无新增手写框架代码，按模板精简规则省略手写接口/并发/初始化小节（追溯见附录A）。同族先例：[2026-11-23-C097FAWVW-35-j02-evm-v01-import-design.md](2026-11-23-C097FAWVW-35-j02-evm-v01-import-design.md)（V0.1 全量导入，本单大量复用其结论）。

---

## 一、 概述 (Overview)

### 1.1 功能背景与目标

* **业务背景**：一汽捷达 J02（C097，J6B 一体机）释放 EVM/DTC 问卷 V0.2（2026/12/04，见 C097FAWVWREQ-472）。因 pwrMod 信号在 BDU_0 报文内，沿用 ECG_NET（含 EC_NetDiagStart 电源模式判据）时 BDU_0 的 E2E/TO 事件永远无法满足使能条件——需求方新增不判电源模式的 ECG_NET_BDU 并切换 3 个 BDU_0 事件。
* **核心目标**：把 V0.2 表导入 `mcu_app_j6_v2 / cpj_fawvw / veh_j02`，重生成 Dem 配置（新 ECG 容器 + 3 事件 ECG 引用切换），交付 develop 与 J02 DV release 两分支。
* **设计原则**：完全复用 V0.1 已落地的 Dem_AutoGen 生成链（gen_dem_general + gen_dem_table + ISOLAR headless + gen_fim_code + gen_map_yaml），工具零改动；表为唯一真源。

### 1.2 适用范围 (Scope)

* **适用控制器/平台**：J02（`mcu_app_j6_v2` 仓库，`cpj_fawvw` / 变体 `veh_j02`，preset `cpj_fawvw_j02_d310`，GHS 工具链）
* **范围边界**：
  - 本单仅 ECG 增量：04_ECG 新增 ECG_NET_BDU + CPJ_Event_Net 3 个事件 ECG 列切换；其余 sheet（PF_Event / RCore_Event_d310 / 05_Abbr_sheet / 06_FiMFID_list）实测零变更（xlsx 单元格级比对确认）
  - DemGeneral 表仅在 enable_condition_group sheet 加 1 行 ECG_NET_BDU；extended_freeze_data 及其余 general 内容不动（用户 2026-12-10 确认）
  - 不涉及 zos_msg（J6 平台例外，[dtc-table-import.md](../../.claude/references/dtc-table-import.md) 硬规则 2）
  - 交付 develop 与 `release/FAWVW/J02_C097/DV` 两分支，各自独立生成、独立提交（继承 V0.1 ADR #5）

### 1.3 术语与缩略语

| 缩略语/术语 | 全称 | 本文中含义 |
| :--- | :--- | :--- |
| EVM 表 | EVM Config 问卷 | `IDC_EVM_Config_*.xlsx`，Dem 生成输入（Event/DTC/ECG/FiMFID 多 sheet） |
| ECG | Enable Condition Group | Dem 使能条件组（DemEnableConditionGroup，容器在 DemGeneral 侧） |
| EC | Enable Condition | 单个使能条件（DemEnableCondition，运行时 SWC 经 `Dem_SetEnableCondition` 置位） |
| DemGeneral 表 | `IDC_DemGeneral_Config*.xlsx` | gen_dem_general 输入（enable_condition_group / extended_freeze_data 两 sheet，AI 维护） |

### 1.4 参考文档

| 编号 | 文档名称/链接 | 版本 | 关联内容 |
| :--- | :--- | : --- | :--- |
| R1 | [C097FAWVWREQ-1811 EVM V0.2导入](https://jira.imotion.ai:7070/browse/C097FAWVWREQ-1811) | — | 需求来源（Requirement） |
| R2 | [C097FAWVWREQ-472 E2E版本释放](https://jira.imotion.ai:7070/browse/C097FAWVWREQ-472) | V0.2（2026/12/04） | 问卷 xlsx 附件 / 版本历史 |
| R3 | [2026-11-23-C097FAWVW-35-j02-evm-v01-import-design.md](2026-11-23-C097FAWVW-35-j02-evm-v01-import-design.md) | — | V0.1 全量导入先例（生成链 / 提交范围收敛 / 双分支交付） |
| R4 | [autosar-code-generation.md](../../.claude/references/autosar-code-generation.md) | — | 生成路径 / 工具主入口 / patch 重放 |
| R5 | [dem-general-config-table.md](../../.claude/references/dem-general-config-table.md) | — | DemGeneral 表改表规则（openpyxl / 幂等验证） |
| R6 | [dtc-table-import.md](../../.claude/references/dtc-table-import.md) | — | DTC 表导入硬规则（J6 无 zos_msg 等） |

### 1.5 设计约束与假设

* **技术约束**：
  - **ETAS 生成在本机 Windows 执行**（用户 2026-12-10 指定，替代 10.0.13.10 服务器）：本地同构环境 `D:\ETAS\RTA-CAR_12.7.0` + 本地 mcu 镜像 `D:\Workspace\01_Projects\02_Src\02_Workspace_J6\src\mcu_app_j6_v2` + usbclncmd license 客户端（`D:\Program Files\USB over Network\`）；工具代码探测式 D:→C: 寻找 RTA-CAR，两机零配置通用
  - 生成产物 scp 推送 12.42 对应 feature 分支，commit/git 全部在 12.42 SSH 执行（Y: 红线不变）
  - J02 编译验证走 CI（12.42 无 GHS 工具链，C097FAWVW-27 结论）
* **外部假设**：
  - V0.2 问卷已正式释放（R2）；表中 `N.A` 保留行语义与 V0.1 一致，生成器处理不变
  - ECG_NET_BDU 容器在两分支均不存在（2026-12-10 实测 `git log --all -S` 零命中），由本单新建
  - 本地 mcu 镜像可能落后，**分支基线一律以 12.42 origin HEAD 为准**（本地 fetch 后 checkout feature 分支）
* **工具状态**：`configs/veh_j02.yaml` 已含 `gen_dem_general.enabled=true`（enable_condition_group + extended_freeze_data 双开，C097FAWVW-35/-39 落地），本单工具零改动。

---

## 二、 架构设计与模块间交互 (Architecture & Interaction)

### 2.1 导入链（本机执行版）

```
V0.2 xlsx + DemGeneral 表 V0.2（新目录 cpj_fawvw/veh_j02/tools/e2e_dem/）
  → 本机 Windows Dem_AutoGen 主入口（python Dem_AutoGen.py --repo <本地mcu_app_j6_v2> --config veh_j02）
      gen_dem_general（DemGeneral 侧：+ECG_NET_BDU 容器）
      → gen_dem_table（DemConfigSet 侧：3 事件 ECG 引用 ECG_NET→ECG_NET_BDU）
      → ISOLAR headless BSW 重生成（Dem_Cfg_*，本地 ETAS，license 经 usbclncmd）
      → gen_fim_code（FiMFID 零变更，预期无 diff）
      → gen_map_yaml（event_map 3 行更新）
  → 生成物 scp 到 12.42 feature 分支 → 只保留 Dem 相关产物 commit → PR（CI 编译）
```

### 2.2 模块影响

| BSW 模块 | 受影响配置 | 说明 |
| :--- | :--- | :--- |
| Dem (DemGeneral) | DemEnableConditionGroup：新增 `ECG_NET_BDU`（Members = `DemEnableCondition_VoltageNormal EC_BusNormal`） | 新容器，组内 EC 全 true 时事件可用 |
| Dem (DemConfigSet) | DemEventParameter：3 个 BDU_0 事件的 `DemEnableConditionGroupRef` ECG_NET → ECG_NET_BDU | DemEvent_EV_CAN_BDU_0_TO（0xD5A087）/ _Chks_CRC（0xD5A183）/ _MsgCntr_RC（0xD5A282） |
| Dem (生成源码) | Dem_Cfg_EnableCondition.h 等 Dem_Cfg_* | ISOLAR 重生成，diff 预期集中在使能条件/事件结构 |
| FiM / evm_cfg | FiMFID 集合零变更 | 预期无 diff；生成后按实际 diff 核对 |

### 2.3 ECG 成员映射依据

V0.1 表中 ECG 组成员 = EVM 04_ECG sheet 各行 EC 名（85 01 DTCSettingType 非容器，不进 Members，V0.1 各组先例一致）。V0.2 04_ECG 的 ECG_NET_BDU 行 = EC_VoltageNormal + 85 01 + EC_BusNormal（无 EC_NetDiagStart），映射：

| ECG | EVM sheet 条件 | 容器 Members |
| :--- | :--- | :--- |
| ECG_NET（既有） | VoltageNormal + 85 01 + NetDiagStart + BusNormal | `DemEnableCondition_VoltageNormal EC_NetDiagStart EC_BusNormal` |
| **ECG_NET_BDU（新增）** | VoltageNormal + 85 01 + BusNormal | `DemEnableCondition_VoltageNormal EC_BusNormal` |

两个 EC（`DemEnableCondition_VoltageNormal` / `EC_BusNormal`）均已在 V0.1 表中存在，无需新增 EC 行。

---

## 三、 核心逻辑与参数规则

### 3.1 V0.1 → V0.2 表差异（xlsx 单元格级实测比对，全量变更清单）

| Sheet | 变更 |
| :--- | :--- |
| History | +V0.2 行（zane.zhang，2026.12.04） |
| 04_ECG | +第 5 组 `ECG_NET_BDU`（条件：EC_VoltageNormal / 85 01 DTCSettingType=On / EC_BusNormal） |
| CPJ_Event_Net | 3 行 ECG 列（c34）`ECG_NET` → `ECG_NET_BDU`：r110 DemEvent_EV_CAN_BDU_0_TO、r111 _BDU_0_Chks_CRC、r112 _BDU_0_MsgCntr_RC |
| PF_Event / RCore_Event_d310 / 05_Abbr_sheet / 06_FiMFID_list | 零变更 |

### 3.2 可配置参数表（继承 V0.1，零改动）

| 参数分类 | 参数名 / 项 | 取值 | 作用 |
| :--- | :--- | :--- | :--- |
| 生成开关 | `gen_dem_table.enabled` | true | Dem ARXML + ISOLAR BSW 重生成 |
| 生成开关 | `gen_dem_general.enabled`（enable_condition_group / extended_freeze_data） | true / true | DemGeneral 侧容器生成 |
| 生成开关 | `gen_event_ctrl` / `gen_fim_code` | false / true（继承 common） | 同 V0.1 |

---

## 四、 模块详细设计 (Detailed Design)

### 4.1 修改点清单（文件级）

| # | 仓库 | 文件 | 改动 |
| :--- | :--- | :--- | :--- |
| 1 | mcu_app_j6_v2 | `cpj_fawvw/veh_j02/tools/e2e_dem/IDC_EVM_Config_Jieda_J02_V0.2_20261204.xlsx` | 新增表（删除 V0.1 xlsx + V0.1 _merged，discover_excel 单文件约束），重生成 `_merged` |
| 2 | mcu_app_j6_v2 | `cpj_fawvw/veh_j02/tools/e2e_dem/IDC_DemGeneral_Config_J02_V0.2_20261204.xlsx` | 新版本表：enable_condition_group sheet +1 行 ECG_NET_BDU（openpyxl 编辑，替换 V0.1 表） |
| 3 | mcu_app_j6_v2 | `.../autosar/BswRta/ecu_config/bsw/gen/J6B_Dem_EcucValues.arxml`（+派生 arxml 按实际 diff） | 生成：DemGeneral +ECG_NET_BDU；3 事件 ECG ref 切换 |
| 4 | mcu_app_j6_v2 | `.../autosar/BswRta/src/bsw/Dem/Dem_Cfg_*` | 生成（ISOLAR headless，本机 ETAS） |
| 5 | mcu_app_j6_v2 | `.../src/bsw/Dcm/Dcm_Lcfg_DslDsd.h` | DTC 集合零变更，预期无 diff（生成后核对） |
| 6 | mcu_app_j6_v2 | `cpj_fawvw/veh_j02/tools/e2e_dem/{dtc,event,fimfid}_map.yaml` | 生成；预期 event_map 3 行更新 |
| 7 | mcu_app_j6_v2 | `.../evm_cfg/{src/_gen,inc/evm_cfg}/*` | FiMFID 零变更，预期无 diff（生成后核对） |

> **提交范围排除项**：ISOLAR 全量重生成的非 Dem 模块漂移（CanIf/CanSM/Com/WdgM 等）一律不提交；`_log/*`、`spdx.json`、`.bak` 不提交。既有手工 patch 按 R4 §1.4 检索重放（V0.1 先例：`Dem_Cfg_EventsCallback.h` 的 J02PATCH P1）。DV 分支另有 T1 projGen token 等 DV 专属改动，逐文件确认不误带。

### 4.2 DemGeneral 表编辑明细（§2.3 映射）

openpyxl 在 `enable_condition_group` sheet 两处编辑（编号顺延）：

| No. | ItemKind | Name | Description | Status | Members |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 5 | EC | EC_INVALID | invalid EC used by net busoff DTC gate (C097FAWVW-11), keep id 0 | false | — |
| 10 | ECG | ECG_NET_BDU | BDU_0 network event enable group (no power-mode check) | （空） | `DemEnableCondition_VoltageNormal EC_BusNormal` |

**EC_INVALID 行为必须（2026-12-10 生成实测发现）**：`EC_INVALID` 是 2026-12-03 C097FAWVW-11（Yufei.Ma）绕过 DemGeneral 表直接手改 arxml/代码引入的 EC（`Net_Cfg.h` 的 `DEMEC_CAN_BUSOFF 0u` 裸数值耦合其 id=0，用于 busoff 时挂网络 DTC 门）。首次按 V0.1 表生成会把它删掉且全部 EC id 平移，等于静默回退他人已交付功能。处置：按「sheet 是唯一真源」规则把 EC_INVALID 吸收进 V0.2 表（Status=false，与手改 arxml 的 DemEnableConditionStatus=false 一致）。**行位置必须放在 EC 组末尾**（EC_INVALID 之后才是 ECG 行）：实测生成器按 sheet 顺序追加 EC 容器、ISOLAR 按 arxml 容器序**倒序**编 EC id——EC_INVALID 排 EC 末行 → id=0，生成结果与 HEAD 的 5 EC 编号完全一致；ECG id 实测按名称字母序（ECG_NET_BDU=3，Rcore 3→4、Voltage 4→5，全部经 define 引用，无外部裸数值耦合）。

改表流程按 R5：备份原表到 `.tmp/` → openpyxl 编辑 → 幂等验证（gen_dem_general 跑两遍，第二遍删 0 建 0）→ 容器级 diff 只落 EC_INVALID + ECG_NET_BDU。

---

## 五、 异常处理、容错与安全机制

| 场景 | 处理 |
| :--- | :--- |
| 本机 ISOLAR license 不可用 | 先启动 usbclncmd 连接 license 服务器，再跑生成；失败则报告用户（不静默降级 Cobra） |
| 生成器静默失败（insert 未落但 exit 0） | 主入口 arxml mtime + 容器 DEF 锚点兜底（既有机制） |
| ECG_NET_BDU 引用悬空 | gen_dem_general 先建组、gen_dem_table 后引用，主入口步骤顺序保证；生成后 grep 校验容器与 3 处 VALUE-REF 成对出现 |
| 既有手工 patch 被重生成覆盖 | 生成后按 `J02PATCH P` 标记检索重放（R4 §1.4）；diff 逐文件确认 |
| 双分支生成物互相污染 | develop 与 DV 各自分支独立生成、独立提交，不跨分支 cherry-pick 生成物（继承 V0.1 ADR #5） |
| 表校验问题 | 如发现需修表，按 R6 硬规则 1 通知需求创建人（章泽念） |

---

## 六、 验证、测试与集成要求 (Verification & Integration)

### 6.1 资源消耗与性能基线

纯配置数据增量：+1 个 ECG 容器、3 处引用切换，ROM 增量可忽略，无 RAM/动态内存变化。

### 6.2 验收标准 (Acceptance Criteria)

1. **生成对账**：生成日志「合并后数据行数」与 V0.1 一致（事件集合不变）；arxml diff 仅落 ECG_NET_BDU 容器 + 3 事件 ref；DemGeneral 幂等验证第二遍删 0 建 0。
2. **编译**：PR CI（GHS，preset `cpj_fawvw_j02_d310`）零错误。
3. **DTC 集合零回归**：19 0A 支持的 DTC 与 V0.2 表逐条比对一致（复用 `tests/harness/j02_dem_table_v01/verify_dem_table.py`，期望值表不变）。
4. **ECG 行为**：台架验证 BDU_0 的 3 个 E2E/TO DTC 在非电源模式判据下可上报（需制造 BDU_0 总线异常/拔线注入；若台架条件不足则记录为开放项，由后续整车测试覆盖）。
5. **双分支交付**：develop 与 `release/FAWVW/J02_C097/DV` 各一个 PR，均合并。
6. zos_msg 不改动（J6 例外，硬规则 2）。

---

## 附录A：需求追溯矩阵

| 需求条目 | 设计章节 | 代码落点 |
| :--- | :--- | :--- |
| 新增 ECG_NET_BDU | §2.3 / §4.2 | DemGeneral 表 + 生成物（§4.1 #2/#3） |
| 3 个 BDU_0 事件 ECG 切换 | §2.2 / §3.1 | DemConfigSet 生成物（§4.1 #3/#4） |
| 双分支交付（develop + DV） | §1.2 / §6.2 | 两分支独立生成/提交/PR |
| 导入 V0.2 EVM 表 | §4.1 #1 | e2e_dem 目录表文件 |

## 附录B：设计决策记录 (ADR 摘要)

| # | 决策 | 备选方案 | 选择理由 |
| :--- | :--- | :--- | :--- |
| 1 | ETAS 生成在本机 Windows 执行 | 10.0.13.10 服务器（标准流程） | 用户 2026-12-10 明确指定；本地同构环境（RTA-CAR 12.7.0 + 镜像 + usbclncmd）具备条件，工具探测式寻径零配置 |
| 2 | DemGeneral 表加 ECG_NET_BDU 行 | 不改表（最初设想 ECG 由 EVM 表自动派生） | 实测 ECG 容器唯一来源是 gen_dem_general 的 DemGeneral 表输入，全分支无 ECG_NET_BDU；用户确认需要修改 ECG、其余 general 内容不动 |
| 3 | 两分支独立生成而非 cherry-pick | cherry-pick develop 提交 | 继承 V0.1 ADR #5：两分支基线分叉，生成物含全量上下文排序，cherry-pick 冲突且易漏改 |
| 4 | DemGeneral 表升版为 V0.2_20261204 并替换 V0.1 文件 | 原名原地改 | 表内容变更（+1 ECG 行），升版与 EVM V0.2 对齐可追溯；discover_excel 要求目录内单文件 |
| 5 | 无 zos_msg 上传 | 照 V0.1 传（当时规则未明） | J6 平台例外已定规（2026-11-25，dtc-table-import.md 硬规则 2） |
| 6 | EC_INVALID 吸收进 DemGeneral 表（EC 组末行，id=0） | 生成后手工重放 C097FAWVW-11 patch | 首次生成实测：表外手改容器会被 gen 删除、5 EC id 全部平移，静默回退他人交付；入表是唯一真源规则的正解，末行= id 0 与 HEAD 编号一致（Net_Cfg.h 裸数值耦合） |
| 7 | ECG_NET_BDU id 取字母序（=3），不追求编号紧挨 ECG_NET | 调整 ECG 行序影响 id | ECG 引用全部经 define，id 编号无外部耦合；硬凑编号需倒转行序，反引入表可读性成本 |

## 附录C：开放问题 (Open Issues)

| # | 问题描述 | 影响 | 状态 |
| :--- | :--- | :--- | :--- |
| 1 | BDU_0 E2E/TO DTC 上报的台架注入条件（总线异常/拔线）是否可行 | 验收标准 4 的验证深度 | 台架验证阶段现场确认，不可行则记录开放项 |
| 2 | Dem_Cfg_* 重生成 diff 范围是否完全集中在使能条件相关文件 | 提交评审粒度 | 生成后按实际 diff 逐文件核对（V0.1 先例为大范围 diff，本单预期小） |
