# 🐞 [F4CMC-135] CMC RX 0x10 会话控制 NRC 优先级与 0x31 编程专用 RID 会话/安全/长度校验 问题分析报告

| 文档基础属性 | 内容说明 | 分析与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **问题单号** | F4CMC-131（修复 Story F4CMC-135） | **分析结论** | 🟢 是问题（三类缺陷均成立） |
| **问题主题** | 0x10 NRC 优先级错误 + 0x31 编程专用 RID 扩展会话越权执行 + F002 长度未校验 | **缺陷类型** | 功能 / 配置 |
| **分析人 / 日期** | @Hua.Yao / `2026-12-07` | **严重等级** | S2 严重（编程专用 RID 在扩展会话越权执行，含误擦写风险） |
| **项目 / 变体** | CMC RX（C088） | **优先级** | P2 高（与 JIRA 对齐） |
| **发现阶段** | 台架诊断回归（DiagnosticTester DCM 用例集 V1.1，run 20261204_173834） | **分析状态** | 🔵 已修复（V2 工作区验证性修复通过） |
| **根因分类** | 编码 | **关联输出** | 🔗 JIRA F4CMC-131 / F4CMC-135 ｜ 📋 修复用例 `tests/harness/dcm_nrc_rid_f4cmc131/` |

> **📝 变更记录**
> * `2026-12-07`｜@Hua.Yao｜V1.0｜初版：现象固定、根因收敛、V2 工作区 A/B 验证

---

## 一、 缺陷概述 (Defect Summary)

### 1.1 问题描述

CMC RX 诊断 DCM 用例回归中共 5 条 FAIL，归结为三类缺陷：(1) `10 7F 00` 返回 NRC 0x13 而非 0x12（违反 ISO 14229-1 NRC 优先级）；(2) 编程专用 RID 0xF001/0xFF00/0xFF01 在扩展会话（未解锁）下被正向执行而非拒绝（NRC 0x31）；(3) RID 0xF002 未校验请求总长度，多 1 字节的长包被当作合法执行（应 NRC 0x13）。

### 1.2 现象与复现（原样摘录自 F4CMC-131 `customfield_12007`）

**环境信息**（问题单原样）：

- 被测固件：MCU 0xF187=MN215042，0xF195 Supplier SW=SW3.0.00，0xF289 Build Time=2026-12-03 18:16
- 测试工具：DiagnosticTester DCM 用例集（V1.1），run 20261204_173834
- 结果：143 PASS / 5 FAIL / 25 SKIP

**问题 1（TC-003）0x10 会话控制：NRC 优先级错误，总长度校验先于子功能校验**

- 请求 `10 7F 00`，期望 `7F 10 12`（subFunctionNotSupported），实际 `7F 10 13`（incorrectMessageLengthOrInvalidFormat）
- ISO 14229-1：先最小长度校验(0x13)，再子功能校验(0x12)，最后总长度校验(0x13)。

**问题 2（TC-134/135/136）0x31 编程专用 RID 扩展会话越权执行**

- 前置 `10 03 -> 50 03`（扩展会话，未解锁）
- TC-134 `31 01 F0 01 00 00 00 00`（F001 CheckMemory, CMCRXJ6B-829）期望 `7F 31 31`，实际 `71 01 F0 01 00`
- TC-135 `31 01 FF 00 00 00 00 00 00 00 00 00 00`（FF00 EraseMemory, CMCRXJ6B-60）期望 `7F 31 31`，实际 `71 01 FF 00 00`
- TC-136 `31 01 FF 01`（FF01 CheckProgrammingDependencies, CMCRXJ6B-61）期望 `7F 31 31`，实际 `71 01 FF 01 00`

**问题 3（TC-140）0x31 RID 0xF002 请求长度未校验**

- 前置 `10 03 -> 50 03`；请求 `31 01 F0 02 00`（F002 无请求参数，多 1 字节），期望 `7F 31 13`，实际 `71 01 F0 02 00`。

**期望行为**：按 JIRA 需求（CMCRXJ6B-26/36/59/60/61/829）及 ISO 14229-1：0x10 按 ISO 优先级返回 0x12；F001/FF00/FF01 仅编程会话 + Boot L3 解锁可执行，其余场景 NRC 0x31（未解锁编程会话为 0x33）；F002 校验请求总长度返回 0x13。
**实际行为**：见上，共 5 条不符合。

### 1.3 环境矩阵

| 项 | 版本/值 | 来源 |
| :--- | :--- | :--- |
| 固件版本 / commit | 基线 `mcu_app_j6@feature/F4CMC-135` 源 `develop@64c068cb1`；修复 `c24a5c6c7` | V2 工作区 |
| 硬件版本 / 板卡 | J6B CMC RX EVM（MCU 0xF187=MN215042） | 问题单 |
| 测试环境 | 台架；程控电源 KORAD KA3005P（COM44）；创芯 CX-USBCANFD（ch0，500k/2M FD） | 分析现场 |
| 相关工具 | DiagnosticTester（DCM 用例集 V1.1）+ ProgramBoard 刷写（A 核串口 COM11） | tools/ |
| 编译 | gcc preset `rx-gcc-dev`（`rpu_arm_gcc`） | 分析现场 |

### 1.4 分析输入与基线

| 输入 | 来源 | 说明 |
| :--- | :--- | :--- |
| 复现步骤/现象 | 问题单 `customfield_12007` | 原样摘录于 §1.2 |
| 附件（报告/trace） | `tools/DiagnosticTester/reports/rx/dcm/runs/20261204_173834/` | report.md / trace.blf 一手证据 |
| 评论补充 | 无 | — |
| 分析基线 | V2 工作区 `02_Workspace_J6_V2/src/mcu_app_j6` | develop@64c068cb1（可编译通过） |

---

## 二、 复现性与数据回放 (Reproducibility & Replay)

### 2.1 可复现性

| 复现率 | 条件 | 样本 |
| :--- | :--- | :--- |
| 每次必现 | 台架在线，默认会话起按用例顺序发请求 | 复现用例 `tests/harness/dcm_nrc_rid_f4cmc131/testcases/f4cmc131_nrc_rid.yaml` 基线刷板后 5/5 FAIL |

* **首次/末次出现**：固件 SW3.0.00（Build 2026-12-03）仍存在。

### 2.2 现象固定与回放

基线固件刷写后运行复现用例（run `20261207_101333`），逐条与问题单一致：

```
[1] 107F00  -> 7F1013   (期望 7F1012)  FAIL
[7] 3101F00100000000 (扩展) -> 7101F00100 (期望 7F3131) FAIL
[8] 3101FF00...      (扩展) -> 7101FF0000 (期望 7F3131) FAIL
[9] 3101FF01         (扩展) -> 7101FF0100 (期望 7F3131) FAIL
[11] 3101F00200      (扩展) -> 7101F00200 (期望 7F3113) FAIL
7 条回归步骤（107F/10/100100/默认F001/1003/FE00/F002正向）全部 PASS
```

---

## 三、 根因分析 (Root Cause Analysis)

### 3.1 知识召回（看代码之前先做）

| 检索源 | 关键词 | 结果 |
| :--- | :--- | :--- |
| `docs/analysis/` 历史个案 | F4CMC-105 / prog-session / 0x31 / NRC | 命中 `2026-11-17-F4CMC-105`（prog-session 停 TX、安全访问），可复用背景 |
| `docs/design/` | RX diag routines | 无 0x31 逐 RID 会话/安全矩阵设计 |
| Obsidian Work Database | F4CMC-105 / RX 0x31 | 命中 F4CMC-105、F4CMC-98（0x31 NRC22）笔记，结论可复用 |

### 3.2 排查过程（假设-验证-排除链）

| # | 假设 | 验证手段 | 结果 |
| :--- | :--- | :--- | :--- |
| 1 | 0x10 的 NRC 由 DCM 协议栈总长度校验触发 | 走读 `Dcm_Dsd_Verification.c`：`Dcm_VerifyService`→supplier notification→`Dcm_VerifySubService`(子功能搜索→0x12，再最小长度)→`DcmDspUds_Dsc`(总长度→0x13) | 协议栈顺序本身符合 ISO |
| 2 | 于是 0x10 的 0x13 优先级来自应用侧 supplier-notification 提前判总长度 | 走读 `ov_dia_notification.cpp` `case 0x10`：先 `DataSize != 1` 判 0x13，再判子功能 | **命中**：应用侧先行返回 0x13，抢在协议栈子功能(0x12)之前 |
| 3 | 0x31 RID 是否已有会话/安全前置校验 | 走读 `idia_0x31_routine_control.cpp` `validateRequest` 调用链 + `ov_dia_0x31_*_handler.cpp` 各 RID 的 `m_validateNRC_31/_33` 覆写 | **命中**：F001/FF00/FF01 覆写为空函数，遮蔽基类，未做会话/安全判断 |
| 4 | 编程专用 RID 应解锁哪个安全等级 | 读 `J6B_Dcm_EcucValues.arxml`：`Unlocked_L3` 行 `DcmDspSecurityLevel = 9` | Boot L3 解锁后 `Dcm_GetSecurityLevel` 返回 9，对应 `idia::E_SECURITY_LEVEL_9` |
| 5 | F002 长度是否复用基类校验 | 读 `idia::CRoutineControl::m_validateNRC_13`（`reqDataLen != 3 -> 0x13`）+ 覆写为空 | **命中**：F002 覆写为空，未校验长度 |

### 3.3 5 Whys 深挖

| 层级 | 提问 | 回答 |
| :--- | :--- | :--- |
| Why 1 | 为什么 `10 7F 00` 返回 0x13？ | 应用侧 supplier-notification 在协议栈子功能校验前，先按总长度判 0x13 |
| Why 2 | 为什么应用侧要做这个校验？ | `case 0x10` 按"13>12>22"手写了顺序，与 ISO（12 > 总长度13）相反 |
| Why 3 | 为什么没察觉与 ISO 冲突？ | 需求单 CMCRXJ6B-26 口径含歧义，且应用层与协议栈职责边界不清，重复实现了协议栈职责 |
| Why 4 | 为什么 RID 会话/安全门控缺失未被拦？ | 逐 RID 覆写 `m_validateNRC_31/_33` 留空即遮蔽基类，缺少"覆写覆盖度"评审项 |
| Why 5 | 为什么覆写留空没被评审拦？ | RID 类以 TODO 骨架生成，评审聚焦功能实现，未逐项核对需求矩阵（Prog/Ext/L{1,3}） → 防腐落在"需求矩阵 vs 覆写覆盖度"对照 |

### 3.4 根因与依据

* **根因**：
  1. **0x10**：`cpj_cmc/dia_cfg/var/src/vehicle/rx/ov_dia_notification/ov_dia_notification.cpp` `case 0x10` 在 supplier-notification 回调中先按总长度判 NRC 0x13，抢占了协议栈 `Dcm_VerifySubService` 的子功能(0x12)判定，导致 0x13 先于 0x12。
  2. **0x31 F001/FF00/FF01**：`cpj_cmc/dia_cfg/var/src/vehicle/rx/0x31/ov_dia_0x31_routine_by_identifier_handler.cpp` 中三者的 `m_validateNRC_31`（会话）与 `m_validateNRC_33`（安全）均为空覆写，遮蔽基类，扩展会话未解锁即执行。
  3. **0x31 F002**：`CCheckProgramValidation::m_validateNRC_13` 为空覆写，未校验请求总长度。
* **根因分类**：编码（应用层重复实现/遗漏实现协议栈职责）
* **代码依据**：`ov_dia_notification.cpp:78-95`（基线 case 0x10）；`ov_dia_0x31_routine_by_identifier_handler.cpp:203-229 / 743-769 / 806-832`（F001/FF00/FF01 空覆写）、`:259-267`（F002 空覆写）；协议栈顺序 `Dcm_Dsd_Verification.c` `Dcm_VerifySubService`；`idia_0x31_routine_control.cpp` `validateRequest` 调用序（min-len→registry→session(31)→security(33)→subfn(12)→length(13)→22→24→21）。
* **责任归属**：本模块（cpj_cmc ov_dia 应用层）缺陷。

### 3.5 影响范围评估

* 三类均属 cpj_cmc RX 变体应用层：`ov_dia_notification.cpp` case 0x10 与 `ov_dia_0x31_*_handler.cpp`。0x11/0x85/0x3E 的 case 存在同款"13>12"手写模式（潜在同类缺陷），本次按最小化修复仅改 0x10，其余列为预防项（见 §5.2）。F001/FF00/FF01 当前为 TODO 骨架（未真实擦写），故"误擦写风险"为规范级而非已实现路径的风险。

---

## 四、 分析结论与分流 (Conclusion & Triage)

**🟢 是问题**：三类均为应用层编码缺陷——应用重复实现协议栈职责且顺序与 ISO 相反、编程专用 RID 会话/安全门控缺失、F002 长度校验缺失；均有需求矩阵与 ISO 14229-1 明确依据。经用户确认立项 Story F4CMC-135。

**遗留疑点**：无。

---

## 五、 修复方案 (Fix Plan)

### 5.1 纠正措施（治此件，最小化修复）

| # | 修改点 | 文件 | 改动说明 | 风险评估 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | 0x10 委托协议栈 | `ov_dia_notification.cpp` `case 0x10` | 删除应用侧总长度(0x13)/子功能(0x12)校验，交由 DCM 栈按 ISO 顺序处理；仅保留编程会话(sf 0x02)的 0x22 电压/车速条件 | 协议栈已验证 ISO 顺序；回归 107F/10/100100 全 PASS |
| 2 | F001 会话/安全门控 | `CCheckMemory::m_validateNRC_31/_33` | 会话≠PROGRAMMING → 0x31；安全≠E_SECURITY_LEVEL_9 → 0x33 | 编程专用，扩展会话即拒；正向编程+L3 解锁仍可执行（已验证） |
| 3 | FF00 会话/安全门控 | `CEraseMemory::m_validateNRC_31/_33` | 同上 | 同上 |
| 4 | FF01 会话/安全门控 | `CCheckProgrammingDependencies::m_validateNRC_31/_33` | 同上 | 同上 |
| 5 | F002 长度校验 | `CCheckProgramValidation::m_validateNRC_13` | 委托 `idia::CRoutineControl::m_validateNRC_13`（reqDataLen≠3 → 0x13） | F002 无请求参数，正向仍 7101F00200 |

* **交接物**：V2 工作区 `feature/F4CMC-135-rx-dcm-nrc-priority-prog-rid-checks`，commit `c24a5c6c7`。
* **正式开发关联**：Story F4CMC-135；PR #2438（→ develop）。

### 5.2 预防措施（治同类）

| # | 预防动作 | 落点 | 状态 |
| :--- | :--- | :--- | :--- |
| 1 | 0x11/0x85/0x3E 的 supplier-notification 存在同款"13>12"手写模式，建议后续统一改为委托协议栈 | `ov_dia_notification.cpp` 其余 case | 待办（本次不扩范围） |
| 2 | 逐 RID 覆写 `m_validateNRC_31/_33/_13` 需对照需求矩阵（Prog/Ext/L1/L3）做"覆写覆盖度"评审 | 诊断 RID 开发评审 checklist | 待办 |

---

## 六、 验证结果 (Verification)

* **验证性修复（V2 工作区）**：
  * 编译：gcc preset `rx-gcc-dev` 通过（`rpu_arm_gcc`）
  * 刷写：ProgramBoard `rx_mcu.json`（gcc 图 `int_rpu_arm8r5_arm_gnu.img`，A 核 COM11 / 电源 COM44），2026-12-07
  * 验证 A/B（同一复现用例 `tests/harness/dcm_nrc_rid_f4cmc131/testcases/f4cmc131_nrc_rid.yaml`）：
    * 基线刷板 run `20261207_101333`：**PASS 7 / FAIL 5**（5 条缺陷全红，与问题单一致）
    * 修复刷板 run `20261207_101830`：**PASS 12 / FAIL 0**（5 条转绿，7 条回归不破）
  * 正向守卫 `f4cmc131_positive_prog.yaml` run `20261207_101933`：**6/6 PASS** —— `10 03→10 02`（编程会话）+ Boot L3 解锁(`27 11/27 12 -> 67 12`) 后 F001→`7101F00100`、FF01→`7101FF0100` 正向执行，证明 `E_SECURITY_LEVEL_9` 门控正确、未过度拦截合法编程流程。
* **回归确认**：107F→12、10→13、100100→13、默认会话 F001→7F、FE00→33、F002 正向→正响应，全部保持。
* **正式提交后验证**：PR #2438 合并后版本复验（待回填）。

---

## 七、 关闭与生命周期 (Closure & Lifecycle)

### 7.1 可复用结论

* 关键词"0x10 NRC 优先级/13>12"→ 本篇：应用 supplier-notification 覆盖了协议栈职责导致 NRC 顺序错误，修复即删除应用侧长度/子功能校验。
* 关键词"编程专用 RID 越权/FF00 F001"→ 本篇：逐个空覆写 `m_validateNRC_31/_33` 遮蔽基类；门控 = PROGRAMMING_SESSION + E_SECURITY_LEVEL_9。

### 7.2 缺陷生命周期记录

| 状态 | 日期 | 操作人 | 备注 |
| :--- | :--- | :--- | :--- |
| 发现（报告） | 2026-12-04 | 测试/Reporter | F4CMC-131 |
| 分析开始 | 2026-12-07 | @Hua.Yao | V2 基线建立 |
| 根因确认 | 2026-12-07 | 用户确认 | 三类均成立 |
| 修复验证通过 | 2026-12-07 | @Hua.Yao | 基线 7P/5F → 修复 12P/0F；正向 6/6 |
| 正式提交 | 2026-12-07 | @Hua.Yao | commit `c24a5c6c7` / PR #2438 |
| 关闭 | 待定 | — | PR 合并后 F4CMC-131 → IMPLEMENTED |

---

## 附录：原始证据

* 基线红/修复绿/正向守卫运行产物：`tests/harness/dcm_nrc_rid_f4cmc131/logs/`（`f4cmc131_nrc_rid/20261207_101333` 红、`20261207_101830` 绿、`f4cmc131_positive_prog/20261207_101933` 正向）
* 问题单一手报告：`tools/DiagnosticTester/reports/rx/dcm/runs/20261204_173834/`
