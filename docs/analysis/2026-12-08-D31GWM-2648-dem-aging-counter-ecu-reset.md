# 🐞 [D31GWM-2648] DE09G 0x11 01 复位后 Dem 老化计数 +1 问题分析报告

| 文档基础属性 | 内容说明 | 分析与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **问题单号** | D31GWM-2648 | **分析结论** | 🟢 是问题（公共组件回归，转正式修复） |
| **问题主题** | 0x19 06 老化计数器在 ECU 软复位（11 01）后 +1，期望只受 powermode 信号和 KL15 睡眠唤醒影响 | **缺陷类型** | 代码（公共组件回归） |
| **分析人 / 日期** | @Hua Yao / `2026-12-08` | **严重等级** | S3 一般（诊断老化计数语义违反需求） |
| **项目 / 变体** | GWM DE09G（mcu_app_j6_v2 / `cpj_gwm/veh_de09g`，产品 `GWM/DE09G_D111/mcu/develop_sdk3.0`） | **优先级** | P1（与 JIRA 一致） |
| **发现阶段** | 台架自动化测试（D31GWMREQ-7141 用例） | **分析状态** | 🟢 已关闭（PR #743 已合并，问题单 IMPLEMENTED 待复测） |
| **根因分类** | 代码（公共 idia 组件与项目层 PowerCycle 语义冲突） | **关联输出** | 🔗 [D31GWM-2648](https://jira.imotion.ai:7070/browse/D31GWM-2648) ｜ 🔗 [D31GWM-2727](https://jira.imotion.ai:7070/browse/D31GWM-2727) ｜ 📋 Obsidian 工作笔记「DE09G Dem aging counter must not advance on 0x11 01 ECU reset」 |

> **📝 变更记录**
> * `2026-12-08`｜@Hua Yao｜V1.0｜初版：定性、根因、修复与交付记录（bench 复现按用户指示降级 case (b)，以问题单 12-08 复测日志为改前红证据，修复后由报告人复测转绿）

---

## 一、 缺陷概述 (Defect Summary)

### 1.1 问题描述

DE09G 上 0x19 服务 06 子功能 record 02（DTC 0xC15187 extended data 老化计数器）在 ECU 软复位（11 01）后 +1。需求 D31GWMREQ-7141 规定：老化计数器只受 powermode 信号和 KL15 睡眠唤醒影响，ECU 复位不得推进。

### 1.2 现象与复现（原样摘录）

来源问题单 Problem Description（`customfield_12007`，完整复现步骤 25 步见 JIRA / Obsidian 笔记），关键差异点：

| 步骤 | 操作 | 期望 | 实际 |
| :--- | :--- | :--- | :--- |
| 20 | KL15 二次上电后读 `1906C1518702` | `5906C15187680201`（计数 01） | 一致 |
| 22 | 发送 `1101`（硬复位） | `5101` | 一致 |
| 24 | 复位后读 `1906C1518702` | `5906C15187680201`（计数保持 01） | **`5906c15187680202`（计数 +1）** |

复现率：必现。固件版本：`CHIP_OTA-j6b-GWM_DE09G_D111_develop_sdk3.0_co-all_in_one_full_signed-23752_20261205115546.zip`（2026-12-05 构建）。

### 1.3 环境矩阵

| 项 | 版本/值 | 来源 |
| :--- | :--- | :--- |
| 固件版本 / commit | CHIP 23752（2026-12-05 11:21 构建，develop 含 `c92083de2`） | 问题单 |
| 测试用例 | D31GWMREQ-7141 [CANFD] 0x19服务06子功能#02老化计数不会被ECU复位影响 | 问题单 |
| 改前红证据 | 问题单附件 `log_84_20261208_7141复测.tar.gz` + BLF | JIRA |
| 分析基线 | V2 工作区 `02_Workspace_J6_V2` mcu_app_j6_v2 develop（`f82f46826`） | SSH 走读 |

---

## 二、 复现性与数据回放 (Reproducibility & Replay)

* **可复现性**：必现；测试侧 2026-12-08 复测（附件 log_84）确认为改前红证据。
* **现象固定**：KL15 断电上电老化计数正常 +1（符合需求）；仅 11 01 软复位后额外 +1（违反需求）。
* **bench 复现降级说明（case (b)）**：按用户指示不做本地基线跑红/修复跑绿 A/B，改前红证据取问题单 12-08 复测日志；修复后由报告人 Zhi Tang 按同用例复测转绿。

---

## 三、 根因分析 (Root Cause Analysis)

### 3.1 知识召回(看代码之前先做)

| 检索源 | 关键词 | 结果 |
| :--- | :--- | :--- |
| `docs/analysis/` 历史个案 | PowerCycle / 老化 / RestartOperationCycle | 命中 `2026-12-03-C097FAWVW-85-j02-dcm-nrc-compliance.md`——`c92083de2`（idia 0x11 复位流程在途改动）随 J02 单上传 PR #660 合入 develop |
| `docs/design/` 设计方案 | PowerCycle / aging | 命中 DE09G 项目层设计注释（`evm_cfg_dem_ec_ladder.cpp`，c06g D31GWM-1936 移植） |
| Obsidian Work Database 笔记 | C097FAWVW-86 / D31GWM | 命中「J02 DCM correct NRC...」笔记：该改动为在途残留，随单附带上传，无独立工单支撑 |

### 3.2 排查过程(假设-验证-排除链)

| # | 假设 | 验证手段 | 结果 |
| :--- | :--- | :--- | :--- |
| 1 | 11 01 后项目层误判为 power-on boot 启动 PowerCycle | 走读 `cpj_gwm/veh_de09g/evm_cfg/src/evm_cfg_dem_ec_ladder.cpp` | 排除——项目层有 `Dem_Cust_IsPowerOnBoot()` 门控（boot reason fchmhard vs poweroff），复位 boot 明确不启动 PowerCycle，2026-11-19 修订注释明文"复位不推老化" |
| 2 | 公共组件在复位流程里重启了 PowerCycle | `git log -L` 走读 `components/idia/src/0x11/idia_0x11_ecu_reset.cpp` | **命中**——commit `c92083de2`（2026-12-03，C097FAWVW-86 随单附带）在 `l_ECUReset_cyclic` 的 `E_SYSTEM_RESET_STEP_CHECK_RESET_COMMAND` 步骤加了 `#ifdef DemConf_DemOperationCycle_PowerCycle` 包裹的 `Dem_RestartOperationCycle(DemConf_DemOperationCycle_PowerCycle)` |
| 3 | `#ifdef` 能区分项目（有些项目不受影响） | 清点 v2 仓库全部 11 个项目的 `Dem_Cfg_OperationCycle.h` | 排除——**全部定义 PowerCycle，ifdef 恒为真**，等于全项目强制"复位推老化" |
| 4 | 项目自担（项目可以不要 PowerCycle） | 走读各项目重启源 | 佐证——de09g/c06g 走 evm_cfg ladder（唯一重启源）、Chery 走 evm_cfg_runnable_user 边沿检测、下电路径走 PwrM 项目 Cfg 表 `PwrM_DemRestartCycles`（明确把 PowerCycle 排除在下电驻留重启表外，注释"驻留期重启会加速老化"） |

### 3.3 5 Whys 深挖

| 层级 | 提问 | 回答 |
| :--- | :--- | :--- |
| Why 1 | 为什么 11 01 后老化计数 +1？ | 复位流程在 `Dem_Shutdown` 前重启了 PowerCycle 操作循环，操作循环重启即推进老化计数并随 NvM WriteAll 落盘 |
| Why 2 | 为什么公共复位流程会重启 PowerCycle？ | commit `c92083de2` 加的——J02 工单在途残留改动随单上传，动机仅"operation cycle state consistent across the reset"，无工单规格支撑 |
| Why 3 | 为什么它击穿了 DE09G 的正确设计？ | DE09G 项目层 `evm_cfg_dem_ec_ladder.cpp` 自称"de09g 上 PowerCycle 的唯一重启源"且明文复位不推老化——公共层加了第二个重启源，直接冲突 |
| Why 4 | 为什么 `#ifdef` 没挡住？ | ifdef 判别的是"Dem 配置里有没有 PowerCycle 循环"而不是"项目要不要复位推老化"——判别器选错了，v2 全部 11 项目都中招 |
| Why 5 | 为什么评审/测试没拦住？ | 在途残留改动随 J02 NRC 工单附带上传，评审焦点在 DCM 会话掩码，PowerCycle 语义无 DE09G 侧回归用例覆盖，直到 12-08 D31GWMREQ-7141 才暴露 |

### 3.4 根因与依据

* **根因**：commit `c92083de2`（随 C097FAWVW-86 合入 mcu_app_j6_v2 develop）在公共 `l_ECUReset_cyclic` 中对 11 01 硬复位调用 `Dem_RestartOperationCycle(PowerCycle)`，使 ECU 复位本身推进 Dem 老化计数，与 D31GWMREQ-7141（老化只受 powermode/KL15 影响）及 DE09G 项目层 `evm_cfg_dem_ec_ladder.cpp` 的"复位 boot 不启动 PowerCycle"设计冲突。
* **根因分类**：代码（公共组件回归，无工单规格支撑的在途改动随单上传）
* **代码依据**：
  * `components/idia/src/0x11/idia_0x11_ecu_reset.cpp` develop `f82f46826`——`E_SYSTEM_RESET_STEP_CHECK_RESET_COMMAND` 步骤的 PowerCycle 重启块（本单删除）
  * `cpj_gwm/veh_de09g/evm_cfg/src/evm_cfg_dem_ec_ladder.cpp:205/323`——项目层 PowerCycle 唯一重启源 + 复位 boot 门控设计
  * `components/pwrm/common/PwrM_PlatformCommon.c` / 各项目 `PwrM_DemRestartCycles`——下电路径重启表（PowerCycle 被有意排除）
  * v2 仓库 11 个项目 `Dem_Cfg_OperationCycle.h` 全部定义 PowerCycle——`#ifdef` 判别器失效证据
* **责任归属**：本模块（公共 idia 组件）缺陷；PowerCycle 重启策略本应归项目层所有。

### 3.5 影响范围评估

* mcu_app_j6_v2 develop 全部 11 个项目（ida 组件为公共代码）：凡 DTC 挂 PowerCycle 操作循环且开老化的项目，11 01/硬复位均会多 +1 老化计数。
* de09g/c06g（同构 ladder 设计）为报告项目；chery/gac/honda/j02 同样受影响但未见报告。

---

## 四、 分析结论与分流 (Conclusion & Triage)

**是问题**：公共 idia 0x11 复位流程重启 PowerCycle 与项目层老化语义冲突，属跨项目回归；修复方案经用户确认（方案一：直接删除，`Dem_Shutdown` 推迟逻辑不动；不引入项目级开关——无任何项目规格要求"复位推老化"）。

---

## 五、 修复方案(仅"是问题") (Fix Plan)

### 5.1 纠正措施(Corrective Action,治此件)

| # | 修改点 | 文件 | 改动说明 | 风险评估 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | 删除硬复位 PowerCycle 重启块（含 `#ifdef`/`#endif`，共 6 行，纯删除） | `components/idia/src/0x11/idia_0x11_ecu_reset.cpp` | `l_ECUReset_cyclic` 不再重启 PowerCycle；`Dem_Shutdown` 推迟至 NVM 写盘步逻辑不动 | 低；各项目 PowerCycle 重启回到项目层既有路径 |

* **交接物**：mcu_app_j6_v2 develop `feature/D31GWM-2727-dem-aging-counter-ecu-reset`，commit `4686d102a`，PR [#743](https://bitbucket.imotion.ai:7990/projects/MCU/repos/mcu_app_j6_v2/pull-requests/743)
* **正式开发关联**：Story D31GWM-2727（Link to Problems 关联 D31GWM-2648）

### 5.2 预防措施(Preventive Action,治同类)

| # | 预防动作 | 落点 | 状态 |
| :--- | :--- | :--- | :--- |
| 1 | 在途残留改动随单上传时须有独立工单/规格支撑，PowerCycle 类语义改动必须核对项目层重启源唯一性 | 流程约定（本报告记录） | 已记录 |
| 2 | `#ifdef DemConf_DemOperationCycle_*` 不能作为项目行为判别器（全项目恒为真） | 本报告可复用结论 | 已记录 |

---

## 六、 验证结果(仅"是问题") (Verification)

* **编译**：按用户指示跳过本地编译验证（纯 6 行删除，无符号新增），CI 随 PR #743 跑 OCR + 全量构建，以 CI 结果为准。
* **bench A/B**：按用户指示降级 case (b)——改前红证据取问题单附件 `log_84_20261208_7141复测.tar.gz`（计数 01→02），修复后由报告人 Zhi Tang 按同用例复测：期望 11 01 后计数保持、KL15 断电上电计数正常 +1。

---

## 七、 关闭与生命周期 (Closure & Lifecycle)

### 7.1 可复用结论

* 关键词：老化计数复位+1、PowerCycle restart、Dem_RestartOperationCycle、0x11 01 老化 → 命中本篇。
* 快速路径：先查公共 `l_ECUReset_cyclic` / `PwrM_DemRestartCycles` / 项目 `evm_cfg_dem_*` 三处谁在复位时重启了 PowerCycle；再对照需求"老化计数受什么信号驱动"。

### 7.2 缺陷生命周期记录

| 状态 | 日期 | 操作人 | 备注 |
| :--- | :--- | :--- | :--- |
| 发现(报告) | 2026-12-08 | 自动化测试（reporter Zhi Tang） | 问题单 D31GWM-2648 创建 |
| 分析开始 | 2026-12-08 | @Hua Yao | 知识召回 + SSH 代码走读 |
| 根因确认 | 2026-12-08 | @Hua Yao | `c92083de2` 公共层回归；用户确认方案一直接删除 |
| 修复提交 | 2026-12-08 | @Hua Yao | commit `4686d102a`，PR #743（develop），Story D31GWM-2727 |
| 通知 | 2026-12-08 | @Hua Yao | 4 位 PR reviewers + 徐传嘉（飞书） |
| 关闭 | 2026-12-08 | @Hua Yao | PR #743 审批通过自动合入（3 位人工 + bot_ci，OCR 0 意见）；Story D31GWM-2727 已解决；D31GWM-2648 推进至 IMPLEMENTED；报告人 Zhi Tang 已通知复测 |

---

## 附录:原始证据

* 改前红证据：D31GWM-2648 附件 `log_84_20261208_7141复测.tar.gz`、BLF（JIRA）
* 引入提交：mcu_app_j6_v2 `c92083de2`（2026-12-03，PR #660）
* 修复提交：mcu_app_j6_v2 `4686d102a`（PR #743）
