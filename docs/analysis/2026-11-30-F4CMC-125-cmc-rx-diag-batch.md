# 🐞 [F4CMC-125] CMC RX 诊断批次问题分析报告

| 文档基础属性 | 内容说明 | 分析与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **问题单号** | F4CMC-123 / F4CMC-121 / F4CMC-120 / F4CMC-99（合并 Story F4CMC-125） | **分析结论** | 🟢 是问题(已转正式开发) |
| **问题主题** | CMC RX 诊断批次：SN_NotWritten 误报、快照顺序/触发时序、1002 会话应用报文未停发 | **缺陷类型** | 配置 / 功能 / 编码 |
| **分析人 / 日期** | @Hua.Yao / `2026-11-30` | **严重等级** | S3 一般(次要功能失效) |
| **项目 / 变体** | CMC_RX_J6B（cpj_cmc / vehicle rx，仓库 mcu_app_j6） | **优先级** | 与各问题单 JIRA 一致 |
| **发现阶段** | 台架集成测试 | **分析状态** | 🔵 已修复 |
| **根因分类** | 配置(Dem)、编码(dia/non-Com TX) | **关联输出** | 🔗 JIRA Story F4CMC-125 ｜ 📄 本报告 ｜ 📋 Obsidian 工作笔记 ｜ PR #2356 |

> **📝 变更记录**
> * `2026-11-30`｜@Hua.Yao｜V1.0｜V2 工作区验证性修复 + A/B 验证 + 正式提交
> * `2026-11-30`｜@ClaudeCode｜V1.1｜OCR 评审整改：D19A 按用户决定回归 F195 房规（首部保留右对齐，弃尾部保留方案）；T1 保留 `dmb ish` 并修正自相矛盾注释

---

## 一、 缺陷概述 (Defect Summary)

### 1.1 问题描述

> 同一批 CMC RX 诊断问题（合并 Story F4CMC-125），外加 CMCRXJ6B-1410 的 D19A 版本 DID 对齐。四个问题各自独立：F4CMC-123（SN 未写时误报 Dem 事件）、F4CMC-121（快照 DID 读取顺序不符）、F4CMC-120（快照数据不随首故障更新）、F4CMC-99（进 1002 编程会话后应用报文未停发）。

### 1.2 现象与复现(原样摘录)

#### F4CMC-123 — RX 项目不需要上报 DemEvent_SN_NotWritten

```
Observed result or behavior:
SN未写时，报DemEvent_SN_NotWritten

Expected result or behavior:
SN未写时，不需要报DemEvent_SN_NotWritten（RX没有证书灌装需求）
```

#### F4CMC-121 — 0x19 快照 ID 15A0 所在位置不对

```
Precondition: 正常上电
1、版本：https://ci.imotion.ai/package/22252/detail
2、需求：CMCRXJ6B-42
Reproduce Steps:
1、设置快照信号
2、制造故障
3、读取快照信息
Expected result:
3、快照信息符合需求定义
Actual result:
3、ID 15A0所在位置不对
59046604872f 0103 0601 ff ffffff 0000 15a2 24b8 1388 ffffffffffff75000000ff56312e3020 [15a000]
Probability of reproduce: 5-5
需求链接：https://jira.imotion.ai:7070/browse/CMCRXJ6B-42
```

#### F4CMC-120 — 0x19 快照读取的数据内容不会变化

```
Precondition: 正常上电
1、版本：https://ci.imotion.ai/package/22252/detail
2、需求：CMCRXJ6B-42
Reproduce Steps:
1、设置快照信号
2、制造故障
3、读取快照信息
Expected result:
3、快照信息符合需求定义
Actual result:
3、读取的数据内容不会变化
Probability of reproduce: 5-5
需求链接：https://jira.imotion.ai:7070/browse/CMCRXJ6B-42
```

#### F4CMC-99 — 0x10 切 1002 会话不停发应用报文

```
Precondition: 正常上电
1、版本：https://ci.imotion.ai/package/21180/detail
2、需求：CMCRXJ6B-26
Reproduce Steps:
1、1003
2、1002
3、检查应用报文停发情况
Expected result:
3、应用报文停发
Actual result:
3、应用报文没有停发
Probability of reproduce: 5-5
```

**说明**：F4CMC-99 的现象经现场复核，指的是 **CAN2（T1 trace link / CanTSyn / CanNm 等非 Com 发送器）** 上的报文没有停发——Com 管理的应用报文组已由既有的 `Com_IpduGroupStop` 停发，但绕过 Com 的周期发送器仍在发。

### 1.3 环境矩阵

| 项 | 版本/值 | 来源 |
| :--- | :--- | :--- |
| 固件版本 / commit | mcu_app_j6 @ feature/F4CMC-125-cmc-rx-diag-fixes（基线 develop 927638b83） | 分析基线 |
| 硬件版本 / 板卡 | J6B EVM plus V1.0 | 问题单/台账 |
| 测试环境 | 台架，程控电源 KORAD KA3005P(COM44)，CX-USBCANFD 诊断卡 | 问题单 + 台架 |
| 相关工具/诊断仪 | DiagnosticTester（ISO-TP CAN FD，物理 0x712/响应 0x713） | 本报告 |
| 软件依赖 | 无（单核 MCU 侧逻辑） | — |

### 1.4 分析输入与基线

| 输入 | 来源 | 说明 |
| :--- | :--- | :--- |
| 复现步骤/现象 | 各问题单 customfield_12007 | 原样摘录于 §1.2 |
| 附件 | F4CMC-121 附件截图 | `.tmp/F4CMC-121_att.jpg` |
| 评论补充 | 各单 comments | 需求链接 CMCRXJ6B-42 / CMCRXJ6B-26 |
| 分析基线 | V2 工作区 | mcu_app_j6 @ develop 927638b83（可编译通过） |

---

## 二、 复现性与数据回放 (Reproducibility & Replay)

### 2.1 可复现性

| 复现率 | 条件 | 样本 |
| :--- | :--- | :--- |
| 每次必现（4 单均为 5-5） | 按各自复现步骤 | 台架基线固件稳定复现 |

* **首次/末次出现**：CI package 22252（121/120）、21180（99）引入，develop 基线仍存在。

### 2.2 现象固定与回放

* **F4CMC-121/120**：基线固件读 `19 04 <DTC>`，返回 DID 顺序为 `0601 → 15A2 → 15A0`（15A0 垫底），且同一 DTC 反复触发时快照内容（engine status 字节）不随当前故障值变化。
* **F4CMC-99**：基线固件 `10 02` 后 Com 应用报文组已停，但 CanTSyn 0x21 / CanNm 0x601 / T1 0x6D8 仍在链路上发送（现场 14:26:52–14:27:22 观察 CAN1/0x21、0x6D8 停发，用于对照修复后）。
* **F4CMC-123**：Z002 ECUSerialNumber NVM 块为全 0（未写 SN 的正常初态）时，`DemEvent_SN_NotWritten` 被置 PREFAILED。

---

## 三、 根因分析 (Root Cause Analysis)

### 3.1 知识召回(看代码之前先做)

| 检索源 | 关键词 | 结果 |
| :--- | :--- | :--- |
| `docs/analysis/` 历史个案 | CMC RX、snapshot、DemEvent、1002 | 无同类批量个案 |
| `docs/design/` 设计方案 | Dem General、freeze frame、VersionDID | 复用 CMCRXJ6B-42/-50/-51/-818 既有实现约定 |
| Obsidian Work Database | F4CMC-125 / 1410 | 命中本工作项笔记 |

### 3.2 排查过程(假设-验证-排除链)

| # | 假设 | 验证手段 | 结果 |
| :--- | :--- | :--- | :--- |
| 1 | 121/120 是 Dcm 层读取逻辑错 | 走读 0x19 handler | 排除——Dcm 按 Dem 配置的 DID class 顺序原样回填 |
| 2 | 根因在 Dem 配置（DID class 顺序 / 触发条件） | 走读 Dem General 配置表与生成的 `Dem_Cfg_*` | 命中：TypeA DID class 顺序为 0601/15A2/15A0；记录触发为 ON_CONFIRMED |
| 3 | 99 是 Com 组没停全 | 抓包 + 走读 `DcmAppl_DcmSesCtrlChangeIndication` | 命中：Com 组已停，但 CanTSyn/CanNm/T1 绕过 Com 直发 |
| 4 | 123 是 Dem 事件被误置 | 全仓检索 `SN_NotWritten` 写入点 | 命中：唯一写入点为 `CheckSNStatus()` |

### 3.3 5 Whys 深挖

| 层级 | 提问 | 回答 |
| :--- | :--- | :--- |
| Why 1 | 为什么快照顺序/内容不符？ | Dem FreezeFrame DID class 顺序错、记录触发为 ON_CONFIRMED |
| Why 2 | 为什么配置如此？ | Dem General 配置表初始建表时顺序与触发沿用模板默认，未按问卷对齐 |
| Why 3 | 为什么没拦住？ | 配置表由 AI 维护，缺少"顺序/触发对问卷"的强制校验项 |
| Why 4 | 为什么 1002 后仍有报文？ | 周期发送器有不经 Com 的旁路（CanTSyn/CanNm/T1），既有停发只覆盖 Com 组 |
| Why 5 | 为什么旁路没被一起停？ | 会话切换回调只处理了 Com IPDU 组，未枚举非 Com 周期发送器 |

### 3.4 根因与依据

* **F4CMC-121**：`Dem_Cfg_EnvFreezeFrame.h` 中 TypeA 冻结帧 DID class 顺序为 `0x0601, 0x15A2, 0x15A0`，与问卷（CMCRXJ6B-42）要求的 `0x15A0, 0x0601, 0x15A2` 不符。
* **F4CMC-120**：`Dem_Cfg_EnvFFRecNumeration.h` 中快照记录 `DEM_FFREC_REC_SNAPSHOTREC_1` 触发为 `DEM_TRIGGER_ON_CONFIRMED / TRUE`，在确认时才抓取，导致数据不随首故障更新；应改为 `ON_TEST_FAILED / FALSE`（故障发生即抓取、不随更新覆盖）。
* **F4CMC-123**：`ov_diaRunnable.cpp` 的 `CheckSNStatus()` 在 SN 全 0 时 `Dem_SetEventStatus(...SN_NotWritten, PREFAILED)`，是全仓唯一写入点；RX 无证书灌装需求，不应上报该事件。
* **F4CMC-99**：`DcmAppl_DcmSesCtrlChangeIndication` 进编程会话只 `Com_IpduGroupStop(CAN0_Tx/CAN1_Tx)`，未停 CanTSyn SYNC/FUP 0x21（controller 1）、CanNm NM PDU 0x601、T1 trace link 0x6D8，这些非 Com 周期发送器继续发包。
* **根因分类**：121/120 配置；123 编码；99 编码（集成缺陷）。
* **责任归属**：本模块（cpj_cmc）。
* **附带修复 CMCRXJ6B-1410**：`ov_dia_0x22_read_data_by_identifier_handler.cpp` 的 D19A 读 handler 左对齐填充，而 F193/F195/D107 均右对齐（前导 0x20 pad），D19A 应统一为右对齐。

### 3.5 影响范围评估

* 仅 CMC RX 变体（cpj_cmc/vehicle rx）。Dem 配置与 Dcm 会话回调为 RX 专属集成层；VersionDID 对齐同属 RX。其他项目不复用这几处配置。

---

## 四、 分析结论与分流 (Conclusion & Triage)

> 四个问题均为**是问题**（配置错误 + 代码缺陷），已立项合并 Story F4CMC-125，在 V2 工作区完成验证性修复并正式提交。CMCRXJ6B-1410 为伴随的版本 DID 对齐需求。

---

## 五、 修复方案 (Fix Plan)

### 5.1 纠正措施(Corrective Action)

| # | 修改点 | 文件 | 改动说明 | 风险评估 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | 123 删 SN 检查 | `dia_cfg/.../ov_diaRunnable.{hpp,cpp}`、`ov_diaRunnable_user.cpp` | 删除 `CheckSNStatus` 声明/定义/调用 | 低：RX 无此需求 |
| 2 | 121 快照顺序 | `autosar/rx/BswRta/ecu_config/bsw/gen/J6B_Dem_EcucValues.arxml` + 生成 `Dem_Cfg_EnvFreezeFrame.h` | Dem General 配置表对齐后 ISOLAR 重新生成，TypeA 顺序改为 15A0→0601→15A2 | 低：仅重排，不影响其他事件 |
| 3 | 120 快照触发 | 同上 + 生成 `Dem_Cfg_EnvFFRecNumeration.h` | 记录触发 ON_CONFIRMED→ON_TEST_FAILED，update TRUE→FALSE | 低 |
| 4 | 99 非 Com 帧门控 | `BswRta/integration/.../DcmAppl_DcmSesCtrlChangeIndication.c`、`T1_cfg/rx/src/T1_CanLink.c` | 进 1002 时 `CanTSyn_SetTransmissionMode(1,OFF)`、`CanNm_DisableCommunication(0)`、`T1_CanLink_SetTxEnabled(FALSE)`；退出恢复 | 低：仅编程会话生效 |
| 5 | 1410 D19A 对齐 | `dia_cfg/.../0x22/ov_dia_0x22_read_data_by_identifier_handler.cpp` | D19A 改为右对齐（前导 0x20 pad），与 F193/F195/D107 房规一致：256B 缓冲、`strlen` 钳位到 8、从数组起始 `memcpy` 右移落位、输出取前 8 字节（超长时保留首部，同 F195 house pattern） | 低：当前 8 字节值内容不变 |
| 6 | OCR 评审整改 | 同上 + `T1_cfg/rx/src/T1_CanLink.c` | T1 抑制时丢弃并按 `0u` 返回（释放 TX 缓冲，避免重试/txTimeout/GCP 复位/错误计数）；setter 保留 `dmb ish` 并修正注释（同核构造：Dcm 回调在 `Core0_OsTask_BSW_10ms`、T1 仅在 comms core `T1_COMMS_CORE_OFFSET==0` 发送，沿用本文件已有的 GCC 扩展 asm，GCC/GHS 双链可用）；D19A 按用户决定回归 F195 房规（256B 缓冲 + 首部保留右对齐），不采用尾部保留 | 低：抑制效果不变；D19A 与既有版本 DID 约定一致 |

* **生成代码处理**：`Dem_Cfg_EnvFreezeFrame.h` / `Dem_Cfg_EnvFFRecNumeration.h` / `J6B_Dem_EcucValues.arxml` 均由 ISOLAR headless 从 Dem General 配置表重新生成，**无手工改动**（遵循 autosar 代码生成规格）。
* **交接物**：feature/F4CMC-125-cmc-rx-diag-fixes @ 4ccba55cf(F4CMC-125) + 518a4ee3c(CMCRXJ6B-1410) + 98adb0a13(Dem 生成输入表) + 8318e531f(OCR 第2轮整改) + 7c385ed2d(OCR 第3轮：D19A 回归 F195 房规 + T1 注释修正)。

### 5.2 预防措施(Preventive Action)

| # | 预防动作 | 落点 | 状态 |
| :--- | :--- | :--- | :--- |
| 1 | Dem General 改表后强制核对快照 DID 顺序与记录触发是否与问卷一致 | dem-general-config-table.md 校验项 | 已在本次执行 |
| 2 | 进编程会话停发清单应枚举"非 Com 周期发送器"（CanTSyn/CanNm/T1/XCP 分类） | feature-development / problem-analysis 检查项 | 已沉淀本报告 |

---

## 六、 验证结果 (Verification)

* **验证性修复(V2 工作区) — A/B 对照**：
  * 编译：`imobuilder build mcu_app_j6 -r -x parking_dr uper_app`，preset rx-gcc-dev，通过（清空无错）
  * 刷写：ProgramBoard_j6b.py（configs/rx_mcu.json，COM11 串口，COM44 电源），MCU_a/MCU_b 双槽写入，2026-11-30
  * 基线红 → 修复绿：
    * **CHECK-121** 快照 DID 顺序：基线 `0601→15A2→15A0`（15A0 垫底，红）；修复后 `15A0→0601→15A2`，PASS
    * **CHECK-120** 快照随首故障更新：基线数据不随当前值变化（红）；修复后 engine status `1→1`、`3→3`（值随当前故障变化且不覆盖），PASS
    * **F4CMC-99** comtx：基线 1002 后非 Com 帧仍发（红）；修复后 1002 期间应用/非 Com 帧停发、1001 恢复，PASS（CAN1 上 0x21/0x6D8 由现场观察确认停发）
    * **F4CMC-123**：确认 `SN_NotWritten`/`CheckSNStatus` 全仓无残留引用
* **回归确认**：读 22 `F193/F195/D19A/D107` 返回 `' HWC.1.00'` / `' SW1.0.00'` / `'Z010v2.0'` / `'  V1.0.0'`（前导 0x20 右对齐可见，D19A 内容未变）；整体诊断无回归。
* **OCR 整改后复验（8318e531f）**：重新编译 rx-gcc-dev + 双槽刷写，CHECK-121/120 PASS、comtx（1002 停发 / 1001 恢复）PASS、D19A 仍 `'Z010v2.0'`（8B）、F193/F195/D107 不变。
* **OCR 第 3 轮回归复验（7c385ed2d，D19A 回归 F195 房规 + T1 注释修正）**：重新编译 rx-gcc-dev + 双槽刷写，CHECK-121 顺序 `15A0→0601→15A2` PASS、CHECK-120 engine `1→1`/`3→3` PASS、comtx（1002 停发 / 1001 恢复）PASS、DID F193=`' HWC.1.00'`/F195=`' SW1.0.00'`/D19A=`'Z010v2.0'`/D107=`'  V1.0.0'` 均正确无回归。
* **证据日志**：
  * `tests/harness/dcm_dem_snapshot_rx/logs/probe_20261130_165856.log`（CHECK-121/120 PASS，第 3 轮复验）
  * `tests/harness/dcm_prog_session_comtx_rx/logs/probe_20261130_165856_ch0.log`（F4CMC-99 PASS，第 3 轮复验）
  * `tests/harness/dcm_dem_snapshot_rx/logs/dids_20261130_165856.log`（DID 无回归，第 3 轮复验）
  * 早轮：`tests/harness/dcm_dem_snapshot_rx/logs/probe_20261130_161329.log`、`tests/harness/dcm_prog_session_comtx_rx/logs/probe_20261130_161401_ch0.log`、`tests/harness/dcm_dem_snapshot_rx/logs/probe_20261130_150153.log`
* **正式提交后验证**：PR #2356 已合并入 develop（人工批准 Xiaorong.Tao + bot_ci）；Story F4CMC-125 已解决，四问题单已推进 IMPLEMENTED。RESOLVED 由测试侧回归后关。

---

## 七、 关闭与生命周期 (Closure & Lifecycle)

### 7.1 可复用结论

* 快照顺序/内容类问题 → 查 Dem General 配置表的 DID class 顺序 + 记录触发（ON_CONFIRMED vs ON_TEST_FAILED）；关键词"19 04 / snapshot / 15A0 / engine status"。
* 1002 会话仍有报文 → 区分 Com 组与实际发送器，查 CanTSyn/CanNm/T1 非 Com 旁路。

### 7.2 缺陷生命周期记录

| 状态 | 日期 | 操作人 | 备注 |
| :--- | :--- | :--- | :--- |
| 发现(报告) | — | 测试 | 四张问题单创建 |
| 分析开始 | 2026-11-29 | @Hua.Yao | V2 基线建立、知识召回 |
| 根因确认 | 2026-11-29 | @Hua.Yao | 用户确认结论 |
| 修复验证通过 | 2026-11-30 | @Hua.Yao | V2 验证性修复，A/B 绿 |
| 正式提交 | 2026-11-30 | @Hua.Yao | PR #2356（commit 4ccba55cf / 518a4ee3c / 98adb0a13） |
| OCR 整改 | 2026-11-30 | @ClaudeCode | 第2轮 8318e531f；第3轮 7c385ed2d（D19A 回归 F195 房规），复验全绿 |
| 合并/关闭 | 2026-11-30 | @ClaudeCode | PR #2356 合并入 develop（人工批准 Xiaorong.Tao + bot_ci）；Story F4CMC-125 已解决；四问题单沿路线一推进到 IMPLEMENTED；关联需求 CMCRXJ6B-1410 于 2026-12-01 转 Implemented |

---

## 附录:原始证据

* 问题单详情与复现：`.tmp/F4CMC-{123,121,120,99}.json`、`.tmp/F4CMC-121_att.jpg`
* 基线/修复后抓包：`tests/harness/dcm_dem_snapshot_rx/logs/`、`tests/harness/dcm_prog_session_comtx_rx/logs/`
* 用例脚本：`tests/harness/dcm_dem_snapshot_rx/probe_snapshot_rx.py`、`tests/harness/dcm_prog_session_comtx_rx/probe_prog_session_comtx.py`
