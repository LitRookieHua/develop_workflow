# 🐞 [C097FAWVW-83/52] J02 F19E 填充 0x20 应为 0x00、0x22 功能寻址无响应（附 27 mask 替换）

| 文档基础属性 | 内容说明 | 分析与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **问题单号** | C097FAWVW-83 / C097FAWVW-52 | **分析结论** | 🟢 是问题(立项修复,Story C097FAWVW-95) |
| **问题主题** | F19E 未用字节填充 0x20 应为 0x00；0x22 功能寻址无响应 | **缺陷类型** | 配置(问卷驱动生成)+ 编码(生成模板) |
| **分析人 / 日期** | @Hua.Yao / 2026-12-10 | **严重等级** | S3 一般(诊断标识读取/功能寻址失效,不影响主功能) |
| **项目 / 变体** | J02(FAWVW,mcu_app_j6_v2) | **优先级** | P2(fixVersion I210v1) |
| **发现阶段** | 台架集成测试(测试部) | **分析状态** | 🔵 已修复 |
| **根因分类** | 配置(问卷数据) / 编码(生成工具模板) | **关联输出** | 🔗 [C097FAWVW-83](https://jira.imotion.ai:7070/browse/C097FAWVW-83) ｜ 🔗 [C097FAWVW-52](https://jira.imotion.ai:7070/browse/C097FAWVW-52) ｜ 需求 [C097FAWVWREQ-35](https://jira.imotion.ai:7070/browse/C097FAWVWREQ-35) ｜ 📋 Obsidian 笔记《J02 fix F19E padding, 0x22 functional addressing and 0x27 security mask》 |

> **📝 变更记录**
> * 2026-12-10｜@Hua.Yao｜V1.0｜初版:两张问题单定性、根因分析、A/B 验证与修复交付

---

## 一、 缺陷概述 (Defect Summary)

### 1.1 问题描述

J02（mcu_app_j6_v2，develop 基线）诊断存在三处缺陷/待更新项：① 默认会话物理寻址读 DID 0xF19E 时，"EV_MFKIM"后的未使用字节填充 0x20，诊断问卷固定值（REQ-429）要求 0x00；② 0x22 服务物理寻址正常、功能寻址（0x7DF）无响应，问卷 Service List 寻址=P 但客户问卷 FUNC=支持；③ 27 服务安全访问 mask 仍为规范 4.2 示例值，OEM 需求（REQ-35）要求替换为 MFK 专属 mask e4d02ccc（L1 27 03/04 与 L2 27 11/12 同值，2026-12-10 用户确认）。

### 1.2 现象与复现(原样摘录)

**C097FAWVW-83**（问题单 Problem Description 原样）：

> _Precondition:_ MKF 正常上电唤醒；软件版本: CHIP_OTA-j6b-FAWVW_J02_C097_develop-all_in_one_full_signed-22410_20261125035615.zip；诊断问卷表版本: FAWVW_UDS_Diagnostic_Questionnaire_MFK_DK3_J02_V001.xlsx（需求单 C097FAWVWREQ-429）
> _Reproduce Steps:_ MKF 正常上电唤醒；切换到默认会话(1001)；发送 22 F1 9E 读取 DID 0xF19E(ECU Variant ID)。
> _Expected result:_ 读 F19E 响应为 62 F1 9E 45 56 5F 4D 46 4B 49 4D 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 即 ECU_ID "EV_MFKIM" 后未使用字节应填充 0x00（问卷固定值明确为 ...00hex）。（需求单 C097FAWVWREQ-429 备注：未使用位填充字符 0x00）
> _Actual result:_ 读 F19E 响应为 62 F1 9E 45 56 5F 4D 46 4B 49 4D 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 即 "EV_MFKIM" 后未使用字节填充了 0x20(空格)。默认/扩展/编程三会话均如此。
> _Probability:_ 必现

**C097FAWVW-52**（问题单 Problem Description 原样）：

> _Precondition:_ MKF 正常上电唤醒；软件版本: CHIP_OTA-j6b-FAWVW_J02_C097_develop-all_in_one_full_signed-22410_20261125035615.zip；诊断问卷表版本: FAWVW_UDS_Diagnostic_Questionnaire_MFK_DK3_J02_V001.xlsx
> _Reproduce Steps:_ MKF 正常上电唤醒；在 01 会话下，物理寻址发送 22 F1 86；在 01 会话下，功能寻址发送 22 F1 86。
> _Expected result:_ 物理寻址、功能寻址均回复 62 F1 86 01
> _Actual result:_ 物理寻址回复 62 F1 86 01；功能寻址无响应
> _Probability:_ 必现

**C097FAWVWREQ-35**（27 mask 需求）：

> 27服务算法完全参照规范示例（见4.2 安全访问算法章节）来做，整车不同控制器只有Mask有差异。其中27 03/04对应"安全访问等级1", 27 11/12对应"安全访问等级2"。使用AES128算法，MFK对应的Mask=e4d02ccc (hex)。
> （2026-12-10 用户确认：L1 与 L2 两级均使用 e4d02ccc）

### 1.3 环境矩阵

| 项 | 版本/值 | 来源 |
| :--- | :--- | :--- |
| 固件版本 / commit | mcu_app_j6_v2@develop@f64769166（基线）/ feature/C097FAWVW-95-j02-f19e-padding-22-func-27-mask（修复） | 分析基线 |
| 硬件版本 / 板卡 | J6B MCU EVM PLUS V1.0 | 台架 |
| 测试环境 | 台架，程控电源 KA3005P（COM44），A核串口 FTDI（COM11），CAN 卡创芯 CX-USBCANFD ch0（CAN FD 500k/2M） | 本地台架 |
| 相关工具/诊断仪 | DiagnosticTester（本仓库 tools/）+ ProgramBoard_j6b.py | 本地 |
| 问卷版本 | UDS_Diagnostic_Questionnaire_J02.xlsx V2.0（本次修复版） | cpj_fawvw/veh_j02/tools/diag_cfg |

### 1.4 分析输入与基线

| 输入 | 来源 | 说明 |
| :--- | :--- | :--- |
| 复现步骤/现象 | 两张问题单 customfield_12007 | 原样摘录于 §1.2 |
| 附件(日志/报文/截图) | 问题单 attachment | BLF 已留存 `.tmp/C097FAWVW-83_attachments/`（三会话取证） |
| 评论补充 | 问题单 comment | 无 |
| 分析基线 | V2 工作区 | mcu_app_j6_v2@feature/C097FAWVW-95...@origin/develop(f64769166)，基线编译通过 |

---

## 二、 复现性与数据回放 (Reproducibility & Replay)

### 2.1 可复现性

| 复现率 | 条件 | 样本 |
| :--- | :--- | :--- |
| 每次必现 | 任意会话读 F19E（-83）；01 会话功能寻址 0x22（-52） | 基线固件刷板复现，A/B 用例 3 FAIL/2 TIMEOUT 全数复现 |

* **首次/末次出现**：develop 基线（CHIP_OTA 22410_20261125）报告；修复前最新版本仍存在。

### 2.2 现象固定与回放

* **bench 复现（case a，基线红）**：基线固件（develop tip f64769166）刷板后跑 DiagnosticTester 用例 `testcase/j02/f19e_22func_27mask/f19e_22func_27mask.yaml`（7 步，on_fail=continue），结果 2 PASS / 3 FAIL / 2 TIMEOUT：

| 步骤 | 请求 | 期望 | 实际 | 判定 |
| :--- | :--- | :--- | :--- | :--- |
| 1. F19E 物理寻址 | 22F19E | ...4949D + 18×00 | `...4949D + 18×20` | FAIL（-83 复现） |
| 2. F19E 功能寻址 | 22F19E (0x7DF) | 62F19E... | 超时无响应 | TIMEOUT（-52 复现） |
| 3. F186 功能寻址 | 22F186 (0x7DF) | 62F18601 | 超时无响应 | TIMEOUT（-52 单据原样复现） |
| 4. 进扩展会话 | 1003 | 50 03 | 50 03 00 32 01 F4 | PASS（对照） |
| 5. L1 解锁 27 03/04（mask e4d02ccc） | — | 67 04 | 7F 27 35（invalidKey） | FAIL（mask 未换） |
| 6. 进编程会话 | 1002 | 50 02 | 50 02 00 32 01 F4 | PASS（对照） |
| 7. L2 解锁 27 11/12（mask e4d02ccc） | — | 67 12 | 7F 27 35（invalidKey） | FAIL（mask 未换） |

* 完整日志：`tools/DiagnosticTester/testcase/j02/logs/f19e_22func_27mask/20261210_142343_baseline_red/`（含首跑 abort 版 `20261210_142238/`）。
* L1/L2 解锁 7F2735 同时验证了测试仪算法与 ECU 算法一致（同 AES key/IV/key_order，仅 mask 不同 → invalidKey 而非算法不匹配）。

---

## 三、 根因分析 (Root Cause Analysis)

### 3.1 知识召回(看代码之前先做)

| 检索源 | 关键词 | 结果 |
| :--- | :--- | :--- |
| `docs/analysis/` | F19E / 功能寻址 / C097FAWVW / mask | 无同类命中；J02 相关：C097FAWVW-85（NRC 合规）、C097FAWVW-64（0x31 dtor）等不相关 |
| `docs/design/` | Dcm_AutoGen / 问卷导入 | 命中：`2026-12-10-C097FAWVW-94-j02-evm-v02-import-design.md`（EVM V0.2 导入，REQ-429/450 需求树即其来源，F19E 填充规则在其覆盖范围） |
| Obsidian Work Database | C097FAWVWREQ-35 / F19E | 无历史命中（本单为首例） |

### 3.2 排查过程(假设-验证-排除链)

| # | 假设 | 验证手段 | 结果 |
| :--- | :--- | :--- | :--- |
| 1 | F19E 业务代码手工填充 0x20 | 走读 `0x22` handler 生成模板与实际代码 | 命中——`gen_did_code.py` VersionDid 模板 memset 硬编码 0x20；实际 `gType_ov_dia_DID_ReadHandler_0xF19E` 由模板生成（无人工改动） |
| 2 | 问卷 F19E 行填充值配置错误 | 核对问卷 DID List F19E 行 | 排除——问卷"Hex 固定值"为 `...4D494D000...`（0x00 填充正确）；0x20 来自模板而非数据 |
| 3 | 0x22 功能寻址是 Dcm arxml 寻址配置遗漏 | 走读 ov_dia_notification 与 gen_nrc_code | 命中——问卷 Service List 0x22 寻址=P，`gen_nrc_code.py` 据此在 `ov_dia_notification.cpp` 生成功能寻址抑制分支（发送抑制，无 NRC） |
| 4 | 27 mask 是算法/密钥配置错误 | 走读 `ov_dia_0x27_security_access.cpp` | 排除算法问题——代码为 TODO 占位，mask 数组为规范 4.2 示例值，需求 e4d02ccc 尚未接入（待更新项，非缺陷） |
| 5 | 生成工具会丢 2A80/2A82/2A81 手写 handler（修复风险预判） | 工具代码走读 + 试生成 | 命中——首次试生成丢 J02PATCH P1/P2/P6 与 2A80/2A82/2A81 条目（详见 §5.1 第 4-6 项），需工具增强 + 问卷补行后才可实现无损耗重生成 |

### 3.3 5 Whys 深挖

| 层级 | 提问 | 回答 |
| :--- | :--- | :--- |
| Why 1 | 为什么 F19E 填充 0x20？ | `gen_did_code.py` VersionDid 读模板 memset 硬编码 0x20 |
| Why 2 | 为什么模板硬编码 0x20？ | 模板按 REQ-450（未用位填充 0x20 的通用规则）实现，未区分 REQ-429 的 DID 级专属值 0x00 |
| Why 3 | 为什么 0x22 功能寻址被抑制？ | 问卷 Service List 0x22 寻址=P（与客户问卷 FUNC=supported 不一致），gen_nrc_code 按数据生成抑制分支 |
| Why 4 | 为什么问卷与客户问卷不一致？ | J02 EVM V0.2 导入（C097FAWVW-94）以内部问卷为准固化，OEM 后续变更未回灌工具侧问卷 |
| Why 5 | 为什么变更未回灌？ | 问卷三副本（工具/mcu/模板）无变更对账机制——本单预防措施（§5.2）落点 |

### 3.4 根因与依据

* **根因（-83）**：`tools/autosar_gen/Dcm_AutoGen/Dcm_AutoGen_User/gen_did_code.py` VersionDid 读模板 `memset(..., 0x20, ...)` 硬编码，REQ-450 通用规则覆盖了 REQ-429 的 DID 级 0x00 专属值；生成产物 `cpj_fawvw/veh_j02/dia_cfg/src/0x22/ov_dia_0x22_read_data_by_identifier_handler.cpp`（F19E handler）继承 0x20。
* **根因（-52）**：问卷 Service List 0x22 行寻址=P 与客户问卷 FUNC=supported 不一致；`gen_nrc_code.py` 按寻址列在 `cpj_fawvw/veh_j02/dia_cfg/src/ov_dia_notification/ov_dia_notification.cpp:123` 生成功能寻址抑制 case，功能寻址请求被静默丢弃。
* **待更新（REQ-35）**：`cpj_fawvw/dia_cfg/src/0x27/ov_dia_0x27_security_access.cpp:52-53` mask 数组为规范 4.2 示例值（TODO 在位），OEM 值 e4d02ccc 未接入。
* **根因分类**：-83 编码（生成模板）；-52 配置（问卷数据）；mask 为需求接入项。
* **责任归属**：均在诊断模块（dia_cfg 生成链）内部，非上下游模块。

### 3.5 影响范围评估

* 仅 J02 变体（F19E 模板 memset 为全局模板，其他变体若也有 DID 级 0x00 需求同样受影响——当前仅 J02 REQ-429 明确）。
* 0x22 寻址、27 mask 均为 J02 专属问卷/代码，不波及兄弟变体。
* **修复引入的次生风险（生成工具）**：DID/RID 重生成会抹掉未加 PATCH 标记的手写实现（本次实际发生并已治理，见 §5.1）；已同步问卷（2A80/2A82 DID 行、2A81 RID 行）+ 工具保留逻辑，二次生成零 diff（幂等验证通过）。

---

## 四、 分析结论与分流 (Conclusion & Triage)

**是问题**：-83 为生成模板编码缺陷（0x20 硬编码覆盖 DID 级 0x00），-52 为问卷数据配置错误（寻址=P 与客户问卷不一致）→ 立项修复，Story [C097FAWVW-95](https://jira.imotion.ai:7070/browse/C097FAWVW-95)（Link to Problems 关联 -83/-52，implemented 关联 REQ-35）。顺带完成 27 mask e4d02ccc（L1/L2 同值）替换。

---

## 五、 修复方案(仅"是问题") (Fix Plan)

### 5.1 纠正措施(Corrective Action,治此件)

交付分支：**develop + release/FAWVW/J02_C097/DV** 两条（feature 分支 `feature/C097FAWVW-95-j02-f19e-padding-22-func-27-mask`）。

| # | 修改点 | 文件 | 改动说明 | 风险评估 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | F19E 填充 0x00 | `gen_did_code.py` | 新增 `PAD_0X00_DIDS = {0xF19E}`，模板 memset 按 DID 取 0x00/0x20；重生成 0x22 handler | 仅影响 F19E 一个 DID 的填充字节 |
| 2 | 0x22 功能寻址放开 | 问卷 Service List + `ov_dia_notification.cpp` | Service List 0x22 寻址 P→P/F；gen_nrc_code 重生成，移除功能寻址抑制 case | 其他服务寻址策略不变 |
| 3 | 27 mask e4d02ccc | `ov_dia_0x27_security_access.cpp` | L1/L2 两组 SEC_MASK 数组替换为 E4 D0 2C CC（注释注明 REQ-35） | 算法/密钥/IV 不变，仅 mask；解锁后行为不变 |
| 4 | 问卷补行 2A80/2A82（DID List） | 问卷 xlsx（三副本） | 代码中已有而问卷缺失的 Dem 调试 DID 补入（C097FAWVW-81），含会话/安全权限与说明 | 数据级补行，防下次生成丢 handler |
| 5 | 问卷补行 2A81（RID List） | 问卷 xlsx（三副本） | 同上，RID 侧 Dem Debug Event 补入（Start only，扩展会话+iMotion 解锁） | 同上 |
| 6 | 生成工具保留逻辑增强 | `gen_did_code.py` / `gen_rid_code.py` | ① VersionDid/NvmDid 已有 PATCH 标记的 handler 提取保留；② 0x2E 写 handler 已有实现提取复用（无 NVM block 的手写 handler 不再变 stub）；③ lookup 表 checkRange 按已有手写函数映射（2A80/2A82）；④ gen_rid_code NRC13/31/33 带 PATCH 标记的人工校验体提取保留（2A81 范围检查），NRC 模板 (void)0 对齐存量基线（J02 dia_cfg 不链 Log.h） | 保留逻辑仅在已有实现存在时生效，新生成路径不变 |
| 7 | 2A80/2A82/2A81 handler 归位标记区 | 0x22/0x2e/0x31 handler 与 lookup/hpp | 手写 handler 移入 AUTO-GENERATED 标记区内（纯移动，业务体逐字节不变），问卷驱动重生成幂等（二次运行零 diff） | 纯代码位置移动，语义不变；2A81 冒烟验证 handler 在册 |
| 8 | 问卷 History V2.0 | 问卷 xlsx | 变更记录（0x22 P/F、DID/RID 补行） | 台账 |

### 5.2 预防措施(Preventive Action,治同类)

| # | 预防动作 | 落点 | 状态 |
| :--- | :--- | :--- | :--- |
| 1 | 问卷三副本变更对账：改任一副本必须同步其余（工具/ mcu dia_cfg；表头变更才动模板），OEM 变更回灌工具侧问卷 | autosar-code-generation.md「问卷副本同步规则」+ 本仓库 memory | 已在案（本单治理了 2A80/2A82/2A81 差异） |
| 2 | 手写 handler 一律放 AUTO-GENERATED 标记区内或加 `<J02PATCH P#>` 标记，防生成覆盖 | autosar-code-generation.md patch 规则 | 已在案（2A81 NRC 已加 P9 标记） |
| 3 | 生成工具对已有实现先提取后生成（本单 #6 增强），从机制上消除"重生成丢手改" | gen_did_code.py / gen_rid_code.py | 已落地 |

---

## 六、 验证结果(仅"是问题") (Verification)

* **验证性修复(V2 工作区 feature 分支)**：
  * 编译：cpj_fawvw_j02_d310 / rpu_arm_gcc（gnu preset），通过（基线 14:18 / 修复 14:39）
  * 刷写：ProgramBoard_j6b.py + j02_mcu_gnu.json（COM11/COM44），2026-12-10
  * A/B 验证（同一用例 `f19e_22func_27mask.yaml`）：
    * 基线（develop tip）：**2 PASS / 3 FAIL / 2 TIMEOUT**（红，见 §2.2）
    * 修复：**7 PASS / 0 FAIL / 0 TIMEOUT**（绿）——F19E 0x00 填充、0x22 功能寻址（F19E/F186）响应 62、L1 27 04 / L2 27 12 解锁成功
  * 2A81 冒烟（`rid_2a81_smoke.yaml`，20261210_144614）：修复固件上扩展会话 `31 01 2A81 00 01 01` 回 **7F 31 33**（securityAccessDenied，出自 P9 标记保留的 NRC33 人工校验体）——handler 在册且 PATCH 校验可达；若 RID 未注册则框架直接回 7F 31 31。注意 0x31 请求格式为 `31 <routineControlType> <RID> <data>`（子功能在前），RID 前置属非法子功能同样回 7F 31 31（首跑 312A81... 即此情形）
  * 回归：2A80/2A82/2A81 为纯移动（diff 逐字节核对 + 重生成幂等验证），L1/L2 解锁绿即覆盖 27 服务主路径
* **正式提交后验证**：PR #778（develop，head e235bd43f）/ PR #779（DV，head 8ac5ca2b6）均已于 2026-12-10 合入目标分支；OCR 四条 blocker 全部处理完毕（三条拒绝并附依据 resolve；NRC31 guard 意见经用户否决，临时修复 43ff2dee5 已 revert）

---

## 七、 关闭与生命周期 (Closure & Lifecycle)

### 7.1 可复用结论

* F19E/固定值 DID 填充异常 → 先查 `gen_did_code.py` 模板（PAD_0X00_DIDS）再看问卷数据，填充值由模板与数据共同决定
* 功能寻址无响应（物理正常）→ 查问卷 Service List 寻址列 → `ov_dia_notification.cpp` 抑制 case
* 生成工具丢手改 → AUTO-GENERATED 标记区外的手写实现必须 PATCH 标记或移入标记区；工具现已支持已有实现提取保留
* J02 dia_cfg 无 Log.h：生成模板日志占位须用 `(void)0;`，不能 LogSync

### 7.2 缺陷生命周期记录

| 状态 | 日期 | 操作人 | 备注 |
| :--- | :--- | :--- | :--- |
| 发现(报告) | 2026-12-09 | jiacheng.chen（测试） | 问题单创建（-83/-52） |
| 分析开始 | 2026-12-10 | @Hua.Yao | V2 基线建立（develop@f64769166） |
| 根因确认 | 2026-12-10 | @Hua.Yao | 用户确认立项，Story C097FAWVW-95 创建 |
| 修复验证通过 | 2026-12-10 | @Hua.Yao | bench A/B：基线红 → 修复绿 |
| 正式提交 | 2026-12-10 | @Hua.Yao | develop PR [#778](https://bitbucket.imotion.ai:7990/projects/MCU/repos/mcu_app_j6_v2/pull-requests/778/overview)（e235bd43f）+ DV PR [#779](https://bitbucket.imotion.ai:7990/projects/MCU/repos/mcu_app_j6_v2/pull-requests/779/overview)（8ac5ca2b6），均已合并 |
| 关闭 | 2026-12-10 | — | Story C097FAWVW-95 已解决；C097FAWVW-83 / C097FAWVW-52 推进至 IMPLEMENTED；报告人已通知 |

---

## 附录:原始证据

* 基线红日志：`tools/DiagnosticTester/testcase/j02/logs/f19e_22func_27mask/20261210_142343_baseline_red/run.log`（+ abort 首跑 `20261210_142238/`）
* 修复绿日志：`tools/DiagnosticTester/testcase/j02/logs/f19e_22func_27mask/20261210_144446/`（A/B 用例）与 `rid_2a81_smoke/20261210_144614/`（冒烟）
* -83 BLF 三会话取证：`.tmp/C097FAWVW-83_attachments/`
* 问题单原样描述：§1.2（customfield_12007 摘录）
