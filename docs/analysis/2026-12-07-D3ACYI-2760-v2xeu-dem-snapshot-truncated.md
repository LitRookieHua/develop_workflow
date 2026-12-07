# 🐞 [D3ACYI-2760-V2XEU 休眠唤醒后 DTC 快照丢失] 问题分析报告

| 文档基础属性 | 内容说明 | 分析与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **问题单号** | D3ACYI-2760 | **分析结论** | 🟢 是问题(转正式开发) |
| **问题主题** | V2XEU 休眠唤醒后 DTC 快照数据丢失（DTC 0x600017） | **缺陷类型** | 配置 |
| **分析人 / 日期** | @Hua Yao / `2026-12-07` | **严重等级** | S2 严重(主要功能失效) |
| **项目 / 变体** | Chery V2XEU_D065（veh_v2xeu） | **优先级** | P3 中(与 JIRA Medium 一致) |
| **发现阶段** | HIL 台架集成测试 | **分析状态** | 🔵 已修复 |
| **根因分类** | 配置（DemMaxNumberFreezeFrameRecords 与 NvM/Fee 块长不匹配） | **关联输出** | 🔗 JIRA 问题单 D3ACYI-2760 ｜ 🔗 Story D3ACYI-2762 ｜ PR MCU#757(develop) / #758(V460) ｜ 📋 Obsidian 笔记 |

> **📝 变更记录**
> * `2026-12-07`｜@Hua Yao｜V1.0｜初版：现象固定、根因分析、修复与验证

---

## 一、 缺陷概述 (Defect Summary)

### 1.1 问题描述

> V2XEU 休眠（KL15 下电）再唤醒后，DTC 仍保持已确认状态（0x19 02 状态 0x6C），但 0x19 04 读取快照返回空；下电前快照正常。根因是 Dem 快照数配置（2）与 NvM/Fee 持久化块长（28B/30B）不匹配，休眠写盘截断 `OccurrenceCounter`/`SnapshotHeader`。

### 1.2 现象与复现(原样摘录)

**复现步骤**(原样，来源：问题单 Problem Description = customfield_12007):

*Precondition*:
1、测试环境：HIL，SystemTester_CHERY_V25_J3+TDA4 工程
2、软件版本：V2XEU_V460v7（包：https://ci.imotion.ai/package/23526/detail）
3、DTC 0x600017（供电电压过高）在 V25_IE_IDM(ADCC) 诊断需求 SnapShot Data(DiffByDTC) 中支持快照，CommDID 为 4640~4645
4、0x600017 成熟条件：电压 >16V 持续 1000ms；解除条件：电压 <15V 持续 1000ms；自愈条件：老化 40 次或 UDS 0x14 清除

*Reproduce Steps*:
1、默认会话，发送 14FFFFFF 清除 DTC
2、将供电电压升至 17V，保持 3s，发送 190209 确认 DTC 600017 为当前故障（状态 2F）
3、发送 190460001701 读取快照，记录 4640~4645
4、电压恢复 12V，等待 3s，再次发送 190460001701（此时状态 2E，快照应与步骤3一致）
5、KL15 下电再上电（触发休眠与唤醒）
6、唤醒后 1s / 5s / 10s 分别发送 190460001701
7、发送 14FFFFFF 清除 DTC

*Expected result*:
1、睡眠唤醒后快照数据保持不丢，与下电前逐字节一致
2、按规范，快照应保留至老化 40 次或 UDS 0x14 清除后才消失

*Actual result*:
1、下电前（步骤3）快照正常：59046000172F010646400046410000004642000102060C06101113464300004644BD464501F4
2、电压恢复后（步骤4）快照一致：59046000172E010646400046410000004642000102060C06101113464300004644BD464501F4
3、唤醒后（1s / 5s / 10s 三次）均只返回 59046000176C，无任何快照记录；DTC 状态 0x6C 中 confirmedDTC(bit3)=1，说明 DTC 仍为已确认状态，但快照数据丢失

*Probability of reproduce*:
2/2（连续两次运行结果一致）

*备注*:
1、休眠已确认：BLF 日志中 t=13.46s~20.53s 总线完全静默 7.06s，之后恢复通讯
2、已排除读取时机问题：唤醒后 1s/5s/10s 三次读取结果相同
3、疑似根因：快照数据未持久化到 NVM，或唤醒后未从 NVM 恢复
4、附件：测试报告 Keyword_快照信息_Sheet1_report0002.xml/html、BLF 日志 D3ACYIREQ-33023_..._DTC600017.blf

**期望行为**：KL15 下电/上电后 190460001701 返回与下电前逐字节一致的快照记录（ISO 14229-1 19 04；Dem 快照应持久化到 NvM 并在唤醒后恢复）。
**实际行为**：唤醒后 19 04 只返回 DTC 状态字节 0x6C，无快照数据。

### 1.3 环境矩阵

| 项 | 版本/值 | 来源 |
| :--- | :--- | :--- |
| 固件版本 / commit | V2XEU_V460v7（问题版本）；分析基线 mcu_app_tda4@develop@68ac38c7 | 问题单 / 分析基线 |
| 硬件版本 / 板卡 | TDA4 D300e（HIL） | 问题单 |
| 测试环境 | HIL，SystemTester_CHERY_V25_J3 | 问题单 |
| 相关工具/诊断仪 | 测试报告 + BLF 日志 | 问题单附件 |
| 软件依赖 | zos_msg（依赖仓库，编译需同步至 develop） | build.md §2 |

### 1.4 分析输入与基线

| 输入 | 来源 | 说明 |
| :--- | :--- | :--- |
| 复现步骤/现象 | 问题单 customfield_12007 | 原样摘录于 §1.2 |
| 附件(日志/报文/截图) | 问题单 attachment | BLF 与测试报告随 JIRA 单保存（未复制进仓库） |
| 评论补充 | 问题单 comment | 无额外关键信息 |
| 分析基线 | V2 工作区 | mcu_app_tda4@develop@68ac38c7（补 zos_msg 同步后编译通过） |

---

## 二、 复现性与数据回放 (Reproducibility & Replay)

### 2.1 可复现性

| 复现率 | 条件 | 样本 |
| :--- | :--- | :--- |
| 每次必现 | KL15 下电触发休眠 → 唤醒后读 19 04 快照 | 2 次尝试复现 2 次 |

* **首次/末次出现**：V2XEU_V460v7 包；当前 develop / V460 分支配置中问题仍在（`DEM_CFG_MAX_NUM_SNAPSHOTS 2u`），回归点见 §3.2。

### 2.2 现象固定与回放

* **异常发生时的软硬件状态**：休眠序列内总线静默 7.06s（BLF t=13.46s~20.53s），唤醒后 DTC 状态字 0x6C 持久化正常（confirmedDTC=1），仅快照记录缺失——说明 DTC 状态块写入成功、PrimaryEntry 快照字段被截断。
* **报文/时序回放**：下电前 `59046000172F...`（含 4640~4645 快照数据）与唤醒后 `59046000176C`（仅状态）对照，差异即快照记录缺失。完整报文见问题单附件 BLF。

---

## 三、 根因分析 (Root Cause Analysis)

### 3.1 知识召回(看代码之前先做)

| 检索源 | 关键词 | 结果 |
| :--- | :--- | :--- |
| `docs/analysis/` 历史个案 | 快照 / freeze frame / snapshot | 无同类命中（其他 Dem 报告均为 DTC 表导入类） |
| `docs/design/` 设计方案 | Dem / NvM | 无相关设计文档 |
| Obsidian Work Database 笔记 | D3ACYI-2760 / 快照 | 命中 [[V2x Fix diagnostic bug]]（PDCU-34405 / D3ACYI-433）：**同一快照数问题的历史修复**，本次为同类问题在 v2xeu 上复发 |

### 3.2 排查过程(假设-验证-排除链)

| # | 假设 | 验证手段 | 结果 |
| :--- | :--- | :--- | :--- |
| 1 | 唤醒后快照读取时机问题 | 唤醒后 1s/5s/10s 三次读取（问题单步骤 6） | 排除——三次结果相同 |
| 2 | 快照数据未写入 NvM | 对照 NvM/Fee 配置与 Dem 结构体尺寸 | 命中——见 §3.3 |
| 3 | Dem 结构体与 NvM 块长不匹配 | `Dem_Lcfg.h:5073` `SnapshotData[2][18]`（结构体 46B，对齐 48B） vs `NvM_Cfg.c:297` `28u` 块长 / `Fee_Lcfg.c:605` `30u` payload | 命中——休眠写盘只落前 28B，`OccurrenceCounter`（offset 44）/`SnapshotHeader`（offset 45）被截断，唤醒后 SnapshotHeader=0 → 19 04 无快照 |
| 4 | 为什么 v2xeu 独有 2 快照 | 对比兄弟变体 veh_v2x/v2xme/v2xsea | 兄弟均为 `DEM_CFG_MAX_NUM_SNAPSHOTS 1u`（28B 恰好等于 NvM 块长），仅 v2xeu 为 2u |
| 5 | 何时引入 | git 历史 | b82bd5c6（PDCU-34405）曾把 v2xeu/v2xme/v2xsea 统一改为 1；2618a20c（D3ACYI-753，DTC 表 V1.0.5 重生成）因工具硬编码 `'2'` 把 v2xeu 翻回 2 |

### 3.3 5 Whys 深挖

| 层级 | 提问 | 回答 |
| :--- | :--- | :--- |
| Why 1 | 为什么唤醒后快照丢失？ | NvM 块只持久化前 28B，PrimaryEntry 中快照头/发生计数器（offset 44/45）被截断，唤醒恢复后 SnapshotHeader=0，19 04 判定无快照 |
| Why 2 | 为什么结构体超过 28B？ | `DemMaxNumberFreezeFrameRecords=2` → `DEM_CFG_MAX_NUM_SNAPSHOTS 2u` → `SnapshotData[2][18]`，结构体 46B（对齐 48B） |
| Why 3 | 为什么 v2xeu 配 2？ | 2618a20c 用 Dem 生成工具重生成时，工具（`gen_event_arxml/process_arxml.py`）硬编码写入 `2`，覆盖了 b82bd5c6 修好的 1 |
| Why 4 | 为什么工具能覆盖手工修复？ | 生成工具没有按变体配置快照数，默认值写死 2；NvM/Fee 块长由另一套配置维护，两者无一致性校验 |
| Why 5 | 为什么没有一致性校验？ | 生成流程缺少「Dem 快照数 ↔ NvM/Fee 块长」的交叉校验，重生成即可能回退该修复 |

### 3.4 根因与依据

* **根因**：veh_v2xeu 的 `DemMaxNumberFreezeFrameRecords` 被配置为 2（`StartApplication_Dem_Dem_ecuc.arxml` 1800 个事件全为 2 → `DEM_CFG_MAX_NUM_SNAPSHOTS 2u`），而 NvM/Fee 持久化块按单快照 28B 设计，休眠写盘截断快照头导致唤醒后快照丢失。
* **根因分类**：配置
* **代码依据**：
  * `cpj_chery/veh_v2xeu/microsar_cfg/d300e/src/GenData/Dem_Lcfg.h:3508`（`DEM_CFG_MAX_NUM_SNAPSHOTS 2u`）、`:5073`（`SnapshotData[2][18]`）、`:1610`（`DEM_DCM_NUM_FRZFRAME_RECID 2u`）
  * `cpj_chery/veh_v2xeu/microsar_cfg/d300e/src/GenData/NvM_Cfg.c:297`（`NvMNvBlockLength 28u`）、`Fee_Lcfg.c:605`（payload 30u = 28B 数据 + 2B CRC16）
  * 结构体偏移：Timestamp(0..3) / AgingCounter(4..5) / EventId(6..7) / SnapshotData(8..43) / OccurrenceCounter(44) / SnapshotHeader(45)，截断点 28
  * 生成工具：`tools/autosar_gen/Dem_AutoGen/Dem_AutoGen_Davinci/gen_event_arxml/process_arxml.py:616`（原硬编码 `'2'`；旧脚本副本 `mcu_app_tda4/tools/Gen_evm_dem_Script/Gen_Event_ARXML_Script/ProcessArxml.py:616` 同样硬编码，运行时权威源为 develop_workflow 工具）
* **责任归属**：本模块配置缺陷 + 生成工具缺陷（缺变体参数化）

### 3.5 影响范围评估

* 仅 veh_v2xeu（develop 与 release/Chery/V2XEU_D065/V460 均为 2u）；veh_v2x/v2xme/v2xsea 为 1u 不受影响。
* d100a 系列变体合法使用 2 快照（`DEM_CFG_MAX_SIZE_SNAPSHOT 12u`，NvM 34/36B），不属同一问题，工具默认值保持 2。

---

## 四、 分析结论与分流 (Conclusion & Triage)

**是问题**：Dem 快照数与 NvM/Fee 块长不匹配导致快照数据在休眠写盘时被截断，属配置缺陷 + 生成工具缺陷，需修复 → 见五、修复方案；已立项 Story D3ACYI-2762。

---

## 五、 修复方案 (Fix Plan)

### 5.1 纠正措施(Corrective Action,治此件)

| # | 修改点 | 文件 | 改动说明 | 风险评估 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | v2xeu Dem 快照数 2→1 | `StartApplication_Dem_Dem_ecuc.arxml` | 1800 个事件 `DemMaxNumberFreezeFrameRecords` 重生成为 1 | 与兄弟变体一致；快照记录 ID 仅保留 0x01 |
| 2 | Dem 生成代码 | `src/GenData/Dem_Lcfg.c/.h` | `DEM_CFG_MAX_NUM_SNAPSHOTS 1u`、`SnapshotData[1][18]`（28B）、`DEM_DCM_NUM_FRZFRAME_RECID 1u` | NvM 28B / Fee 30B 不变，结构体恰好 28B 对齐 |
| 3 | 生成工具预防 | `Dem_AutoGen.py` / `gen_event_arxml/process_arxml.py` / `configs/v2xeu.yaml`（develop_workflow） | 增加 `max_freeze_frame_records` 变体配置项并透传 `DEM_MAX_FREEZE_FRAME_RECORDS`，不再硬编码 2；v2xeu 配 1，默认仍 2 | 不影响 d100a 等合法用 2 的变体 |

* **交接物**：V2 工作区 mcu_app_tda4 feature 分支 `feature/D3ACYI-2762-v2xeu-dem-snapshot-count`（develop）/ `...-v460`（V460），改动 3 个文件。
* **正式开发关联**：Story D3ACYI-2762；PR MCU#757（develop）、#758（V460）。

### 5.2 预防措施(Preventive Action,治同类)

| # | 预防动作 | 落点 | 状态 |
| :--- | :--- | :--- | :--- |
| 1 | Dem 生成工具快照数按变体配置，不再硬编码 | develop_workflow `tools/autosar_gen/Dem_AutoGen/Dem_AutoGen_Davinci`（configs/v2xeu.yaml） | 已实施 |
| 2 | （后续）生成前校验 Dem 快照结构体尺寸与 NvM/Fee 块长一致 | Dem_AutoGen 流程 | 待办（本次以工具参数 + 分析报告留痕） |

---

## 六、 验证结果 (Verification)

* **验证性修复(V2 工作区)**：
  * 编译：`chery-v2xeu-d300e-d6b7-mcu10-clang`，基线与修复后均通过（基线先修复 zos_msg 依赖仓库落后 322 提交导致的环境性编不过）
  * 静态核对：1800 个事件快照数全为 1；`DEM_CFG_MAX_NUM_SNAPSHOTS 1u`、`SnapshotData[1][18]`、结构体 28B 与 NvM 28B / Fee 30B 对齐
  * 刷写/验证：用户按问题单复现步骤在 HIL 验证通过（休眠唤醒后 19 04 快照保持，与下电前一致）
* **复现说明**：本地无 HIL，改前未单独复现（case b 降级），以问题单 BLF/测试报告作为改前证据；改后验证由用户按单据步骤完成。
* **回归确认**：仅 v2xeu Dem 生成产物变化；兄弟变体与 d100a 未改动（工具默认值保持 2）。

---

## 七、 关闭与生命周期 (Closure & Lifecycle)

### 7.1 可复用结论

* 症状「DTC 状态仍在、19 04 快照为空、仅在休眠唤醒后出现」→ 优先核对 `DEM_CFG_MAX_NUM_SNAPSHOTS * DEM_CFG_MAX_SIZE_SNAPSHOT` 与 NvM `NvMNvBlockLength`/Fee `payload length` 是否匹配；关键词「快照 / snapshot / freeze frame」可命中本篇。

### 7.2 缺陷生命周期记录

| 状态 | 日期 | 操作人 | 备注 |
| :--- | :--- | :--- | :--- |
| 发现(报告) | 2026-12-07 | Snow Xiao | 问题单 D3ACYI-2760 创建 |
| 分析开始 | 2026-12-07 | @Hua Yao | V2 基线建立、代码走读 |
| 根因确认 | 2026-12-07 | @Hua Yao | 用户确认是问题；立项 D3ACYI-2762 |
| 修复验证通过 | 2026-12-07 | Snow Xiao | HIL 按复现步骤验证通过 |
| 正式提交 | 2026-12-07 | @Hua Yao | develop 20a847f4 / V460 daf07d23；PR #757 / #758 |
| 关闭 | 2026-12-07 | @Hua Yao | PR #757 / #758 均已合并；Story D3ACYI-2762 已解决；Problem D3ACYI-2760 至 IMPLEMENTED（RESOLVED 由测试侧回归关）；已通知报告人 |

---

## 附录:原始证据

* 问题单附件（BLF 日志、测试报告）随 JIRA 保存：D3ACYI-2760。
* 分析基线：mcu_app_tda4@develop@68ac38c7；修复 commit：develop 20a847f4、release/Chery/V2XEU_D065/V460 daf07d23。
