# 🐞 [C097FAWVW-85] J02 DCM 默认会话服务级 NRC 不合规 问题分析报告

| 文档基础属性 | 内容说明 | 分析与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **问题单号** | C097FAWVW-85 | **分析结论** | 🟢 是问题（问题 1/2 转正式修复；问题 3 为测试用例期望错误，固件不改） |
| **问题主题** | 默认会话依赖服务返回 NRC 0x7E/0x31 而非 ISO 14229-1 服务级 NRC 0x7F | **缺陷类型** | 配置（代码生成器配置输出） |
| **分析人 / 日期** | @Hua Yao / `2026-12-03` | **严重等级** | S3 一般（诊断一致性，不影响功能执行） |
| **项目 / 变体** | J02（FAWVW，mcu_app_j6_v2 / `cpj_fawvw/veh_j02`） | **优先级** | P1（与 JIRA 一致） |
| **发现阶段** | 台架自动化 DCM 全量测试 | **分析状态** | 🔵 已修复（待 PR 合并） |
| **根因分类** | 配置（Dcm_AutoGen 对带子功能服务不写服务级会话引用） | **关联输出** | 🔗 [C097FAWVW-85](https://jira.imotion.ai:7070/browse/C097FAWVW-85) ｜ 🔗 [C097FAWVW-86](https://jira.imotion.ai:7070/browse/C097FAWVW-86) ｜ 📋 Obsidian 工作笔记 |

> **📝 变更记录**
> * `2026-12-03`｜@Hua Yao｜V1.0｜初版：现象固定、根因分析与正规路径修复验证

---

## 一、 缺陷概述 (Defect Summary)

### 1.1 问题描述

在默认会话下调用会话不可用的服务 0x11 / 0x27 / 0x28 / 0x85 时，ECU 返回 NRC 0x7E（subFunctionNotSupportedInActiveSession）；调用 0x31 例程控制时返回 NRC 0x31（requestOutOfRange）。ISO 14229-1 要求服务级会话不可用时优先返回 NRC 0x7F（serviceNotSupportedInActiveSession）。

### 1.2 现象与复现（原样摘录）

来源问题单 C097FAWVW-85 Problem Description（`customfield_12007`）。

【背景与被测版本】
- 项目 / 变体：FAWVW J02
- 固件版本：MCU 编译时间 2026-12-03 11:21 / Supplier SW: I210v2 / App SW: D001 / Boot SW: 0001
- 测试方式：DiagnosticTester 自动化 DCM 全量测试报告（DoCAN 500k/2M，Req 0x754 / Resp 0x75C）
- 执行结果：PASS 134 / FAIL 10 / TIMEOUT 0 / SKIP 20（TC-146 0x36/0x37/0x38 为 DoCAN 协议本身不支持，非缺陷；其余 9 项失败归为以下 3 类）

【问题 1】默认会话拒绝 0x11 / 0x27 / 0x28 / 0x85 返回 NRC 0x7E
- TC-013（0x10 S3 超时后验锁态）：发 `27 03`，期望 `7F 27 7F`，实际 `7F 27 7E`
- TC-014：发 `11 01`，期望 `7F 11 7F`，实际 `7F 11 7E`
- TC-088：发 `27 03`，期望 `7F 27 7F`，实际 `7F 27 7E`
- TC-099：发 `28 01 01`，期望 `7F 28 7F`，实际 `7F 28 7E`
- TC-154：发 `85 02`，期望 `7F 85 7F`，实际 `7F 85 7E`

【问题 2】默认会话调用 0x31 例程控制返回 NRC 0x31
- TC-129：发 `31 01 85 10 00`（RID 0x8510 EOL Calibration），期望 `7F 31 7F`，实际 `7F 31 31`
- TC-130：发 `31 01 85 11 00`（RID 0x8511 Aftermarket Calibration），期望 `7F 31 7F`，实际 `7F 31 31`
- TC-131：发 `31 01 02 03`（RID 0x0203 Check Programming Preconditions），期望 `7F 31 7F`，实际 `7F 31 31`

【问题 3】0x22 多 DID 拼接返回 NRC 0x13 而非 0x14
- TC-042：发送 20 个 DID 拼接读请求，期望 `7F 22 14`，实际 `7F 22 13`

**期望行为**：ISO 14229-1 服务级会话校验先于子功能/RID 校验；默认会话不可用时返回 NRC 0x7F。
**实际行为**：服务级会话掩码为 0xffffffff（全会话放行），请求落入子功能级返回 0x7E，或落入 0x31 RID handler 返回 0x31。

### 1.3 环境矩阵

| 项 | 版本/值 | 来源 |
| :--- | :--- | :--- |
| 固件版本 / commit | 基线 `2026-12-03 11:21` 构建；修复分支基于 `cfbcba291` | 问题单 / 分析基线 |
| 硬件版本 / 板卡 | J6B EVM PLUS V1.0 | ProgramBoard 配置 |
| 测试环境 | 台架，程控电源 KORAD KA3005P（COM44），创芯 CX-USBCANFD | 验证记录 |
| 相关工具/诊断仪 | DiagnosticTester（`configs/j02/j02_cx.yaml`） | 本仓库 |
| 软件依赖 | version_did develop `3dc1642`；zos_msg develop | V2 工作区 |

### 1.4 分析输入与基线

| 输入 | 来源 | 说明 |
| :--- | :--- | :--- |
| 复现步骤/现象 | 问题单 `customfield_12007` | 原样摘录于 §1.2 |
| 附件(日志/报文/截图) | 问题单 attachment | 基线报告 `tools/DiagnosticTester/reports/j02/dcm/runs/20261203_141920/`（report.html/xlsx/trace.blf） |
| 评论补充 | 问题单 comment | 无 |
| 分析基线 | V2 工作区 `02_Workspace_J6_V2` | mcu_app_j6_v2 分支 `feature/C097FAWVW-86-j02-dcm-nrc-compliance`（基于 develop `cfbcba291`） |

---

## 二、 复现性与数据回放 (Reproducibility & Replay)

### 2.1 可复现性

| 复现率 | 条件 | 样本 |
| :--- | :--- | :--- |
| 每次必现 | 默认会话下发 `11 01` / `27 03` / `28 01 01` / `85 02` / `31 01 <RID>` | 自动化报告每次复现，手工复测一致 |

* **首次/末次出现**：2026-12-03 自动化基线（问题单）；修复前最新版本仍存在。

### 2.2 现象固定与回放

* **异常发生时的软硬件状态**：默认会话、未解锁。服务级会话掩码 0xffffffff 放行后，进入子功能校验（0x7E）或 0x31 RID handler（0x31）。
* **报文回放**：见基线报告 trace.blf；关键帧为上述请求/负响应成对出现。

---

## 三、 根因分析 (Root Cause Analysis)

### 3.1 知识召回(看代码之前先做)

| 检索源 | 关键词 | 结果 |
| :--- | :--- | :--- |
| `docs/analysis/` 历史个案 | C097FAWVW / DCM NRC / 0x7F | 无同名个案；同类修复参考本仓库 Dcm_AutoGen 问卷导入类记录 |
| `docs/design/` 设计方案 | Dcm / 问卷导入 | 无直接命中 |
| Obsidian Work Database 笔记 | C097FAWVW-86 / J02 DCM | 命中「J02 DCM correct NRC for default-session services and RoutineControl」（本工作项）、「J02 Add RID 0x0203 Check Programming Preconditions」（0x31 handler 先例）、「J02 Change Diagnostic Function V3/V4」（DCM 会话参数） |

### 3.2 排查过程(假设-验证-排除链)

| # | 假设 | 验证手段 | 结果 |
| :--- | :--- | :--- | :--- |
| 1 | DCM 服务表未配置服务级会话限制 | 生成 arxml 中检查 `DcmDsdSidTabSessionLevelRef` | 命中——0x11/0x27/0x28/0x31/0x85 服务容器无任何服务级会话引用，反序列化后掩码为 0xffffffff |
| 2 | 问卷数据本身缺少会话信息 | 对照问卷 Service List 子功能会话列 | 排除——子功能行会话数据与 OEM 2.Service 矩阵一致 |
| 3 | Dcm_AutoGen 生成器丢失服务级引用 | 走读 `Create_DcmDsdServices.py::_create_service` | 命中——仅 `not has_sub` 时写服务级引用，带子功能服务一律不写 |
| 4 | 0x31 另有 RID handler 提前返回 0x31 | 走读 0x31 handler + DCM 校验顺序 | 部分命中——RID 在非扩展会话返回 0x31；但服务级掩码修复后服务级校验先拦截，符合 ISO 14229-1 |
| 5 | TC-042 响应超长可达 | 计算 20 DID 理论响应长度 | 排除——约 1853 B < DCM resMaxDataLen 4094 B，0x14 不可达；0x13 来自 OEM 0x22 单次 5-DID 上限 |

### 3.3 5 Whys 深挖

| 层级 | 提问 | 回答 |
| :--- | :--- | :--- |
| Why 1 | 为什么默认会话返回 0x7E/0x31 而不是 0x7F？ | 服务级会话掩码为全放行，失败在子功能/RID 层才出现 |
| Why 2 | 为什么服务级掩码是全放行？ | 生成的 arxml 中带子功能服务没有 `DcmDsdSidTabSessionLevelRef`，ISOLAR 缺省生成 0xffffffff |
| Why 3 | 为什么没有生成服务级会话引用？ | `Create_DcmDsdServices.py` 只在“无子功能”分支写服务级 session/security 引用 |
| Why 4 | 为什么生成器这样设计？ | 设计假设“子功能级会话校验足够”，未覆盖 ISO 服务级优先返回 0x7F 的语义 |
| Why 5 | 为什么评审/测试没拦住？ | 自动化用例未覆盖“带子功能服务的服务级 NRC”，直到本轮 DCM 全量报告才暴露 |

### 3.4 根因与依据

* **根因**：Dcm_AutoGen 对带子功能的 DCM 服务不写服务级会话引用，ISOLAR 生成的服务级掩码为 0xffffffff；默认会话请求越过服务级校验，落到子功能级返回 0x7E（0x31 落到 RID handler 返回 0x31）。
* **根因分类**：配置（代码生成器输出）
* **代码依据**：
  * `tools/autosar_gen/Dcm_AutoGen/Dcm_AutoGen_Etas/gen_dcm_arxml/Create_DcmDsdServices.py::_create_service`——仅有子功能时未调用 `_add_permission_refs` 于服务层
  * 生成的 `cpj_fawvw/veh_j02/autosar/BswRta/ecu_config/bsw/gen/J6B_Dcm_EcucValues.arxml`——服务容器无 `DcmDsdSidTabSessionLevelRef`
  * 生成代码 `cpj_fawvw/veh_j02/autosar/BswRta/src/bsw/Dcm/Dcm_Lcfg_Dsd.c`——服务表会话掩码 0xffffffff
* **责任归属**：本模块（Dcm_AutoGen 生成器）缺陷；问卷数据与 OEM 矩阵一致。

### 3.5 影响范围评估

* 影响所有使用 Dcm_AutoGen 生成 DCM 服务表的 J6 变体：带子功能且会话受限的服务均可能在默认会话返回 0x7E/0x31，而非 0x7F。
* 本轮修改 J02 develop 与 DV 两条线：develop 走正规路径（问卷 → 生成器 → ISOLAR 重生成）；DV 线不重生成，移植 develop 产物后在 `Dcm_Lcfg_Dsd.c` 手工打 `J02PATCH P1`，保留 DV 特有需求 C097FAWVW-25（0x11 默认会话无解锁可用）。
* 服务级掩码改为数据驱动后，0x19 收紧为 Default|Extended（编程会话返回 0x7F）；0x14/0x22/0x2E 在 HEAD 中已是正确值，无变化。

---

## 四、 分析结论与分流 (Conclusion & Triage)

**是问题**：问题 1/2 均为 Dcm_AutoGen 生成器缺陷导致的服务级会话校验缺失，需修复；问题 3（TC-042）为测试用例期望错误——20 DID 响应约 1853 B 未超 resMaxDataLen 4094 B，NRC 0x14 不可达，实际 0x13 来自 OEM 0x22 单次 5-DID 上限，固件不改，仅修正测试期望。

---

## 五、 修复方案(仅"是问题") (Fix Plan)

### 5.1 纠正措施(Corrective Action,治此件)

| # | 修改点 | 文件 | 改动说明 | 风险评估 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | 生成器为带子功能服务写服务级会话并集 | `tools/autosar_gen/Dcm_AutoGen/Dcm_AutoGen_Etas/gen_dcm_arxml/Create_DcmDsdServices.py` | `has_sub` 分支按子功能行会话并集写服务级 session 引用；安全级别仍只在子功能层 | 低；0x33 判定顺序不变 |
| 2 | 重新生成 DCM arxml 与服务表 | `J6B_Dcm_EcucValues.arxml`、`Dcm_Lcfg_Dsd.c` | 服务级掩码：0x11/0x27/0x31→0x6，0x28/0x85→0x4；0x19→0x5；0x10/0x3E 显式 0x7 | 低；ISOLAR 连带产物已按 §1.5 丢弃 |
| 3 | 问卷 History 升版 | `UDS_Diagnostic_Questionnaire_J02.xlsx` | V1.9 记录生成规则变化，数据单元格未改 | 无 |
| 4 | 修正 TC-042 测试期望 | `reports/j02/dcm/01_test_items.yaml`、`02_testcases.yaml` | 期望 `7F2214` → `7F2213` 并注明 OEM 5-DID 上限 | 无（测试资产） |

* **交接物**：
  * develop：V2 工作区分支 `feature/C097FAWVW-86-j02-dcm-nrc-compliance`，commit `353d46a1c`（DCM）、`c92083de2`（idia 0x11 复位流程），PR #660（已合并）
  * DV：V2 工作区分支 `feature/C097FAWVW-86-j02-dcm-nrc-compliance-dv`（基于 `release/FAWVW/J02_C097/DV` `6741abccc`），commit `ba69bbb15`，PR #664
* **正式开发关联**：Story C097FAWVW-86

### 5.2 预防措施(Preventive Action,治同类)

| # | 预防动作 | 落点 | 状态 |
| :--- | :--- | :--- | :--- |
| 1 | 生成器默认按子功能会话并集生成服务级引用，防止 0x7F 路径缺失 | Dcm_AutoGen | 已更新 |
| 2 | 保留 C85 A/B 回归用例，覆盖 0x11/0x27/0x28/0x31/0x85 默认会话 0x7F 与子功能 0x7E 回归 | `tests/harness/dcm_nrc_c85/` | 已新增 |
| 3 | DCM 全量报告基线固化 0x19/0x2E/0x14 等服务级会话行为 | `tools/DiagnosticTester/reports/j02/dcm/` | 已更新 TC-042 |
| 4 | DV 线 0x11 权限以 `J02PATCH P1` 显式保留，ISOLAR 重生成后按标记重放 | `Dcm_Lcfg_Dsd.c`（DV 分支） | 已新增 |

---

## 六、 验证结果(仅"是问题") (Verification)

* **验证性修复（V2 工作区）**：
  * 编译：`imobuilder build mcu_app_j6_v2 -r -x parking_dr uper_app`，exit 0，0 error
  * 刷写：ProgramBoard J6B，COM11 / PSU COM44，镜像 `int_rpu_arm8r5_arm_j02_gnu.img`，2026-12-03 16:12
  * A/B 对照：
    * 基线（11:21 固件）DCM 全量报告：PASS 134 / FAIL 10
    * 修复后专项用例 `tests/harness/dcm_nrc_c85`：PASS 21 / FAIL 0（5× 0x7F + 3× 0x31→0x7F 全部转绿，0x7E/0x7E 回归保持）
    * 修复后 DCM 全量报告：PASS 143 / FAIL 1（仅 TC-042）
    * 修正 TC-042 期望后全量报告：**PASS 144 / FAIL 0 / TIMEOUT 0 / SKIP 20（100%）**，目录 `reports/j02/dcm/runs/20261203_161623/`
* **回归确认**：子功能级 NRC 0x7E 路径（`10 02` 默认会话、`27 11` 扩展会话）未被误改；0x19 编程会话按问卷收紧，全量报告无回归。
* **正式提交后验证**：PR 合并后版本复验，待回填。

---

## 七、 关闭与生命周期 (Closure & Lifecycle)

### 7.1 可复用结论

* 关键词：DCM 0x7E 而非 0x7F、0x31 返回 0x31、服务级会话、DcmDsdSidTabSessionLevelRef → 命中本篇。
* 快速路径：先查生成 arxml 中目标服务容器是否有 `DcmDsdSidTabSessionLevelRef`；无则查 Dcm_AutoGen `Create_DcmDsdServices.py` 的服务级引用分支。

### 7.2 缺陷生命周期记录

| 状态 | 日期 | 操作人 | 备注 |
| :--- | :--- | :--- | :--- |
| 发现(报告) | 2026-12-03 | 自动化测试 | 问题单 C097FAWVW-85 创建 |
| 分析开始 | 2026-12-03 | @Hua Yao | V2 基线建立 |
| 根因确认 | 2026-12-03 | @Hua Yao | 问题 1/2 缺陷、TC-042 测试期望错误 |
| 修复验证通过 | 2026-12-03 | @Hua Yao | A/B 对照 PASS 144/0 |
| 正式提交 | 2026-12-03 | @Hua Yao | commit `353d46a1c` / `c92083de2`，PR #660（develop，已合并） |
| DV 交付 | 2026-12-03 | @Hua Yao | commit `ba69bbb15`，PR #664（DV 线，J02PATCH P1 保留 0x11 权限，未做本地编译/台架验证） |
| 关闭 | 2026-12-03 | @Hua Yao | PR #660（develop）、#664（DV）均合并；Story C097FAWVW-86 已解决，问题单推进至 IMPLEMENTED |

---

## 附录:原始证据

* 基线报告：`tools/DiagnosticTester/reports/j02/dcm/runs/20261203_141920/`
* 修复后报告：`tools/DiagnosticTester/reports/j02/dcm/runs/20261203_161623/`
* 专项 A/B 用例：`tests/harness/dcm_nrc_c85/testcases/dcm_nrc_c85.yaml`，日志 `tests/harness/dcm_nrc_c85/logs/dcm_nrc_c85/20261203_161315/`
