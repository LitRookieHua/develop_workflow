# ⚙️ J02 EOL/售后标定 RID 0x8510/0x8511 接线与 F15B/F1DF DID 需求与设计说明文档

| 文档基础属性 | 内容说明 | 架构与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **功能模块名称** | 统一诊断服务 / RoutineControl 0x8510/0x8511 + DID 0xF15B/0xF1DF + NvM Z008 | **所属软件层级** | CDD (dia_cfg 0x31/0x22) + Dcm/NvM 配置 |
| **文档状态** | 🟡 待评审 | **安全与质量要求** | MISRA C:2012 ｜ 零警告 |
| **模块负责人 / 作者** | @Hua.Yao | **关联输入/输出** | 📊 `UDS_Diagnostic_Questionnaire_J02.xlsx` ｜ 📑 C097FAWVWREQ-2090/1405/1406/1647/1648/1649 ｜ 📑 诊断调查表附图 RID-8510/8511.jpg |

> **📝 变更记录**
> * `2026-12-11`｜@Hua.Yao｜V1.0｜完成 6 需求单设计（标定 RID 接线 + 前提条件 + 错误码映射 + F15B 默认值）
> * `2026-12-11`｜@Hua.Yao｜V1.1｜问卷格式对齐（评审后）：Start/03 响应位域编码、NRC_22 限定子功能 0x01、03 Byte2 改进度、新增 2B20/2B21 写侧、框架 NRC_24/absorb 行为固化
> * `2026-12-14`｜@Hua.Yao｜V1.2｜NRC_22 钩子合并方案（评审后）：进行中再 Start 改回 NRC 0x24（原 0x22）；前提位掩码计算移入 NRC_22 钩子单点缓存（`s_caliStartPrecondStatus_u8`），execute/fill 消费缓存不再重算
> * `2026-12-14`｜@Hua.Yao｜V1.3｜钩子短路方案（评审后，替代 V1.2 的缓存消费设计）：前提不满足的 0x90 正响应由 NRC_22 钩子直接组（置 `E_POSITIVE_RESPONSE` 跳过 executeRequest，框架状态机不进执行段）；请求字节校验前移进钩子；消除"不启动的 Start 推进 DIA_SM → 下一个真 Start 被 absorb 吞掉回假 0xA0"的框架状态污染（本版不改 components/idia）
> * `2026-12-14`｜@Hua.Yao｜V1.4｜台架验证结论回写（26/26 全绿）：Default 会话实测 NRC 0x7F（Dcm RID 级，与 0203 的 idia NRC31 机制不同）；EVM A 标应答时序漂移 <1s~28s/无响应，失败终态 cause 两种合法值均实测（TIMEOUT→0x17 / A 核 FAIL 码未命中表→0x26），用例 cause 字节改前缀断言；一次性用例更名 calib_eol_start_timeout → calib_eol_start_fail
> * `2026-12-14`｜@Hua.Yao｜V1.5｜OCR 处置回写（PR #824 评审）：280800 已修复（记录写返回值检查 + DiagTrace CAL 事件，develop `b859adf62` / DV cherry-pick `9d17fa59a`→PR #828）；280809 终态 absorb 经框架源码核实为幂等设计（ADR-15，不修）；280799 窗口竞态评估不可达不修；台架复验 34/34 全绿（含 0x0203 回归）；记录 0x0203 默认会话拒绝在当前 develop 固件上为 `7F 31 7F`（Dcm RID 级，旧固件为 idia NRC31 `7F 31 31`）
> * `2026-12-14`｜@Hua.Yao｜V1.6｜OCR 二轮处置（PR #824 新 head `482ce6639` / DV cherry-pick `c66c975c7`）：280939 已修复——Z020/Z021 为 ReadWriteImmediately，`idiaIdBasedReadWrite` 把 PDM `E_WRITE_ACCEPTED` 映射为 `E_RESPONSE_PENDING`，280800 的返回值检查会把每次成功写误判为失败并打错误 trace；现 `E_RESPONSE_PENDING` 一并视为成功，仅真实拒绝/失败才 trace（源链 `iPdm_CoreNvmBswAdapter.cpp` L325-327 + `idia_dcm_helper.cpp` L84-89）；280995（终态后再 Start 不重启）与 280809 同源为 ADR-15 absorb 设计不修；280940（换算截断 ≤1 LSB / 成功路径无效标记过滤，A 核契约未定义且 EVM 成功路径不可达）不修；修复后台架复验 calib_rid 16/16 + calib_eol_start_fail 10/10
> * `2026-12-14`｜@Hua.Yao｜V1.7｜参数换算重构（用户评审后定稿）：V1.4 两步换算的偏移在代数上完全抵消（DID = 物理值×10），第二步 `m_calibParamToDid` 无意义且常数与 A 核真实单位（角度弧度、位置毫米）不符。定稿结构：① `CalibrationInfoRam_st` 上移到共享层 `ov_dia_calibration.hpp` 全局作用域，66 个参数字段 uint16→float（RAM +132B），`CalibrationInfoRam` 全局定义随之移入共享层 `ov_dia_calibration.cpp`（存储跟随唯一写入方 HandleCalibrationResult，模块自包含，不再依赖各项目 user.cpp 提供定义；核实 ov_dia_calibration_user 仅 veh_j02 一份，无跨变体影响）；② 共享层 HandleCalibrationResult 直接赋值存 A 核物理值（rad/mm），彻底删除 ANGLE_/POSITION_ 四常数与共享层转换逻辑；③ 问卷 5.DID sheet AF 列定义的总线值编码（signed int16，`f(x)=0.1x`）整体收敛到 veh_j02 用户层 `m_storeCalibrationRecord`：`rad×572.9578→0.1°`、`mm×10→0.1mm`，四舍五入 + int16 补码截断（负值直接 float→uint16 为 UB，顺带吸收 OCR 280940 取整意见）；失败路径 0x8000 不变

---

## 一、 概述 (Overview)

### 1.1 功能背景与目标

* **业务背景与痛点**：J02（一汽 FAWVW C097，J6 平台）下发 6 条标定类需求。前序 Story IDC310GAC-7167 已建标定 common 层（`ov_dia_calibration.cpp`：状态机 INIT→SEND_REQUEST→WAIT_RESPONSE→SUCCESS/FAIL/TIMEOUT、IPC 交互）与 customer 层（`ov_dia_calibration_user.cpp`：`CalibrationInfoRam`、错误码映射、终态处理），**但 0x31 层 `CEOLCalibration`(RID 0x8510) / `CAftermarketCalibration`(RID 0x8511) 仍为自动生成 TODO 桩**（`m_excuteStartCustomer`/`m_fillResponseBuffer*`/`m_updateCurrentStatusCyclicCustomer`/`m_validateNRC_22` 全 TODO），与 `StartCalibration` 的接线 pending 至本单。
* **核心目标**：
  1. **REQ-1405/1406**：接线 0x8510/0x8511 处理体——`31 01 <RID> 00` 启动标定（响应 2B：Byte1 位域 = bit7-6 例程状态(10b) + bit5-4 启动检查(10b Normal / 01b Abnormal) → 0xA0/0x90，Byte2 前提条件位掩码）；`31 03 <RID>` 轮询（响应 2B：Byte1 = 0x20\|结果(0 未执行/1 进行中/2 成功/3 失败)，Byte2 = 进度 0-100%）。前提不满足时仍回正响应（Byte1=0x90 + Byte2 掩码）且**不启动标定**；失败原因码不在 03 响应中，改写入 2B20/2B21 记录 Byte2（见下）。
  2. **REQ-1649**：实现标定前提条件检查（8 项位掩码：转向灯/远光/近光/前舱盖/摄像头连接/摄像头通信/内参/SOC）；售后标定不判灯光状态（灯光位返回实际值但不拦截启动）。
  3. **REQ-1647/1648**：重写 `mapErrCodeEol`/`mapErrCodeAft` 错误码映射，对齐需求表（内部错误码 → 客户错误码）。客户码消费方为 2B20/2B21 记录 Byte2（问卷 5.DID sheet 的 0-16 失败原因表与 REQ-1647/1648 冲突，经确认以 REQ-1647/1648 为准）。
  4. **REQ-2090**：Z008 指纹 NVM 默认值 ALL-00 → `00 01 01 00 00 00 00 00 00`；F15B 读逻辑（Z008 9B + Z009 1B）与 F1DF=0x40 已有实现，本单核对确认。
  5. **DID 2B20/2B21 写侧**（REQ-731/732 读侧已有）：标定终态时把 15B 记录（B1 状态、B2 客户错误码、B3 reserve、B4-15 X/Y/Z/Yaw/Pitch/Roll）写入 NVM Z021(EOL)/Z020(AFT)。
* **设计原则**：
  1. **分层不变**：0x31 层只做取值/组包/门控，标定业务逻辑留在既有 common/user 层，不改动状态机结构。
  2. **可生成性**：处理体位于 gen_rid_code 自动生成区，人工修改遵循保留机制（与 RID 0x0203 先例一致）。

### 1.2 适用范围 (Scope)

* **适用控制器/平台**：J02（`cpj_fawvw/veh_j02`，mcu_app_j6_v2，preset `cpj_fawvw_j02_d310`）。
* **核心职责**：0x31 标定例程接线、前提条件位掩码计算、失败原因码映射、Z008 默认值。
* **范围边界**：
  * 不实现 StopRoutine（0x02）——问卷仅登记 0x01/0x03。
  * REQ-731/732 的 2B20/2B21 **读侧** 已有实现（纯 NVM dump），本单补**写侧**（终态写 Z020/Z021，2026-12-11 评审确认纳入本单）。
  * 不改标定 common 层状态机与 IPC 协议（IDC310GAC-7167 已交付）。
  * 不含 A 核标定算法侧（PERMIT/SCHE/RESULT 报文由 A 核提供）。

### 1.3 术语与缩写语

| 缩写语/术语 | 全称 | 本文中含义 |
| :--- | :--- | :--- |
| EOL | End of Line | 下线标定（RID 0x8510，120deg 静态标定，等待 RESULT 28s 超时） |
| AFT | Aftermarket | 售后标定（RID 0x8511，等待 SCHE 进度 + RESULT，25min 超时） |
| calib start status | — | Start 响应 Byte1 bit5-4：10b=Normal（启动检查通过）、01b=Abnormal（存在异常检查项）；bit7-6 例程状态固定 10b → Byte1 全满足=0xA0、不满足=0x90 |
| RoutineResult/progress | — | 03 响应：Byte1 = bit7-4 例程状态(2h) + bit3-0 结果（0h Routine Init / 1h 进行中 / 2h 成功 / 3h 失败）→ 0x20/0x21/0x22/0x23；Byte2 = 进度 0-100%（f(x)=x） |
| MFK | Multi-Function Kamera | 本 ECU（摄像头域控） |

### 1.4 参考文档

| 编号 | 文档名称/链接 | 版本 | 关联内容 |
| :--- | :--- | :--- | :--- |
| R1 | C097FAWVWREQ-1405/1406 | — | RID 0x8510/0x8511 会话/安全矩阵、请求响应长度 |
| R2 | 诊断调查表附图 RID-8510.jpg / RID-8511.jpg（JIRA 附件，本地 `.tmp/req_attachments/`） | — | 请求/响应字节级定义 |
| R3 | C097FAWVWREQ-1649 | — | 8 项前提条件、信号表达式、售后免灯光判定 |
| R4 | C097FAWVWREQ-1647/1648 | — | 内部错误码 → 客户错误码映射表（EOL 30 项 / AFT 20 项） |
| R5 | C097FAWVWREQ-2090 | — | F15B 指纹默认值、F1DF 固定值 |
| R6 | IDC310GAC-7167（前序 Story） | — | 标定 common/user 层与 0x31 桩现状 |
| R7 | ISO 14229-1 | 2020 | $31 RoutineControl 语义 |
| R8 | `2026-11-28-C097FAWVW-40-j02-rid-0203-programming-precondition-design.md` | — | 0x31 处理体 + 位掩码先例、gen_rid_code 保留机制 |

### 1.5 设计约束与假设

* **技术约束**：Classic AUTOSAR；处理体位于 `dia_cfg/src/0x31/ov_dia_0x31_routine_by_identifier_handler.cpp` 生成区（AUTO-GENERATED 标记内），人工逻辑写入既有的 TODO 方法体（gen_rid_code 保留机制，C097FAWVW-40 已增强）；Dcm 配置由问卷生成，问卷已登记 8510/8511 行（本单无需改问卷 RID 表，仅核对）。
* **外部假设**：
  1. `CAN0_BDU_50_PortType`（`valin_cfg_pdu_types.hpp:154`）含全部 5 个灯光/舱盖信号（已核实：`BDU_LeTurnLiCoordReq_u8`/`BDU_RiTurnLiCoordReq_u8`/`BDU_HiBeamCoordReq_u8`/`BDU_LoBeamCoordReq_u8`/`BDU_HoodClsSt_u8`）。
  2. A 核 IPC 错误码即 REQ-1647/1648 的「Internal Error Code」栏取值。
  3. 内参状态依赖 A 核 DTC 0x02060505 关联 R 核 Dem event——当前 R 核 Dem 配置是否有该 event 未确认（开放问题 1）。
* **假设的验证方式**：台架用 DiagnosticTester 注入 BDU_50 信号逐位验证位掩码；错误码用 A 核模拟或 IPC 注入验证映射。

---

## 二、 架构设计与模块间交互 (Architecture & Interaction)

### 2.1 模块依赖关系与调用链

* **上游调用者 / 依赖模块**：Dcm → 0x31 分发表（`m_routineHandlers[1]/[2]`）；信号来自 Com 端口 `g_CAN0_BDU_50_st`。
* **下游被调 / 支撑模块**：标定 common 层（`StartCalibration`/`GetCalibrationStatus`/`GetCalibrationProgress`）、user 层（`CalibrationInfoRam` 的 failed_reason/cause）、`idiaIdBasedReadWrite`（F15B NVM 读）。
* **核心交互时序 / 依赖方向**：

```text
Dcm(31 01 8510 00) ➡️ NRC 门控(13/31/33) ➡️ m_validateNRC_22: 进行中→NRC24 ｜ 字节≠00→NRC31
                                              ｜ 掩码不满足→钩子内直接组 0x90 正响应（短路，不进执行段）
                                        ➡️ m_excuteStartCustomer: StartCalibration(EOL)（到达即全检查通过）
                                        ➡️ m_fillResponseBufferStartReqCustomer: Byte1=0xA0, Byte2=掩码
Dcm(31 03 8510)    ➡️ m_updateCurrentStatusCyclicCustomer: GetCalibrationStatus → RUNNING/FINISHED_OK/FINISHED_NOT_OK
                  ➡️ m_fillResponseBufferResultReqCustomer: Byte1=0x20|结果, Byte2=进度
```

标定执行链（既有，不改）：`StartCalibration` → 状态机 SEND_REQUEST → IPC TX → A 标定 → IPC RX（RESULT/SCHE） → `User_MemoryCalibrationResult`（映射 + RAM 存储）。

EOL 标定整体流程图（诊断仪 / R 核 MCU / A 核 Linux 三方泳道，V1.3 钩子短路方案；源文件 `.tmp/diagrams/j02-eol-calibration-flow-v4.mmd`，交付时可将其存入本仓库）：

```mermaid
graph TD
    subgraph TEST["诊断仪"]
        T1["1003 扩展会话 + 27 Level1 解锁<br/>31 01 85 10 00 Start"]
        T2["31 03 85 10 轮询"]
        T3["22 2B21 读标定记录"]
    end

    subgraph RCORE["R 核 MCU"]
        subgraph DIA["idia 0x31 处理 CEOLCalibration"]
            CHK{"校验链<br/>Dcm 会话/安全 → NRC13 → NRC24"}
            N22{"NRC22 钩子 m_validateNRC_22 仅3101<br/>检查1: 标定进行中 → 7F 31 24<br/>检查2: 字节≠00 → 7F 31 31<br/>检查3: 前置 mask"}
            EXE{"执行段 m_excuteStartCustomer<br/>到达即全检查通过"}
            FILL["fill 段<br/>Start 响应 / 03 结果响应"]
        end

        subgraph COMMON["ov_dia_calibration 公共层"]
            SM["状态机 CalibrationRun 周期 runnable 驱动<br/>INIT → SEND_REQUEST → WAIT_RESPONSE 28s窗口<br/>→ SUCCESS / FAIL / TIMEOUT → INIT"]
            MAP["User_MemoryCalibrationResult<br/>TotalErrCode → 客户码 mapErrCodeEol 超时=0x17<br/>参数 raw/100-offset → x0.1 有符号 失败=0x8000"]
        end

        SIG["CAN 信号 BDU_50<br/>bit4 前舱盖 bit5 近光<br/>bit6 远光 bit7 转向灯"]
        NVM["PDM / NvM Z021 15B<br/>status / cause / XYZ / YPR"]
    end

    subgraph ACORE["A 核 Linux"]
        AC1["标定进程<br/>摄像头 / IMU 标定执行"]
    end

    T1 --> CHK
    CHK -->|"7F 31 31 / 33 / 13 / 24"| T1
    CHK --> N22
    SIG -->|"前提位掩码 bit=1 未满足"| N22
    N22 -->|"进行中 → 7F 31 24"| T1
    N22 -->|"字节≠00 reserve → 7F 31 31"| T1
    N22 -->|"mask≠0 未满足 → 钩子内组 71 01 85 10 90 mask<br/>短路不进执行段 标定不启动 无DIA_SM残留"| T1
    N22 -->|"mask=0 放行"| EXE
    EXE -->|"StartCalibration(EOL)<br/>DIA_SM→RUNNING"| SM
    EXE -->|"正响应"| FILL
    FILL -->|"71 01 85 10 A0 00"| T1
    T2 -->|"31 03 85 10"| FILL
    FILL -->|"71 03 85 10 21 进度(EOL无SCHE钳位2)<br/>/ 22 64 成功 / 23 失败"| T2
    SM -->|"终态 SUCCESS / FAIL / TIMEOUT"| MAP
    MAP -->|"写 Z021 status=1成功 / 2失败"| NVM
    NVM --> T3
    SM -->|"SEND_REQUEST: IPC 发送 CalibrationRequest<br/>IPCTP_INSTANCE_1 / CHANNEL_2"| AC1
    AC1 -->|"RESULT IPC 28s内回传<br/>TotalErrCode + 各传感器失败原因 + 参数"| SM
    AC1 -.->|"PERMIT IPC: A核运行允许标志(预留)"| SM
    AC1 -.->|"SCHE 进度 IPC (仅售后8511, EOL忽略)"| SM
    MAP ~~~ AC1
    FILL ~~~ AC1
```

### 2.2 接口规范定义 (APIs & Callouts)

| 接口类型 (API / Callback) | 函数原型 / 接口名称 | 输入/输出参数说明 | 核心职责与调用时机 |
| :--- | :--- | :--- | :--- |
| **处理体（EOL/AFT 同构）** | `CEOLCalibration::m_excuteStartCustomer` / `CAftermarketCalibration::m_excuteStartCustomer` | OUT: NRC | 仅 `StartCalibration(CALI_TYPE_EOL/AFT)` + 返回码映射（到达即全检查已通过） |
| **处理体** | `m_fillResponseBufferStartReqCustomer` | OUT: resData[3]=routine status, resData[4]=calib start status 位掩码 | 组 2B 启动响应 |
| **处理体** | `m_fillResponseBufferResultReqCustomer` | OUT: resData[3]=0x20\|结果, resData[4]=进度 | 组 2B 结果响应（问卷 03 格式） |
| **处理体** | `m_updateCurrentStatusCyclicCustomer` | OUT: `E_ROUTINE_RUNNING/FINISHED_OK/FINISHED_NOT_OK` | 周期映射 `GetCalibrationStatus()`（入口：idia_cyclic_tasks 既有接线） |
| **处理体** | `m_validateNRC_22` | OUT: NRC 0x24 / 0x31 / 0x90 正响应（短路） | 仅 subfunction 0x01：检查1 进行中→NRC 0x24（读实时状态）；检查2 字节≠00→NRC 0x31；检查3 前提不满足→钩子内直接组 `71 01 85 1x 90 mask` 正响应并置 `E_POSITIVE_RESPONSE`（跳过 executeRequest，不启动标定、无框架状态残留）；03 不拦（进度轮询） |
| **内部辅助（自动生成区外）** | `static uint8_t CalcCalibrationPreconditionStatus(bool isAftermarket)` | OUT: 8bit 位掩码 | 读 `g_CAN0_BDU_50_st` + 内参/SOC/摄像头状态（见 §4.2），集中计算 |
| **既有 common** | `StartCalibration` / `GetCalibrationStatus` / `GetCalibrationProgress` | 见 `ov_dia_calibration.hpp` | 本单不改 |
| **user 层（重写）** | `mapErrCodeEol` / `mapErrCodeAft`（static）+ `m_storeCalibrationRecord`（static） | IN: A 核内部错误码 / 终态+成功标志；OUT: 客户错误码 / 2B20/2B21 记录 | 按 REQ-1647/1648 表映射（§4.2.3）；终态写 Z021/Z020（§4.2.5） |

### 2.3 并发与调度上下文

| 接口 / 共享资源 | 执行上下文 (Task/ISR Cat1/Cat2) | 临界区保护方式 | 备注 |
| :--- | :--- | :--- | :--- |
| 8510/8511 处理体 | Dcm 诊断 Task（Cat2） | 无需额外临界区 | 仅读 Com 端口快照与标定状态 |
| `g_caliStep`/`g_caliStatus` | 标定 10ms Task 写（`CalibrationRun`）、诊断 Task 读 | 单字节枚举读写，原子（与 0x0203 同模式） | 状态机注释约定仅在 run 中修改 |
| `CalibrationInfoRam` | 标定终态写、诊断 Task 读 | 既有机制不变 | user 层已有 |

* **禁止事项**：处理体内不得调用阻塞 API；不得写 Com 端口数据。

### 2.4 初始化时序

* 无新增初始化。处理体在 Dcm 初始化后由分发调用；标定状态机 `CalibrationInit` 由 `ov_diaRunnable init_user` 既有调用。
* F15B：NvM ReadAll 完成后 Z008/Z009 为 NVM 持久值；首刷（未写过 F15A）返回新默认值 `00 01 01 00 00 00 00 00 00` + `00`。

---

## 三、 核心逻辑、状态机与参数规则 (Core Logic & Parameters)

### 3.1 核心状态机设计

无新增状态机。既有标定状态机（INIT→SEND_REQUEST→WAIT_RESPONSE→SUCCESS/FAIL/TIMEOUT）不变；0x31 处理体是它的诊断入口/查询出口。idia 框架状态（已核实源码 `idia_routine_io_control.cpp` / `idia_0x31_routine_control_function.cpp`）：

* 每次请求正响应或 NRC 后 `processResponse → m_initialize()` 重置 `m_serviceProcessingState`（仅 0x78 pending 保持），单次请求内直接组正响应的 handler 无跨请求挂起。
* Start 进入执行段后框架置 `m_diaSMCurrentState_e=RUNNING`（即使 customer 返回 NRC 也置）；`idia_cyclic_tasks()` 周期调用 `m_updateCurrentStatusCyclicCustomer()` 刷新 `m_cyclicFeedbackRoutineState_e`。
* 框架 NRC_24：标定运行中（cyclicFeedback=RUNNING）再 Start → 0x24；**从未启动（cyclicFeedback=INIT）就 03 → 0x24**。本单在 NRC_22 钩子内再做一次进行中检查（读 `GetCalibrationStatus()` 实时值 → 0x24）：框架 NRC_24 读周期任务滞后刷新的 `m_cyclicFeedbackRoutineState_e`，纯框架检查存在 cyclic 刷新窗口内的漏拦；钩子实时读 common 层状态可闭合该窗口。
* **框架状态污染与钩子短路（V1.3 核心动机）**：`m_excuteStart` 进入执行段后**无条件**置 `DIA_SM=RUNNING`（customer 返回正响应或 NRC 均置），且每次请求后的 `m_initialize()` 只复位 `m_serviceProcessingState`、不复位 DIA_SM/cyclicFeedback（仅上电 `m_osInitialize` 复位）。因此"进了执行段但没启动标定"的 Start（前提不满足 0x90 / 字节 NRC31）会把 DIA_SM 推到 RUNNING、cyclic 刷成 FINISHED_OK，**下一个真 Start 落入框架 absorb 分支：正响应 0xA0 但不调 customer——假"正常启动"**，需第三次 Start 才真正启动，违反 REQ-1649 修复前提后重试的语义。修复：这些"不启动"的分支全部前移到 NRC_22 钩子——钩子内置 NRC（24/31）或置 `E_POSITIVE_RESPONSE` + 直接写 resData 组 0x90 正响应（分发器 `idia_routine_control` 对非 pending 码跳过 `executeRequest`，`processResponse` 照常发出），**执行段从未进入，DIA_SM 零推进**。
* 终态后再 Start 第一次走框架 absorb 分支（正响应带掩码、不重启、DIA_SM 回 INIT），第二次才真正重启——该既有行为不变（前提不满足的重试已不再制造 absorb 机会）。absorb 场景 common 层状态为终态（≠RUNNING/IDLE），钩子检查不拦截，语义不受影响。

状态与响应映射（问卷 RID-8510/8511 格式）：

| CaliStatusType（common 层） | m_updateCurrentStatusCyclicCustomer | 03 响应 Byte1（bit3-0 结果） | 03 响应 Byte2（进度） |
| :--- | :--- | :--- | :--- |
| CALI_STATUS_IDLE | E_ROUTINE_FINISHED_OK | 0x20（Routine Init，未标定） | 0x00 |
| CALI_STATUS_RUNNING | E_ROUTINE_RUNNING | 0x21（进行中） | GetCalibrationProgress()（钳位 2-100） |
| CALI_STATUS_SUCCESS | E_ROUTINE_FINISHED_OK | 0x22（成功） | GetCalibrationProgress() |
| CALI_STATUS_FAIL / TIMEOUT | E_ROUTINE_FINISHED_NOT_OK | 0x23（失败） | GetCalibrationProgress()（最后进度） |

> 失败原因（客户错误码）不在 03 响应中——问卷定义 03 Byte2 为进度；原因码写入 2B20/2B21 记录 Byte2（§4.2.5）。Start 响应 Byte1：前提满足（EOL 全位 / AFT 非灯位）= 0xA0，否则 0x90；Byte2 = 完整掩码。

### 3.2 可配置参数表 (Configurable Parameters / Pre-Compile)

| 参数分类 | 参数名称 | 可配置范围 | 默认推荐值 | 作用与影响 |
| :--- | :--- | :--- | :--- | :--- |
| NVM 默认值 | `Pdm_Z008_FingerPrint` Init Value | 9 字节序列 | `00 01 01 00 00 00 00 00 00` | F15B 前 9 字节默认指纹（REQ-2090） |
| 超时（既有） | EOL RESULT 等待 | 固定 | 28 s | common 层既有，不动 |
| 超时（既有） | AFT SCHE+RESULT 等待 | 固定 | 25 min | 同上；问卷 03 限时的关系见开放问题 3 |
| 时间参数 | 8510 Start 响应 Limited Time | 固定 | 100 ms（问卷） | 前提条件检查为本地信号读取，满足 |

---

## 四、 模块详细设计 (Detailed Design)

### 4.1 模块划分与职责

| 子模块/源文件 | 职责 | 对外接口 | 本单改动 |
| :--- | :--- | :--- | :--- |
| `dia_cfg/src/0x31/ov_dia_0x31_routine_by_identifier_handler.cpp` | 8510/8511 处理体接线 | Dcm 分发 | **改**：5 个 TODO 方法体 + NRC_22 + 静态辅助函数 |
| `dia_cfg/src/ov_dia_calibration/ov_dia_calibration_user.cpp` | 错误码映射 + 2B20/2B21 写侧 | 内部 | **改**：重写 mapErrCodeEol/mapErrCodeAft（REQ-1647/1648）+ 终态写 Z020/Z021（§4.2.5） |
| `pdm_cfg/Pdm_Script/J02_NVM_List.xlsx` | NVM 块定义 | Nvm_AutoGen 输入 | **改**：Z008 Init Value → `00 01 01 00 00 00 00 00 00` + General sheet V2.2 行 |
| `pdm_cfg/src/pdm_cfg_BswAdapter.c` | PDM 块 RAM 初值 | — | **改**：`Pdm_Z008_FingerPrint_Ram` 初值手改（J02PATCH P2，ADR-7；不跑 Nvm_AutoGen） |
| 0x22 读 handler（F15B/F1DF） | F15B=Z008+Z009、F1DF=0x40 | — | **不改**（既有 `<J02PATCH P1/P2>` 实现已满足），验证覆盖 |

### 4.2 函数级处理流程

#### 4.2.1 前提条件位掩码（REQ-1649，新静态辅助函数，自动生成区外）

```text
CalcCalibrationPreconditionStatus(bool isAftermarket) -> uint8 status (bit=1 未满足)
bit 定义（问卷 RID List 8510/8511 行，与 REQ-1649 一致）：
  bit0 SOC 正常         —— 判断方式需求 TBD（开放问题 1），暂按"不可用视为满足"
  bit1 内参正常         —— fault_id 0x02060505（A核 DTC 关联 R核 event，开放问题 1），暂按视为满足
  bit2 摄像头通信正常   —— TBD（同上）
  bit3 摄像头连接正常   —— TBD（同上）
  bit4 前舱盖关闭       —— g_CAN0_BDU_50_st.BDU_HoodClsSt_u8 == 0 (Close)，EOL+AFT 都判
  bit5 近光灯关闭       —— BDU_LoBeamCoordReq_u8 == 0，仅 EOL 拦截；AFT 返回实际值不拦截
  bit6 远光灯关闭       —— BDU_HiBeamCoordReq_u8 == 0，同上
  bit7 转向灯关闭       —— BDU_LeTurnLiCoordReq_u8 != 1 && BDU_RiTurnLiCoordReq_u8 != 1，同上
规则：
  - update_flag=0（信号未更新）→ 该位视为满足（0x0203 先例：无信息视为满足）
  - isAftermarket=true 时 bit5/6/7 仍按实际值返回（Byte2 反映真实状态），
    但 m_excuteStartCustomer 不因灯光位掩码非 0 而拒绝（calib start 仍返回 0x02 Normal，REQ-1649 注 2）
```

#### 4.2.2 8510/8511 处理体接线（EOL/AFT 同构，差异仅 CaliType 与前提条件拦截范围）

```text
m_validateNRC_22()（校验链先于框架 NRC_24 执行，V1.3 钩子短路方案）：
  仅 subfunction 0x01（03 进度轮询不进检查）：
    检查1：GetCalibrationStatus()==RUNNING（实时值）→ NRC 0x24（requestSequenceError，
           进行中再启动；闭合框架 NRC_24 cyclic 反馈滞后窗口，见 §3.1）
    检查2：reqData[3]!=0x00（reserve 字节）→ NRC 0x31（requestOutOfRange）
    检查3：mask = CalcCalibrationPreconditionStatus()，缓存 s_caliStartPrecondStatus_u8
           EOL：mask != 0 → 钩子内直接组正响应并短路：
                resData[0..2]=回显(subFunction+RID), resData[3]=0x90, resData[4]=mask,
                resDataLen=5, 置 E_POSITIVE_RESPONSE（分发器跳过 executeRequest，
                标定不启动、DIA_SM 零推进）
           AFT：mask & 0x1F != 0 → 同上（灯位不拦截）
           （附图 0x01=reserve 不启用；0x31/0x90 优先级低于 0x24：ISO 14229 NRC
            升序 24 < 31，时序错误优先暴露）
    全过 → 放行（保持 pending → execute）

m_excuteStartCustomer():
  （字节/进行中/前提检查已在钩子完成，到达即全过）
  ret = StartCalibration(CALI_TYPE_EOL / CALI_TYPE_AFT)
   ret == CALI_START_BUSY  → NRC 0x24（防御保留：钩子检查1已拦，正常不可达）
   ret == CALI_START_NOT_OK → NRC 0x31
   ret == CALI_START_OK → 置 E_POSITIVE_RESPONSE（单次请求内立即组响应，不走 0x78 pending）

m_fillResponseBufferStartReqCustomer():
  掩码读钩子缓存 s_caliStartPrecondStatus_u8（execute 成功路径 mask 恒 0 → 0xA0；
  终态 absorb 路径按当次请求缓存掩码组 0xA0/0x90 + Byte2）
  1. resData[3] = (满足) 0xA0：(2<<6)|(2<<4) Normal ｜ (不满足) 0x90：(2<<6)|(1<<4) Abnormal
     EOL 判全掩码；AFT 判 mask & 0x1F（灯位不影响 Byte1）
  2. resData[4] = 完整掩码（AFT 灯位仍按实际值上报）
  3. resDataLen = 5

m_updateCurrentStatusCyclicCustomer():
  RUNNING → E_ROUTINE_RUNNING；FAIL/TIMEOUT → E_ROUTINE_FINISHED_NOT_OK；IDLE/SUCCESS → E_ROUTINE_FINISHED_OK（§3.1 表）
  （周期入口：idia_cyclic_tasks → m_updateCurrentStatusForRegisteredIdentifiersCyclic，框架已接线，无需本单新增调用）

m_fillResponseBufferResultReqCustomer():
1. resData[3] = 0x20 | 结果（0 未执行 / 1 进行中 / 2 成功 / 3 失败，从 CaliStatusType 映射）
2. resData[4] = 进度：IDLE → 0；其余 GetCalibrationProgress()（common 层钳位 [2,100]，
   EOL 无 SCHE 更新 → 进行中/终态均为 2，AFT 随 SCHE 递增）
3. resDataLen = 5
```

> NRC_13（长度，链内序在 security 之后）、NRC_33（安全 `E_SECURITY_LEVEL_2`，对应问卷 Level1 列）为生成代码已有，本单不改，测试覆盖。
> 会话拒绝（2026-12-14 台架实测）：8510/8511 在问卷会话列仅配 Extended，Default 下由 Dcm RID 级直接回 `7F 31 7F`（serviceNotSupportedInActiveSession），不进 idia 校验链——与 0x0203（Dcm 放行所有会话、idia 层回 NRC31）机制不同。

#### 4.2.3 错误码映射重写（REQ-1647/1648）

```text
mapErrCodeEol（A核内部码 → 客户码，REQ-1647 全表 30 项）：
  0x00→0x00 CALIB_NO_ERROR；0xC8→0x26 INTRINSIC；0xC9→0x27 NOT_CALIBRATED；
  0x80→0x01 LOAD_CONFIG … 0x94→0x21 INVALID_VALUE；0x9C~0x9F→0x22~0x25；未命中→保留默认 OTHER 类（开放问题 2）
mapErrCodeAft（REQ-1648 全表 20 项）：
  0x00→0x00；0xC8→0x14 INTRINSIC；0xC9→0x15 NOT_CALIBRATED；
  0x01→0x01 MISS_CAMERA_CONFIG … 0x18→0x13 PARAM_SAVE；未命中→默认
既有占位映射（IDC310GAC-7167 期，0x01~0x0A 系列语义不符新表）整体删除替换。
cause 的消费方是 2B20/2B21 记录 Byte2（User_MemoryCalibrationResult 写 NVM，
见 §4.2.5）；03 响应 Byte2 按问卷为进度，不再携带原因码。
```

#### 4.2.5 DID 2B20/2B21 写侧（终态记录写 NVM）

```text
触发点：User_MemoryCalibrationResult（common 层状态机终态步调用一次，
        调用时 g_caliType 尚未清 NULL，可区分 EOL/AFT）
目标块：EOL → Z021（NvMConf_..._Z021_EolCalibStatus，58）/ AFT → Z020（..._Z020_AftermarketCalibStatus，57）
        两块均 15B、iPdm_ReadWriteImmediately
记录布局（问卷 5.DID sheet）：
  B1 状态（1=已标定 / 2=标定失败）、B2 失败原因（REQ-1647/1648 客户码，成功=0x00）、
  B3 reserve 0x00、B4-5 X / B6-7 Y / B8-9 Z（位置，signed ×0.1）、
  B10-11 Yaw / B12-13 Pitch / B14-15 Roll（角度，signed ×0.1），大端
参数换算（V1.7，分层定稿）：A 核 IPC 报角度弧度、位置毫米。
  共享层 HandleCalibrationResult 直接赋值存物理值——CalibrationInfoRam_st
  （已上移共享层 hpp，参数字段 float）不做任何转换；
  veh_j02 用户层 m_storeCalibrationRecord 编码为问卷总线值（signed int16，
  问卷 5.DID sheet AF 列 f(x)=0.1x）：角度 ×572.9578（rad→0.1°，180/π×10）、
  位置 ×10（mm→0.1mm），四舍五入后经 int16 补码截断存 uint16
  （负值直接 float→uint16 为 UB）
  成功：B4-15 大端写入编码后的 FV120 参数；失败/超时：B4-15 全部写 0x8000
  （-3276.8 恰在位置量程之外，作无效值标记，需求未定义失败时参数取值，本单约定）
写入方式：idiaIdBasedReadWrite(E_DIA_WRITE_REQUEST) 单次触发——iPdm 写路径
  同步 memcpy 到 PDM RAM 块后 NvM_WriteBlock 入队自主完成（已核实
  iPdm_CoreNvmBswAdapter.cpp），栈上缓冲在调用内消费完，无需轮询与状态机改动
```

#### 4.2.4 Z008 默认值与 F15B/F1DF（REQ-2090）

```text
1. J02_NVM_List.xlsx：Z008 Init Value 'ALL-00' → '00 01 01 00 00 00 00 00 00'，General sheet 版本记录加 V2.2 行
2. pdm_cfg/src/pdm_cfg_BswAdapter.c：Pdm_Z008_FingerPrint_Ram[9] 改为 00 01 01 00 00 00 00 00 00
   （J02PATCH P2）——**不跑 Nvm_AutoGen 重生成**（实施时 ETAS trial license 已于 2026-12-01 过期，
   ISOLAR BSW 生成不可用；纯 init 值改动按 C097FAWVW-84 Z013 先例手改。已核实 NvM arxml
   （J6B_NvM_EcucValues.arxml）不承载 PDM 块默认值：NvMRomBlockNum=0，默认值仅存在于该 RAM 数组，
   手改即为完整改动）
3. F15B 读（0x22，<J02PATCH P1>）：Z008(9B)+Z009(1B)——F15A 已写入则 NVM 存储值返回（Z008 即 F15A 块，
   结构已满足）；Z009 Init=ALL-00 即第 10 字节 0x00，无其他写入方 → 满足"固定 0x00"
4. F1DF=0x40（<J02PATCH P2>）：已实现，回归验证覆盖
```

### 4.3 内部数据结构设计

无新增缓冲（响应 5 字节组在 resData；位掩码计算为栈上单字节）。`CalibrationStatusCode` 枚举（user 层）保留，映射函数按新表重写。

### 4.4 消息级时序

```text
Tester                     Dcm/0x31                     Calibration common layer        A-core(IPC)
  |--31 01 85 10 00------->| Gating(13/31/33)               |                         |
  |                        |--CalcPrecondition(local signals)-->|                    |
  |                        |--StartCalibration(EOL)------>|--SEND_REQUEST(IPC TX)-->|
  |<-71 01 85 10 A0 00-----| (All satisfied: 0xA0+mask 00) |                         |
  |      (Not satisfied: 0x90+mask, calibration not started) |                      |
  |--31 03 85 10---------->| (periodic updateCurrentStatus) |<--SCHE/RESULT-----------|
  |<-71 03 85 10 <B1> <B2>-| B1=0x20|result B2=progress%    |  User_MemoryCalibration |
  |                        |                                |  →Z021/Z020 record write|
```

---

## 五、 异常处理、容错与安全机制 (Error Handling & Safety)

| 异常/边界场景 | 潜在风险 | 通用防御与降级策略 |
| :--- | :--- | :--- |
| 前提条件信号丢失（`update_flag=0`） | 误拦截标定 | 按 0x0203 先例：无信息视为满足（不置位） |
| 标定进行中重复 Start | 状态机被打断 | NRC_22 钩子检查1（限定子功能 0x01，读实时 `GetCalibrationStatus()`）→ NRC 0x24，先于框架 NRC_24 生效并闭合其 cyclic 反馈滞后窗口（ADR-12） |
| 不启动的 Start 污染框架状态（absorb 吞掉重试） | 0x90/0x31 的 Start 推进 DIA_SM → 下一个真 Start 被 absorb 吞掉回假 0xA0 | 钩子短路：不启动的分支（24/31/0x90）全部在 NRC_22 钩子内终结，执行段零进入（ADR-14，§3.1） |
| 请求字节非 0x00 | 未定义行为 | NRC 0x31（0x01 为 reserve，不启用） |
| A 核错误码未在映射表 | 诊断仪收到误导码 | 未命中默认码（mapErrCodeEol→0x26 / mapErrCodeAft→0x14） |
| NvM 读 Z008 失败/首刷 | F15B 返回全 0 | 首刷返回新默认值；读失败沿 idiaIdBasedReadWrite 既有 NRC 路径 |
| 超时（EOL 28s / AFT 25min） | 例程挂起 | common 层状态机 TIMEOUT 终态 → 03 响应 0x23 + 最后进度；原因码写 2B20/2B21 |
| 从未启动就 03 / 终态后再 Start | 语义混淆 | 从未启动 03 → 框架 NRC 0x24；终态后首次再 Start 走框架 absorb 分支（正响应不重启，第二次才重启）——框架既有语义，测试用例固化 |
| 2B20/2B21 写时 NvM 写失败 | 记录丢失 | PDM 单次触发 fire-and-forget（块为 ReadWriteImmediately，NvM 队列自主完成）；写返回值已检查（OCR 280800 修复，develop `b859adf62`；OCR 280939 修正：`E_RESPONSE_PENDING`（PDM `E_WRITE_ACCEPTED` 的映射，正常排队成功返回）一并视为成功，develop `482ce6639`），失败经 DiagTrace_LogDiaRid 记录 CAL 事件（rid/stage RESULT/NRC/cause）供离线诊断；失败仅影响本次记录，读侧仍回 RAM/旧值，后续标定终态会覆盖重写 |
| BSW 重生成覆盖手工改动 | J02 无 restore_handedit 白名单 | 本单不跑重生成（ADR-7）；后续如重跑 Nvm_AutoGen 需按 C097FAWVW-24 ADR-3 恢复手工改动并重放 J02PATCH P2 |

* **安全机制追溯**：REQ-1649 前提条件 → §4.2.1；REQ-1647/1648 错误码 → §4.2.3；REQ-2090 默认值 → §4.2.4。

---

## 六、 验证、测试与集成要求 (Verification & Integration)

### 6.1 资源消耗与性能基线

| 指标 | 预算/基线 | 测量方法 |
| :--- | :--- | :--- |
| CPU 负载 | Start 响应 < 100 ms（问卷 Limited Time） | 本地信号读取，微秒级；DiagnosticTester 实测 |
| RAM / ROM | RAM 0 新增；ROM 增 < 1 KB（映射表 + 辅助函数） | map 文件对比 |

### 6.2 验收标准

- [x] 编译通过（develop + DV 两分支，零警告）
- [x] 会话/安全矩阵（2026-12-14 台架实测）：Default 下 8510/8511 拒绝 `7F 31 7F`（Dcm RID 级会话配置 serviceNotSupportedInActiveSession，问卷 9.Routine ID 会话列仅 Extended，不进 idia 校验链；0x0203 在当前 develop 固件上同样为 Dcm 层 `7F 31 7F`——2026-12-14 复测发现，旧固件为 idia 层 NRC31 `7F 31 31`，机制已趋同）；Extended 未解锁 NRC 0x33；解锁后通过
- [ ] `31 01 8510 00` 全满足 → `71 01 85 10 A0 00`（已实测）；注入各灯光/舱盖信号逐位验证 Byte2 位掩码（bit4~bit7）（待 BDU_50 注入）
- [ ] 售后标定灯光打开仍可启动（Byte1=0xA0，Byte2 灯光位反映实际值）（待 BDU_50 注入）
- [ ] 前提不满足 → 正响应 `71 01 85 10 90 <mask>`（钩子内直接组，不进执行段），不启动标定、无框架状态残留（03 仍按"从未启动"回 7F 31 24）（待 BDU_50 注入；reserve 字节路径已实测等价闭环）
- [x] `31 03` 轮询：RUNNING 期间 Byte1=0x21 + 进度（钳位 02）；失败终态 0x23 + 最后进度；从未启动（含被钩子拒绝的 Start 之后）03 → 7F 31 24；标定中再 Start → 7F 31 24（2026-12-14 实测：进行中断言见 logs/calib_eol_start_fail/20261214_114927、20261214_120944；A 核响应时序漂移 <1s~28s，该窗口断言不进回归用例）
- [x] 前提不满足重试链路（reserve 字节 NRC31 路径实测等价闭环）：被拒 Start 后下一个 Start 真正启动（03 为 0x21），不被 absorb 吞掉；0x90 掩码路径待 BDU_50 注入
- [x] 2B20/2B21 写侧（2026-12-14 实测）：EOL 失败终态 2B21 = `02 <cause> 00 8000×6`（status=2、参数无效标记；cause 两种合法值均实测——A 核 28s 无响应 TIMEOUT 路径 mapErrCodeEol(0x90)=0x17 完整记录见 logs/calib_eol_start_fail/20261214_120944，A 核回 FAIL 且内部码 0x01/0xF9 未命中 REQ-1647 表 → 默认 0x26）；2B20 保持默认全零；成功路径参数换算（A 核联调）
- [x] F15B 首刷读回 `00 01 01 00 00 00 00 00 00 00`（2026-12-14 实测）；2E 写 F15A 后 F15B 前 9 字节返回写入值（f15a_writeback）；F1DF 读回 0x40（实测）
- [ ] 问卷/NVM 表与需求单一致（Z008 默认值核对）

### 6.3 验证手段

- `tools/DiagnosticTester`：`testcase/j02/calib_rid_8510_8511/`（2026-12-14 台架 26/26 全绿 + 修复②后复验 34/34，规范顺序：先 calib_rid 后一次性用例，均需干净上电；证据 logs/calib_rid/20261214_140819、calib_eol_start_fail/20261214_140927、rid_0203_precondition/20261214_141109）
  - `calib_rid.yaml`（16 步）：会话矩阵（Default NRC7F）、NRC13（链内序 security→length，须解锁后测）、reserve 字节、F15B/F1DF、从未启动 03 → NRC24、被拒 Start 后 03 仍 NRC24（无状态残留）
  - `calib_eol_start_fail.yaml`（一次性，10 步，原名 calib_eol_start_timeout）：reserve 拒绝 → Start 0xA0 → while 轮询至失败终态 0x23 → 2B21 记录核对（status/参数全字节 + cause 前缀，cause 0x17/0x26 均合法见步骤注释）→ 2B20 默认全零 → absorb 行为固化（终态后再 Start 0xA0 不重启 + 03 读残留终态 0x23，ADR-15）
  - `rid_0203_precondition.yaml`（8 步，0x31 框架共用回归）：默认会话拒绝期望已随当前 develop 固件更新为 `7F 31 7F`（Dcm RID 级，旧固件 idia NRC31 `7F 31 31`；2026-11-28 vs 2026-12-14 行为变化，非本单引入）
- 台架 A 核（EVM，BSD/hobot）实测特性：标定 IPC 应答时序漂移大（<1s ~ 28s 内回 FAIL，或不回），EVM 侧内部错误码（0x01/0xF9/total=6）不在 REQ-1647 表内 → 失败 cause 落默认 0x26；28s 无响应走 TIMEOUT 路径 cause=0x17。两条终态路径均已实测取证（DiagTrace CAL 事件 + /log/mcu/message）
- 成功路径（0x22 + 参数换算）与 AFT 25min 全流程需 A 核环境联调（EVM 台架 A 核必回失败/超时）
- 信号注入：`tests/harness/` 注入 BDU_50 帧（参照 dcm_rid_0203_precondition 先例的 inject_and_query 模式，注意 0x0203 遗留的 iBRS_01/VCU_VehInfo 注入不生效教训——BDU_50 同通道已验证可生效）
- A 核错误码：台架 A 核侧配合或 IPC 注入

---

## 附录A：需求追溯矩阵

| 需求编号 | 需求摘要 | 设计章节 | 验证章节/用例 |
| :--- | :--- | :--- | :--- |
| REQ-2090 §1 | F15B 指纹默认值 + F15A 写入回读 | §4.2.4 | §6.2 F15B 用例 |
| REQ-2090 §2 | F1DF 固定 0x40 | §4.2.4（既有实现核对） | §6.2 F1DF 回归 |
| REQ-1405 | EOL 8510 Start/Results 接线、会话安全 | §4.2.2 / §2.2 | §6.2 矩阵+轮询用例 |
| REQ-1406 | AFT 8511 同构 | §4.2.2 | 同上 |
| REQ-1647 | EOL 错误码映射 30 项 | §4.2.3 | §6.2 错误码抽验 |
| REQ-1648 | AFT 错误码映射 20 项 | §4.2.3 | 同上 |
| REQ-1649 §表 | 8 项前提条件位掩码 | §4.2.1 | §6.2 逐位用例 |
| REQ-1649 注1 | 前提不满足正响应携带检查结果、不启动 | §4.2.2 | calib_eol_start_timeout / 位掩码用例 |
| REQ-1649 注2 | 售后免灯光判定 | §4.2.1 / §4.2.2 | §6.2 售后灯光打开用例 |
| 问卷 9.Routine ID（RID-8510/8511 行） | Start/03 响应字节位域格式 | §3.1 / §4.2.2 | 两个 yaml 全部响应断言 |
| 问卷 5.DID（2B20/2B21 行） | 标定记录 15B 布局（写侧） | §4.2.5 | calib_eol_start_timeout 2B21/2B20 断言 |

## 附录B：设计决策记录 (ADR 摘要)

| # | 决策 | 备选方案 | 选择理由 |
| :--- | :--- | :--- | :--- |
| 1 | 前提条件不满足走正响应（Byte1=0x90 + Byte2 位掩码，问卷位域格式），不走 NRC 0x22，且不启动标定 | 前提不满足回 NRC 0x22 | 需求方确认（2026-12-11）：预检查在 3101 流程内做，不过时「直接响应对应的结果正响应，数据按需求写」；进行中再 Start 的拒绝语义由 V1.2 改为 NRC 0x24（ADR-12） |
| 2 | 位掩码计算抽为自动生成区外静态辅助函数 | 写进处理体 | 处理体在 gen_rid_code 生成区，重生成会覆盖（0x0203 ADR-2 同款） |
| 3 | F15B 不改读代码，仅改 Z008 默认值 | 硬编码默认值进 0x22 | NVM Init Value 是配置正确落点；2E 写 F15A 覆盖 NVM 后回读写入值语义自然成立 |
| 4 | 错误码映射整体重写为 switch 全表 | 增量改既有占位映射 | 占位映射（IDC310GAC-7167 期无需求单）语义与新表不符，保留会引入死码 |
| 5 | TBD 前提项（SOC/内参/摄像头连接/通信）暂按"不可用视为满足" | 阻塞等待需求补全 | 0x0203 先例（REQ-33 同款条款）；需求侧 TBD 补全后逐项落位（开放问题 1） |
| 6 | 双分支交付 develop + DV 各自独立生成、独立 PR | 只交付 develop | 继承 C097FAWVW-94/66 先例（两分支基线已分叉） |
| 7 | Z008 默认值手改 `pdm_cfg_BswAdapter.c`（J02PATCH P2），不跑 Nvm_AutoGen 重生成 | Nvm_AutoGen 重生成 + ADR-3 白名单恢复 | 实施时 ETAS trial license 已过期（2026-12-01），ISOLAR BSW 生成不可用；NvM arxml 不承载 PDM 默认值（NvMRomBlockNum=0），纯 init 值改动按 C097FAWVW-84 Z013 先例手改即完整 |
| 8 | NRC_22 钩子检查限定子功能 0x01，"不启动"的分支（进行中 24 / 字节 31 / 前提 0x90）全部终结在钩子内 | 检查分散在钩子 + execute（V1.1/V1.2 方案） | 校验链 NRC_22 先于框架 NRC_24；无条件 RUNNING 检查会把标定进行中的 03 进度轮询误拦，故限定 0x01；全部前移到钩子是需求方评审意见（2026-12-14）——见 ADR-14 |
| 12 | 进行中再 Start 回 NRC 0x24（requestSequenceError），不回 0x22 | NRC 0x22（V1.1 方案） | 需求方评审意见（2026-12-13）：进行中属时序错误语义；且钩子实时读 `GetCalibrationStatus()` 可闭合框架 NRC_24 的 cyclic 反馈滞后窗口（§3.1）；StartCalibration BUSY 分支防御保留映射 0x24 |
| 13 | 前提位掩码经文件静态变量 `s_caliStartPrecondStatus_u8` 在 NRC_22 钩子单点写入，fill 消费 | fill 自行重算（V1.1 方案） | 钩子单点计算缓存（诊断请求串行化，无并发覆盖；EOL/AFT 共用一个缓存变量亦安全）；fill 的 0xA0/0x90 + Byte2 与钩子短路响应同源同值 |
| 14 | 前提不满足的 0x90 正响应由 NRC_22 钩子直接组（写 resData + 置 `E_POSITIVE_RESPONSE` 短路），请求字节校验一并前移钩子；不改 components/idia | execute 内置 E_POSITIVE_RESPONSE 返回（V1.1/V1.2）或 fill 层补偿启动或改框架 `m_excuteStart` | 框架 `m_excuteStart` 进执行段无条件置 DIA_SM=RUNNING 且请求后不复位——V1.1/V1.2 方案下 0x90/0x31 Start 会制造假 RUNNING，下一个真 Start 被 absorb 吞掉回假 0xA0（§3.1）；分发器对非 pending 码跳过 `executeRequest` 且 `processResponse` 照常发出钩子组的 resData（源码核实），钩子短路使执行段零进入、DIA_SM 零推进；本版不改 components（需求方约束 2026-12-14），fill 补偿启动属副作用进 fill 层、改框架属跨项目影响，均不取 |
| 15 | OCR 280809（标定终态后再 Start 被框架 absorb 吞掉）不修框架，维持既有幂等语义 | 改 `m_excuteStart` FINISHED 分支为重新执行（曾实现并编译验证后按用户评审撤回）/ 回 NRC 拒绝 | 框架函数头注释明示设计意图 "allow Positive Response for multiple Start Requests but deliver the data only once"：嵌套 if（RUNNING 且支持位≠仅 START，即 01+03 例程）运行中再 Start 直接正响应+复位 INIT；仅 01 例程 0x78 pending 至 OK/ERROR 由 FINISHED 分支收尾。8510/8511 属 01+03 例程，终态后再 Start 回正响应+复位 INIT 不重启，第二条 Start 即真重跑——测试仪再发一次即达意，属既定语义（用户评审 2026-12-14 确认不改 components/idia）；台架固化断言（calib_eol_start_fail：再 Start 0xA0 + 03 读残留终态） |
| 9 | 03 Byte2 按问卷取进度（IDLE 显式 0），失败原因码移入 2B20/2B21 记录 Byte2 | 03 Byte2 携带客户错误码（原设计） | 问卷 9.Routine ID 明确 Byte2=calibration progress 0-100%；问卷 5.DID 的 2B20/2B21 Byte2 才是失败原因位，且经确认取值以 REQ-1647/1648 客户码为准（问卷 0-16 表与需求单冲突） |
| 10 | Z020/Z021 写入为 PDM 单次触发 fire-and-forget，不加轮询状态机 | 两阶段轮询（2E 写先例）/common 层加周期钩子 | iPdm 写路径同步 memcpy + NvM 队列自主完成（块配置 ReadWriteImmediately）；两阶段是 Dcm 响应语境需要，任务语境无响应要组；改 common 层违反本单不动状态机约束 |
| 11 | 失败/超时记录参数字段写 0x8000（±3276.8 恰在位置量程外） | 写 0 / 写 RAM 残留值 | 需求未定义失败时参数取值；0 会被读成"完美居中"，残留旧值有误导性，显式无效标记最不易误读 |

## 附录C：开放问题 (Open Issues)

| # | 问题描述 | 影响 | 责任方 | 跟踪截止时间 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | REQ-1649 四项判断方式 TBD（摄像头连接/通信、内参 DTC 0x02060505 关联 R 核 event、SOC）；内参项需确认 R 核 Dem 是否已有对应 event，无则需 Dem 配置联动 | 四个 bit 暂恒 0（视为满足），需求补全后逐项落位 | 需求方（Zane Zhang）/ Dem 配置 | 台架验证前 |
| 2 | ~~Byte1 取值枚举~~ 已解决：问卷 9.Routine ID sheet 定义位域（Start 0xA0/0x90、03 0x20~0x23），映射未命中默认码 EOL 0x26 / AFT 0x14 | 无（已闭环） | — | 已闭环（2026-12-11） |
| 3 | ~~问卷 8511 03 行 Limited Time 5min vs common 层 25min~~ 已解决：03 即时返回当前状态与进度（ISO 14229 语义），Limited Time 为单次 03 响应的 Dcm 限时，与标定总时长无冲突 | 无（已闭环） | — | 已闭环（2026-12-11） |
| 4 | 问卷 5.DID sheet 2B20/2B21 Byte2 的 0-16 失败原因表与 REQ-1647/1648 客户码表冲突 | 写侧 Byte2 取值 | 已确认按 REQ-1647/1648（2026-12-11 评审），如需改问卷请需求方同步 | 已决策 |
