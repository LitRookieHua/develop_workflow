# 🐞 [C097FAWVW-64] J02 DV 分支 ov_dia 0x31 RID 析构 noexcept 缺失导致编译失败 问题分析报告

| 文档基础属性 | 内容说明 | 分析与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **问题单号** | C097FAWVW-64（交付 Story） | **分析结论** | 🟢 是问题（编码缺陷） |
| **问题主题** | J02 DV 分支 GHS #766-D 编译失败：ov_dia 0x31 RID 派生类析构缺 noexcept | **缺陷类型** | 集成（异常规范不兼容） |
| **分析人 / 日期** | @Hua.Yao / `2026-12-01` | **严重等级** | S2 严重（整线 dia_cfg 编译失败，阻断构建） |
| **项目 / 变体** | J02（FAWVW）/ mcu_app_j6_v2，DV 分支 | **优先级** | P2 高 |
| **发现阶段** | DV 构建 | **分析状态** | 🔵 已修复（CI 编译验证） |
| **根因分类** | 编码 | **关联输出** | 🔗 C097FAWVW-64 ｜ PR #609 ｜ 本文 |

> **📝 变更记录**
> * `2026-12-01`｜@Hua.Yao｜V1.0｜现象固定、根因分析、修复与 CI 编译验证

---

## 一、 缺陷概述 (Defect Summary)

### 1.1 问题描述

> J02 DV 分支（`release/FAWVW/J02_C097/DV`）编译 dia_cfg 时，`CEOLCalibration`(RID 0x8510) 与 `CAftermarketCalibration`(RID 0x8511) 的析构函数缺少 `noexcept override`，与基类 `CCusRoutineControl`（析构为 `noexcept override`）异常规范不兼容，GHS 报 #766-D，`-Werror` 升级为错误，构建中断。

### 1.2 现象与复现（原样摘录）

用户提供的根因分析原文：
> 基类 ov_dia::CCusRoutineControl 的析构函数声明为（本文件第 122 行）：`virtual ~CCusRoutineControl() noexcept override`
> 而派生类 CEOLCalibration（RID 0x8510）与 CAftermarketCalibration（RID 0x8511）的析构函数在当前 pin 死的源码里是：`virtual ~CEOLCalibration() {}`（第 312 行）、`virtual ~CAftermarketCalibration() {}`（第 350 行）
> 提交 551648295（[C097FAWVW-24]，2026-11-12）把这两处析构函数从 `virtual ~CEOLCalibration() noexcept override { }` 改成了不带 noexcept 的形式。

**期望行为**：派生类虚析构与基类 `noexcept` 规范一致，编译通过。
**实际行为**：GHS #766-D（异常规范放宽），`-Werror` 下编译失败。

### 1.3 环境矩阵

| 项 | 版本/值 | 来源 |
| :--- | :--- | :--- |
| 固件版本 / commit | mcu_app_j6_v2@release/FAWVW/J02_C097/DV@076300b2a | 分析基线 |
| 编译器 | GHS ghs202414（armv8-r，`-Werror`） | 记忆 project-c097fawvw-27 |
| 变体 | J02（FAWVW） | Story customfield_15000 |

### 1.4 分析输入与基线

| 输入 | 来源 | 说明 |
| :--- | :--- | :--- |
| 根因分析 | 用户提供 | 原样摘录于 §1.2 |
| 分析基线 | V2 工作区 `02_Workspace_J6_V2/src/mcu_app_j6_v2` | release/FAWVW/J02_C097/DV（076300b2a） |

---

## 二、 复现性与数据回放 (Reproducibility & Replay)

### 2.1 可复现性

| 复现率 | 条件 | 样本 |
| :--- | :--- | :--- |
| 每次必现 | DV 分支编译 dia_cfg 目标 | GHS #766-D ×2（两个析构） |

* **首次出现**：DV 分支引入 C097FAWVW-24（551648295，2026-11-13）；develop 线对应变更（aba4e77bc，经 PR #416）曾同源，但 develop 已单独修复。

### 2.2 现象固定与回放

* 编译告警 #766-D：派生类析构的异常规范比基类更宽松。DEV 分支第 312/350 行派生类析构无 noexcept，第 122 行基类析构为 noexcept override。

---

## 三、 根因分析 (Root Cause Analysis)

### 3.1 知识召回

| 检索源 | 关键词 | 结果 |
| :--- | :--- | :--- |
| `docs/analysis/` 历史个案 | C097FAWVW-27 / 766-D / noexcept | 命中 2026-11-17 C097FAWVW-27 报告（同源修复，仅覆盖 develop） |
| 记忆 project-c097fawvw-27 | PR #451 | develop 已由 40e8b56f1（C097FAWVW-28）修复；**DV 分支未覆盖** |
| git 历史 | CCCusRoutineControl 析构 | 2c3fd7e7d（OTHERIDCDEV-600）曾统一加 noexcept，后被 C097FAWVW-24 覆盖回退 |

### 3.2 排查过程

| # | 假设 | 验证手段 | 结果 |
| :--- | :--- | :--- | :--- |
| 1 | develop 仍坏 | `git show origin/develop:<file>` | 排除——L312/350 已含 noexcept，40e8b56f1 在历史中 |
| 2 | DV 分支坏 | `git show origin/release/FAWVW/J02_C097/DV:<file>` | 命中——L312/350 缺 noexcept，最后改动 cd2e07387(C097FAWVW-40) 未触及 |
| 3 | DV 修复从未落地 | `git branch -r --contains 40e8b56f1` | 命中——修复 commit 不在 DV 历史中 |

> 说明：初次判读误用本地 stale `develop` ref 得「develop 也坏」的结论；fetch 后以 `origin/*` 为准纠正为「仅 DV 坏」。

### 3.3 5 Whys

| 层级 | 提问 | 回答 |
| :--- | :--- | :--- |
| Why 1 | 为什么编译失败？ | 派生析构异常规范放宽于 noexcept 基类，GHS #766-D→-Werror |
| Why 2 | 为什么派生析构缺 noexcept？ | C097FAWVW-24 重写 handler 时重新生成了不带 noexcept 的析构 |
| Why 3 | 为什么 develop 修了 DV 没修？ | 修复按分支分别提交，DV 分支未同步同源修复 |
| Why 4 | 为什么同步漏了？ | 同一缺陷在两条分支各自演进，缺少「同源修复跨分支核对」环节 |

### 3.4 根因与依据

* **根因**：`cpj_fawvw/veh_j02/dia_cfg/inc/ov_dia/0x31/ov_dia_0x31_routine_by_identifier_handler.hpp:312/350` 派生析构无 `noexcept override`，与 `:122` 基类 noexcept 析构不兼容。
* **根因分类**：编码
* **代码依据**：C097FAWVW-24（DV 线 551648295）引入；develop 对应修复 40e8b56f1 未同步到 DV。
* **责任归属**：本模块缺陷。

### 3.5 影响范围评估

* 仅 DV 分支（`release/FAWVW/J02_C097/DV`）。develop 已修复。其他 OEM 变体不受影响（本文件位于 cpj_fawvw/veh_j02）。

---

## 四、 分析结论与分流 (Conclusion & Triage)

**是问题**：编码缺陷，DV 分支析构 noexcept 缺失导致编译失败，需修复 → 见五、六章。

---

## 五、 修复方案 (Fix Plan)

### 5.1 纠正措施

| # | 修改点 | 文件 | 改动说明 | 风险评估 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `~CEOLCalibration()` | ov_dia_0x31_routine_by_identifier_handler.hpp:312 | `{}` → `noexcept override {}` | 无功能影响，仅规范一致 |
| 2 | `~CAftermarketCalibration()` | ov_dia_0x31_routine_by_identifier_handler.hpp:350 | `{}` → `noexcept override {}` | 同上 |

* **正式开发关联**：Story C097FAWVW-64，PR #609 → `release/FAWVW/J02_C097/DV`。

### 5.2 预防措施

| # | 预防动作 | 落点 | 状态 |
| :--- | :--- | :--- | :--- |
| 1 | 同源缺陷跨分支核对：修复一条分支后核对 release/DV 是否同源受影响 | problem-analysis 阶段 1 定性 | 待办 |

---

## 六、 验证结果 (Verification)

* **验证方式**：CI 构建（用户在环节明确「编译通过即可，不跑台架」）。J02 GHS 无本地工具链，编译型问题走 CI/PR check（见 project-c097fawvw-27）。
* **CI 结果**：PR #609 已合并到 `release/FAWVW/J02_C097/DV`（merge commit `4b53a7fa6`，2026-12-01），CI 构建通过；DV 分支三处析构均带 `noexcept override`。
* **回归确认**：改动仅异常规范，不影响运行时行为。

---

## 七、 关闭与生命周期 (Closure & Lifecycle)

### 7.1 可复用结论

* 关键词「766-D / noexcept / ov_dia 0x31 析构 / J02 编译失败」→ 命中本篇；先分别核对 develop 与 DV 两条分支。

### 7.2 缺陷生命周期记录

| 状态 | 日期 | 操作人 | 备注 |
| :--- | :--- | :--- | :--- |
| 分析开始 | 2026-12-01 | @Hua.Yao | V2 基线建立，确认仅 DV 坏 |
| 根因确认 | 2026-12-01 | @Hua.Yao | 析构 noexcept 缺失 |
| 提交 | 2026-12-01 | @Hua.Yao | commit 984f38847 / PR #609 |
| 关闭 | 2026-12-01 | @Hua.Yao | PR #609 合并，Story C097FAWVW-64 流转已解决；已通知章泽念 |

---

## 附录：原始证据

* develop 文件析构（已修复）：L122/312/350 均 `noexcept override`
* DV 文件析构（修复前）：L122 有 noexcept，L312/350 无
* 修复 commit：984f38847（feature/C097FAWVW-64-j02-ovdia-0x31-destructor-noexcept-dv）
