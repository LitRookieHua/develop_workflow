# 🐞 [F4CMC-241/批次2] CMC RX 诊断批次2 问题分析报告（F4CMC-184/185/186/187/188/190/191/192/193/199）

| 文档基础属性 | 内容说明 | 分析与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **问题单号** | F4CMC-184/185/186/187/188/190/191/192/193/199（Story F4CMC-241） | **分析结论** | 🟢 是问题（8 单代码修复）；🟡 186/190 无需修码（行为符合设计） |
| **问题主题** | CMC RX 诊断批次 2：会话/安全/时延/对齐等 10 项诊断缺陷 | **缺陷类型** | 功能（184/188/191/193/199）、配置（185/191）、性能（187）、其他（192 对齐） |
| **分析人 / 日期** | @Hua.Yao / `2026-12-15` | **严重等级** | S3 一般（诊断功能项，个别概率性 P2 超时影响产线节拍） |
| **项目 / 变体** | CMC_RX_J6B（cpj_cmc/vehicle/rx） | **优先级** | P3 中（与 JIRA 一致） |
| **发现阶段** | 台架集成测试（客户测试包回归） | **分析状态** | 🔵 已修复（develop PR 待合） |
| **根因分类** | 编码 6 项 / 配置 2 项 / 非缺陷 2 项（见 §3.4 明细） | **关联输出** | 🔗 JIRA Story F4CMC-241 ｜ 📋 Obsidian 笔记 CMC RX diag batch2 |

> **📝 变更记录**
> * `2026-12-15`｜@Hua.Yao｜V1.0｜初版：十单定性、8 项修复、A/B 验证（基线红→修复绿）

---

## 一、 缺陷概述 (Defect Summary)

### 1.1 问题描述

> 客户测试包对 CMC_RX ECU 回归出 10 张诊断问题单。经 ISO 14229 与客户需求（CMCRXJ6B）双重比对定性：8 项为真实缺陷（0x28 编程会话掩码、车速阈值、P2 首帧时延、0x10 功能寻址、编程会话 DID 读取、F197 对齐、0x2E F15A 安全等级、0x31 FE00 响应长度），2 项（186 车速丢失保持旧值、190 0x19 快照值）行为符合设计无需修码。

### 1.2 现象与复现（原样摘录，按单号）

| 单号 | 现象（客户测试包/台架复现） | 期望 |
| :--- | :--- | :--- |
| 184 | 编程会话下发 `28 00 01` 回 `68 00`（正响应） | `7F 28 7F`（编程会话禁用通信控制） |
| 185 | 车速 3.0<v≤5.0 km/h 时 `10 02` 回 `7F 10 22` | 阈值应为 >5 km/h 才拒（5.0 须正响应 `50 02`） |
| 186 | 车速信号丢失后 `10 02` 仍回 `7F 10 22`（旧值） | 期望取默认 0（实测 >3s Com 超时后即恢复，见 §六） |
| 187 | `19 02 0F`/`10 03`/`14 FF FF FF` 首帧响应 60~80ms，概率性 >50ms | P2 ≤50ms（概率 4-5/10） |
| 188 | 功能寻址 `10 02` 收到正响应 `50 02` | 功能寻址 1002 须无响应 |
| 190 | `19 02 09` 快照值与预期不符 | 实测定性非缺陷（快照值动态，见 §四） |
| 191 | 编程会话读 F186/D101/D102/D119/D199 回 `7F 22 31` | `62 <DID>` 正响应 |
| 192 | `22 F197` 回 `62 F197 4D464B 20×7`（左对齐） | 右对齐：`20×7 4D464B`（填充在前） |
| 193 | Boot(L3) 解锁后编程会话 `2E F15A` 回 `7F 2E 33` | `6E F15A` |
| 199 | `31 01 FE00` 回 `71 01 FE 00 00`（5 字节） | 恰 `71 01 FE 00`（4 字节） |

### 1.3 环境矩阵

| 项 | 版本/值 | 来源 |
| :--- | :--- | :--- |
| 固件版本 / commit | mcu_app_j6@develop@c8a5213bc（基线）/ feature/F4CMC-241（修复） | V2 工作区 |
| 硬件版本 / 板卡 | J6B MCU EVM PLUS | 台架 |
| 测试环境 | 台架，程控电源 KA3005P，CAN 卡 CX-USBCANFD | harness |
| 相关工具/诊断仪 | DiagnosticTester（本仓库 tools/）+ batch2 speed-case harness | — |

### 1.4 分析输入与基线

| 输入 | 来源 | 说明 |
| :--- | :--- | :--- |
| 复现步骤/现象 | 各问题单 Problem Description（customfield_12007） | 已原样同步至 Obsidian 笔记 |
| 附件（日志/报文） | 各问题单 attachment（CANoe trace） | 定性依据 |
| 分析基线 | V2 工作区 mcu_app_j6@develop@c8a5213bc | 可编译、可刷写、可复现 |
| 复现 harness | `tests/harness/dcm_diag_batch2_f4cmc241/` | 主用例 26 步 + 车速脚本 5 断言 |

---

## 二、 复现性与数据回放 (Reproducibility & Replay)

### 2.1 可复现性

| 单号 | 复现率 | 条件 |
| :--- | :--- | :--- |
| 184/185/188/191/192/193/199 | 每次必现 | 对应会话/寻址/解锁状态 |
| 187 | 概率性（约 40-50%） | 首帧时延 50~80ms 波动，与 DSD 状态机调度周期相关 |
| 186/190 | 每次必现（但为设计行为） | 见 §四 |

### 2.2 现象固定与回放（基线红，2026-12-15，run 20261215_173159 + speed_cases_20261215_173241）

* 主用例基线：**PASS 13 / FAIL 11 / TIMEOUT 2（26 步）**
  * 184：`280001` → `6800`（期望 7F287F）
  * 191：F186/D119/D101/D102/D199 → `7F2231` ×5
  * 193：`2EF15A...` → `7F2E33`
  * 199：`3101FE00` → `7101FE0000`（多一字节 00）
  * 192：`22F197` → `62F1974D464B20202020202020`（左对齐）
  * 188：功能寻址 `1002` → `5002003200C8`（有响应）
  * 187：`19020F`/`1003` 首响应 TIMEOUT（>50ms）；`14FFFFFF` 78ms（另一轮）
  * 1 项 FAIL 为用例笔误（编程会话下 1003 期望写成 5003，实际 7F107E 属正确掩码行为，已修正用例）
* 车速脚本基线：**PASS 4 / FAIL 1**——`185-1002 speed=5.0 → 7F1022`（红，阈值错）；5.1→7F1022、停发即时→7F1022、停发>3s→5002 均 PASS
* 完整日志：`tests/harness/dcm_diag_batch2_f4cmc241/logs/f4cmc241_diag_batch2/20261215_173159/`、`logs/speed_cases_20261215_173241/`

---

## 三、 根因分析 (Root Cause Analysis)

### 3.1 知识召回（看代码之前先做）

| 检索源 | 关键词 | 结果 |
| :--- | :--- | :--- |
| `docs/analysis/` | DSD 首响应/P2/FORCE_RCRRP | 命中 GAC T68 同型修复（T68PATCH P1 + [IDC patch]，已移植，见 §3.4-187） |
| `docs/analysis/` | F197 对齐 | 命中 D19A 右对齐先例（CMCRXJ6B-1410，`Dcm_Lcfg_Dsd` 同文件 D19A handler） |
| Obsidian 笔记 | RX BS_328h / 车速 | 命中 [[RX BS_328h CRC定性]]（车速报文 E2E 构造复用） |

### 3.2 排查过程（假设-验证-排除链）

| # | 单号 | 假设 | 验证手段 | 结果 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | 187 | CanTp/DSL 层发送延迟 | 走读 Dcm_Dsd_StateMachine + 对比 GAC T68 已修版本 | **命中**：内部/外部服务首周期 PENDING 未即时转 0x78，等 DSL P2ServerMax 到期才发首帧（50ms+1 调度周期 → 60-80ms） |
| 2 | 193 | F15A 表项会话/安全等级配置错 | 读 did_lookup_table F15A 行 | 排除（会话/等级均含 PROGRAMMING）；继续查 `m_getActiveSecLevelEnumValue`——**命中** `case 17:` 死值，boot(L3) 实际 SecLevel=9（`idia::E_SECURITY_LEVEL_9`）永不匹配 |
| 3 | 192 | handler 拷贝偏移错 | 读 F197 handler | **命中**：`memcpy(l_data_au8, ...)` 从 0 拷贝（左对齐）；且数据源 `g_DidData_F197_au8` 为生成代码 `"MFK          "`（右侧已填充），须先去尾随空格再右移 |
| 4 | 188 | DCM 功能寻址抑制缺失 | 读 ov_dia_notification 0x10 case | **命中**：0x27/0x2E/0x31 均有 `ReqType == DCM_FUNCTIONAL_REQUEST → DCM_E_REQUEST_NOT_ACCEPTED` 抑制，0x10 无 |
| 5 | 186 | net 层无超时置默认机制 | 走读 Com 超时/ComSignalReset + 台架实测 | **排除**：停发 >3s 后 Com 超时置 SNA → GetVehicleSpeed 返回 0，1002 恢复正响应；3s 内保持旧值属 net 层设计语义 |
| 6 | 190 | 快照记录值错误 | 台架读 `19 02 0F` 与 DTC 记录状态对照 | **排除**：快照值为发生时动态采集（0x88 车速类信号受 E2E/有效性影响），非缺陷 |

### 3.3 5 Whys 深挖（以 187 为例，其余同型）

| 层级 | 提问 | 回答 |
| :--- | :--- | :--- |
| Why 1 | 首帧为何 >50ms？ | 服务 handler 首周期返回 PENDING 后，DSD 等待 DSL P2ServerMax（50ms）到期才发 NRC 0x78 |
| Why 2 | 为何不立即发 0x78？ | `Dcm_CallService` 对首周期 PENDING 无 FORCE_RCRRP 转换（GAC T68 已修同型缺陷，RX 基线未含） |
| Why 3 | 为何 RX 未同步该修复？ | T68 补丁按项目逐个移植，无跨项目自动同步机制 |
| Why 4 | 为何评审没拦住？ | 客户需求 P2 ≤50ms 在 RX 变体首次触发（客户前期未测时延） |
| Why 5 | 流程缺口？ | 跨项目 BSW 补丁无台账；建议沉淀到 autosar-code-generation.md patch 库索引（预防动作见 §5.2） |

### 3.4 根因与依据（按单号明细）

| 单号 | 根因 | 分类 | 代码依据 |
| :--- | :--- | :--- | :--- |
| 184 | 0x28 服务行与子表（sub 0x0/0x3）Allowed sessions 掩码 0x6（Prog\|Ext），含 Programming | 配置 | `Dcm_Lcfg_Dsd.c:273-297`（子表）、`:465`（服务行） |
| 185 | 0x10/0x11/0x27/0x28/0x2E/0x85 六处车速条件写 `> 3.0f`（客户需求 5 km/h） | 编码 | `ov_dia_notification.cpp:89,113,141,172,185,220` |
| 186 | 非缺陷：3s 内保持旧值为 net 层超时窗口设计语义 | 非缺陷 | Com 超时 3s → ComSignalReset SNA → GetVehicleSpeed=0（台架实测） |
| 187 | `Dcm_CallService` 内/外分支首周期 PENDING 未转 FORCE_RCRRP | 编码 | `Dcm_Dsd_StateMachine.c:483-535`（GAC T68 同型补丁移植） |
| 188 | 0x10 case 缺功能寻址抑制分支 | 编码 | `ov_dia_notification.cpp` case 0x10 |
| 190 | 非缺陷：快照值动态采集，行为符合 DEM 设计 | 非缺陷 | `19 02 0F` 实测 |
| 191 | 五个 DID 表项 readSession 为 DEFAULT_EXTENDED，缺 Programming | 配置 | `ov_dia_did_lookup_table.cpp:178,179,184,186,206` |
| 192 | F197 handler 从偏移 0 拷贝（左对齐），且数据源右填充未剪裁 | 编码 | `ov_dia_0x22_read_data_by_identifier_handler.cpp:608-620`；`version_did.cpp`（生成）`"MFK          "` |
| 193 | `m_getActiveSecLevelEnumValue` 硬编码 `case 17:`，boot(L3)=E_SECURITY_LEVEL_9(=9) 永不命中 | 编码 | `ov_dia_did_lookup_table.cpp:131` |
| 199 | RID 0xFE00（CAfterSalesCalibration）start 响应 `resDataLen=4` 多一字节记录位 | 编码 | `ov_dia_0x31_routine_by_identifier_handler.cpp:350-356` |

* **责任归属**：全部为本模块（cpj_cmc rx 变体）缺陷；187 根因在 DCM BSW 层（ETAS 生成代码 + 人工补丁）。
* **影响范围评估**：仅 CMC_RX 变体（cpj_cmc/vehicle/rx + rx BswRta）；兄弟变体（fx11/fx12fl/t1ma 等）有同型 `case 17`/左对齐拷贝风险，未随本次修改（最小补丁原则，另行排查）。

---

## 四、 分析结论与分流 (Conclusion & Triage)

* **184/185/187/188/191/192/193/199：是问题**——代码/配置缺陷，已在 V2 工作区 feature/F4CMC-241-cmc-rx-diag-batch2-fixes 完成 8 项修复并验证，走 PR 合入 develop。
* **186：不是问题**——车速丢失 3s 内保持旧值是 Com 超时窗口的 net 层设计语义；>3s 后 SNA→0 恢复 1002 正响应，机制实测成立。用户确认不修码。
* **190：不是问题**——0x19 快照值为事件发生时动态采集，测试期望值按静态值比对属测试方法问题。
* 遗留疑点：无。

---

## 五、 修复方案 (Fix Plan)

### 5.1 纠正措施（V2 feature 分支，commit 待 PR）

| # | 单号 | 修改点 | 文件 | 改动 | 风险 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | 184 | 会话掩码 0x6→0x5（×3，RXPATCH P1/P2/P3） | `Dcm_Lcfg_Dsd.c` | 子表 sub 0x0/0x3 + 服务行 | 仅编程会话行为变化 |
| 2 | 185 | `> 3.0f`→`> 5.0f`（×6） | `ov_dia_notification.cpp` | 六个服务车速阈值 | 边界 5.0 放行 |
| 3 | 187 | 首周期 PENDING→FORCE_RCRRP（RXPATCH P1/P2，移植 GAC T68） | `Dcm_Dsd_StateMachine.c` | 内/外两分支 | 已有 T68 生产验证；后续周期由 SendForcePendingResponse 节流 |
| 4 | 188 | 0x10 sub 0x02 功能寻址抑制 | `ov_dia_notification.cpp` | 复用 0x27/0x2E/0x31 同型分支 | 不影响物理寻址 |
| 5 | 191 | readSession→DEFAULT_PROGRAMMING_EXTENDED（×5） | `ov_dia_did_lookup_table.cpp` | D101/D102/D119/D199/F186 | 扩展会话可读性不变（回归步骤覆盖） |
| 6 | 192 | 去尾随空格 + 右对齐（D19A 同型） | `ov_dia_0x22...handler.cpp` | F197 handler | 内容动态时只断言对齐属性 |
| 7 | 193 | `case 17:`→`case idia::E_SECURITY_LEVEL_9:` | `ov_dia_did_lookup_table.cpp` | 安全等级映射 | 仅 boot L3 路径 |
| 8 | 199 | `resDataLen=4`→`3`，删 `resData[3]=0` | `ov_dia_0x31...handler.cpp` | FE00 start 响应 | result/stop 响应不受影响 |

### 5.2 预防措施

| # | 预防动作 | 落点 | 状态 |
| :--- | :--- | :--- | :--- |
| 1 | 兄弟变体 `case 17` 安全等级死值排查 | 后续个案（fx11/fx12fl/t1ma/nx5c/kufl） | 待办 |
| 2 | BSW 层跨项目补丁（FORCE_RCRRP 型）建索引，避免逐项目漏移植 | 本报告 §3.1 知识召回链 | 已随本篇沉淀 |

---

## 六、 验证结果 (Verification)

* **编译**：preset rx-gcc-dev，通过（2026-12-15，1m37s/1m20s 两轮）
* **刷写**：ProgramBoard `rx_mcu.json`（gnu img），2026-12-15 17:49 / 17:57 两轮
* **A/B 验证**（同一 testcase，基线红 → 修复绿）：
  * 主用例 `f4cmc241_diag_batch2.yaml`：基线 **13 PASS/11 FAIL/2 TIMEOUT**（run 20261215_173159）→ 修复后 **26/26 PASS**（run 20261215_175751），含全部回归步骤（1001/1003/扩展会话 DID/boot+app 解锁/功能寻址 1003）
  * 车速脚本 `batch2_speed_cases.py`：基线 **4/5**（185 红）→ 修复后 **5/5 PASS**（run speed_cases_20261215_175809）：5.0→5002、5.1→7F1022、停发即时→7F1022（设计语义）、停发>3s→5002（186 机制确认）
  * 187 时延：基线 19020F/1003 TIMEOUT（>50ms）、14FFFFFF 78ms → 修复后 19020F/1003/14FFFFFF/1101 四步全部 ≤50ms PASS
* **证据**：`tests/harness/dcm_diag_batch2_f4cmc241/logs/`（f4cmc241_diag_batch2/20261215_175751、speed_cases_20261215_175809）
* **正式提交后验证**：PR 合并后 develop 版本复验（待回填）

---

## 七、 关闭与生命周期 (Closure & Lifecycle)

### 7.1 可复用结论

* P2 首帧超时 → 先查 `Dcm_CallService` 是否缺首周期 PENDING→FORCE_RCRRP（GAC T68/RX 两例，BSW 层通用）
* 0x2E/0x27 解锁后仍 7F xx 33/7E → 查 `m_getActiveSecLevelEnumValue` 的 case 死值 vs `idia_dcm_helper.hpp` 枚举实际值
* 版本类 DID（F19x）内容来自生成的 version_did.cpp 且右填充——对齐断言只能针对属性不能针对内容

### 7.2 缺陷生命周期记录

| 状态 | 日期 | 操作人 | 备注 |
| :--- | :--- | :--- | :--- |
| 发现（报告） | 2026-11~12 | 客户测试包/测试 | 10 张 Problem |
| 分析开始 | 2026-12-15 | @Hua.Yao | V2 基线 develop@c8a5213bc |
| 根因确认 | 2026-12-15 | @Hua.Yao + 用户 | 8 缺陷 + 2 非缺陷 |
| 修复验证通过 | 2026-12-15 | @Hua.Yao | 26/26 + 5/5 |
| 正式提交 | 2026-12-15 | @Hua.Yao | feature/F4CMC-241-cmc-rx-diag-batch2-fixes（PR 待建） |
| 关闭 | 待 | — | PR 合并后 Story/Problem 流转 |

---

## 附录：原始证据

* 基线红：`tests/harness/dcm_diag_batch2_f4cmc241/logs/f4cmc241_diag_batch2/20261215_173159/run.log`（+ 20261215_173011 前一轮）、`logs/speed_cases_20261215_173241/run.log`
* 修复绿：`logs/f4cmc241_diag_batch2/20261215_175751/run.log`、`logs/speed_cases_20261215_175809/run.log`
* 用例：`testcases/f4cmc241_diag_batch2.yaml`（26 步）、`batch2_speed_cases.py`（BS_328h E2E 注入）
