# ⚙️ J02 诊断全链路日志与解析系统设计方案

| 文档基础属性 | 内容说明 | 架构与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **功能模块名称** | J02 诊断全链路日志与解析系统（`DiagTrace` + `DiagLogAnalyzer`） | **所属软件层级** | BSW 诊断链路（CanIf / CanTp / PduR / IpcTp / Dcm）+ 上位机工具 |
| **文档状态** | 🟢 方案定稿（Phase 1 原型实现中） | **安全与质量要求** | Cat1/Cat2 ISR 零阻塞、零动态内存、不破坏 ETAS 代码生成 |
| **模块负责人 / 作者** | @Hua Yao / 姚华 | **关联输入/输出** | 📄 `tools/DiagLogAnalyzer/schema/diag_trace_schema.yaml` ｜ 📄 `tools/DiagLogAnalyzer/` |
| **关联规范** | AUTOSAR CP R4.4 (SWS_Dcm / SWS_Dlt) + ISO 14229-1 (UDS) | **平台** | Horizon J6B / ARM Cortex-R52 (Rcore) + QNX (Acore) |

> **📝 变更记录**
> * `2026-12-08`｜@Hua Yao｜V1.0｜初版：定稿二选一格式（KV / DLT Non-Verbose 方案 A）、统一 RingBuffer 保序、14 事件 Schema 与双格式解析器架构

---

## 一、 概述 (Overview)

### 1.1 背景与目标
* **痛点**：J02 诊断存在 **DoCAN**（`Can → CanIf → CanTp → PduR → Dcm`）和 **DoIP/IPC**（`Acore DoIP → MCAL IPC → Cdd_PduR_IpcTp2Dcm → Dcm`）双通道。现有日志缺少统一的诊断打点规范，难以从 `/log/mcu/message` 中自动还原单条诊断请求（如 `10 01 → 50 01`）的全链路轨迹、各层耗时、NRC 产生位置与通道互斥状态。
* **核心目标**：
  1. 规范 J02 诊断全链路“哪些需要打、在哪里打、打哪些字段”；
  2. 同步支持 **规范化 KV 文本** 与 **标准 AUTOSAR DLT (Non-Verbose)** 两种格式（**配置二选一**，单通道纯净输出）；
  3. 禁掉慢速串口，统一走 J6B 既有 `LogSyncAcoreOnly` 发往 A 核 `/log/mcu/message`（DLT 走 **方案 A**：单行 `[DLT] <hex>` 封装，同时预留独立二进制通道钩子 `DiagTrace_SendDltRaw`）；
  4. 提供上位机统一解析工具 `tools/DiagLogAnalyzer/`，兼容 KV 文本、方案 A `[DLT] <hex>` 及纯 `.dlt` 文件，自动聚合 UDS 事务并输出 **Perfetto 甘特图**、**HTML/CSV 报告** 与 **标准 `.dlt` 文件**。

### 1.2 J6B 底层 Log 模块核实结论（设计依据）
基于 `hobot_j6b_mcal/Service/Log/` 源码核实：
* `LogSyncAcoreOnly`（`Log_Sync.c:119`）仅发 A 核不写串口，底层调 `Log_Send_To_Acore`（`Log_Acore.c:94`）写入 30 KiB `Log_AcoreRing` → 6 KiB 共享 SRAM 窗口（`0x3FFE6000`）→ A 核落盘 `/log/mcu/message`。
* **关键约束 1**：`Log_Send_To_Acore` 与 `Log_AcoreBufferWrite` **内部无锁**，且 `LogSyncAcoreOnly` 在调用者上下文跑 `smprintf` → **严禁在 Cat1/Cat2 ISR 中直接调用**，必须经过独立无锁 RingBuffer 异步消费。
* **关键约束 2**：`0x3FFE6000` 为全 MCU 共享文本日志窗口 → 直接写含 `0x00` 的裸 DLT 二进制存在 A 核切行截断及混包风险，因此默认采用 **方案 A（`[DLT] <hex>` 经 `LogSyncAcoreOnly` 输出）**，与 J6B 自带的 `Log_BufferDump` 机制保持一致。
* **关键约束 3（单次底层调用 ≤ 256 字节硬上限）**：`Log.h` 定义 `LOG_SINGLE_TOTAL_LEN = 256`，`Log_PrefixTimeAndCore` 最坏占用 40B，加 `\r\n\0`（3B）后，**单次传给 `LogSyncAcoreOnly` 的正文严格不得超过 213 字节**。本方案所有事件已静态收敛：
  * KV 模式最长事件（`DCM_RX`）正文最坏 **100B**（含前缀总计 **140B ≤ 256B**）；
  * DLT 方案 A 最长帧（42B 裸帧 → 84B Hex + `[DLT] `）正文最坏 **92B**（含前缀总计 **132B ≤ 256B**）；
  * `gen_schema.py` 在生成期强制校验单行长度 ≤ 213B，超限即拒绝生成。

---

## 二、 架构设计 (Architecture)

### 2.1 端到端数据流
1. **打点前端（ISR + Task 统一入口）**：各层仅调用 `DiagTrace_Emit(msgId, &rec, len)`，单次写入 **< 2µs**，零 `snprintf`、零 OS 锁。
2. **统一无锁 RingBuffer**：256 槽 × 26 字节（6.5 KiB 静态 RAM），ISR 与 Task 全部入同一个队列，由 `RE_HRTgt_10ms` 单消费者顺序出队，**天然保证全链路严格按 `ts_us` 保序**。
3. **二选一输出后端（`DiagTrace_MainFunction_10ms`）**：
   * `DIAG_TRACE_FMT_KV`：按 Schema 格式化为 `[ts_us][MOD][EVT] k=v ...` → `LogSyncAcoreOnly`；
   * `DIAG_TRACE_FMT_DLT`：组装标准 AUTOSAR DLT v1 Non-Verbose 帧（22B 帧头 + 4B MsgID + ≤16B 原始载荷）→ 方案 A 编码为 `[DLT] <HEX>` → `LogSyncAcoreOnly`（同时预留 `DiagTrace_SendDltRaw` 钩子支持后续独立 IPC/UDP 通道）。
4. **单一真源（Schema-Driven）**：`tools/DiagLogAnalyzer/schema/diag_trace_schema.yaml` 一键生成：
   * `DiagTrace_Events.h`（MCU C 结构体、MsgID 枚举、KV/DLT 描述表）
   * `j02_diag_trace.xml`（标准 DLT Fibex，可直接导入 `dlt-viewer`）
   * `diag_trace_schema.json`（Python 解析器字典）

### 2.2 配置与防刷屏策略
* **格式配置**：`DIAG_TRACE_FMT_OFF(0)` / `DIAG_TRACE_FMT_KV(1)` / `DIAG_TRACE_FMT_DLT(2)`（编译期默认 + 运行期可切）。
* **档位配置**：
  * **L1（日常/台架常开档）**：`DCM 全开 + IPCT 互斥 + 底层全部 ERR`；
  * **L2（全链路 Trace 档）**：额外打开 `CANIF + CANTP + PDUR` 诊断 ID 追踪。
* **高频防刷屏红线**：
  1. `CanIf` 仅放行 J02 诊断 CAN ID 白名单（物理 `0x754`/`0x75C` + 功能寻址 ID）；
  2. `CanTp` 多帧传输仅记录 `SF`、`FF`、`RX_END/TX_END` 与异常，**绝不逐帧记录 CF**；
  3. `0x3E 80`（TesterPresent）默认抑制，仅内部计数；
  4. Payload 超过 8 字节一律截断取前 8 字节 + 完整 `len`。

---

## 三、 J02 代码落点与核心事件规范

### 3.1 J02 落点清单（优先非生成区，防 ETAS 覆盖）

| 层级 | 上下文 | J02 落点文件 | 性质 |
| :--- | :--- | :--- | :--- |
| **CanIf** | Cat2 ISR | `BswRta/integration/src/bsw/CanIf/integration/CanIf_Integn.c` | 非生成区 ✅ |
| **CanTp** | Cat2 ISR / Task | `BswRta/integration/src/bsw/CanTp/integration/CanTp_CallOut.c` + `CanTp_Prv.c` | Callout 非生成 ✅ / 补丁白名单 |
| **PduR** | Cat2 ISR / Task | `BswRta/src/bsw/PduR/PduR_LoTp.c` + `PduR_UpTp.c` | 补丁白名单（J02 已有补丁） |
| **DoIP/IPC** | Cat1 ISR + Task | `Cdd_PduR_IpcTp2Dcm` + `Dcm_ChannelMutex` | 非生成区 ✅ |
| **DCM** | Task | `BswRta/integration/src/bsw/Dcm/integration/DcmAppl_*.c` + `dia_cfg/src/ov_dia_notification/ov_dia_notification.cpp` | 非生成区 ✅ |

### 3.2 核心事件目录（15 个事件：14 业务 + 1 系统丢包）
详见单一真源 `tools/DiagLogAnalyzer/schema/diag_trace_schema.yaml`：
* **CanIf (`CANI`)**：`0xDD010101` (`RX`)、`0xDD010201` (`TXCF`)、`0xDD010F01` (`BUSO`)
* **CanTp (`CNTP`)**：`0xDD020101` (`RX`)、`0xDD020201` (`TXCF`)、`0xDD020F01` (`ERR`)
* **PduR (`PDUR`)**：`0xDD030101` (`RX`)、`0xDD030201` (`TX`)
* **DCM (`DCM `)**：`0xDD040101` (`RX`)、`0xDD040201` (`TXCF`)、`0xDD040301` (`PEND`)、`0xDD040401` (`FSM`)
* **DoIP/IPC (`IPCT`)**：`0xDD050101` (`RX`)、`0xDD050201` (`MUTX`)
* **系统 (`SYS `)**：`0xDD000F01` (`DROP`)

---

## 四、 上位机解析系统（`tools/DiagLogAnalyzer/`）

* **输入自动识别**：支持直接输入 A 核 `/log/mcu/message`（自动识别 KV 行或 `[DLT] <hex>` 行）以及纯 `.dlt` 二进制文件。
* **统一事务聚合**：以 `CANIF_RX` / `IPCT_RX` 为起点、`DCM_TXCF` / `CANIF_TXCF` 为终点聚合为 `UdsTransaction`，计算各层微秒级耗时（`T_rx_stack`、`T_dcm_proc`、`T_tx_stack`、`T_total`）。
* **6 类自动异常检测**：
  1. `P2_TIMEOUT`（无 0x78 时 > 50ms） / `P2_STAR_TIMEOUT`（> 5000ms）；
  2. `PENDING_EXCESS`（`NRC 0x78` 次数过多或未闭合）；
  3. `RX_DROPPED_IN_STACK`（`CANIF_RX`/`IPCT_RX` 收到但未到达 `DCM_RX`）；
  4. `CHANNEL_MUTEX_CONFLICT`（DoIP/DoCAN 互斥拒绝 `0x21` 或挂起）；
  5. `UNEXPECTED_S3_FALLBACK`（非请求触发的 S3 超时回退默认会话）；
  6. `LOG_RING_DROP`（RingBuffer 溢出或 DLT `MCNT` 跳号）。
* **输出产物**：
  * `trace.perfetto.json`（直接拖入 `ui.perfetto.dev` 查看全链路泳道与耗时）
  * `report.html` + `transactions.csv`（事务明细、NRC 统计、异常标红）
  * `extracted.dlt`（从方案 A 日志还原的标准 `.dlt` 文件，配合 `j02_diag_trace.xml` 直接导入 `dlt-viewer`）

---

## 五、 实施阶段规划

* **Phase 1（已完成原型）**：定稿设计文档、`diag_trace_schema.yaml`、`gen_schema.py`（生成 C 头文件/Fibex/JSON）及 `analyze.py`（KV + DLT 双解析 + Perfetto + HTML + `.dlt` 导出）。
* **Phase 2（J02 MCU 最小接入）**：将生成的 `DiagTrace_Events.h` 与 `DiagTrace.c` 接入 J02 非生成区（`CanIf_Integn.c` + `DcmAppl_*` + `ov_dia_notification.cpp`），台架实测 `10 01 → 50 01` 并经 `collect_j6b.py` 拉日志解析。
* **Phase 3（全链路与自动化联动）**：补齐 `CanTp`/`PduR`/`DoIP-IPC` 埋点、ARXML 自动提取 PDU 映射表，并与 `DiagnosticTester` 的 `trace.blf` 做时间对齐。

---

## 九、最终落地修订记录（2026-12-09 交付版）

在真机开发与评审过程中完成以下架构增强，已全部合入 PR [#757](https://bitbucket.imotion.ai:7990/projects/MCU/repos/mcu_app_j6_v2/pull-requests/757)（`feature/C097FAWVW-91-j02-diag-trace-logging` → `develop`）：

1. **事件体系扩展至 24 个标准事件**（全部严格 4 字节 DLT `APID`/`CTID`）：
   - 通信与诊断链路（15 个）：`SYS/DROP`、`CANIF/(RX|TXCF|BUSO)`、`CANTP/(RX|TXCF|ERR)`、`PDUR/(RX|TX)`、`DCM/(RX|TXCF|PEND|FSM)`、`IPCT/(RX|MUTX)`
   - DIA 业务模块（4 个）：`DIA/SEC`（0x27）、`DIA/RID`（0x31 预条件）、`DIA/OTA`（刷写控制）、`DIA/CAL`（标定全生命周期 + 单相机失败码）
   - EVM 故障模块（2 个）：`EVM/EC`（EnableCondition 变化）、`EVM/DTC`（DTC 状态跃迁）
   - IPC 通信模块（3 个）：`IPC/ERR`（打开/发送/长度/FIFO 满/看门狗强恢/非预期收包）、`IPC/RX`、`IPC/TX`（仅事件驱动诊断/OTA/UDS/控制通道，跳过高频传感器周期通道）
2. **数据载荷与防丢包增强**：
   - `CANIF_RX`、`PDUR_TX`、`DCM_RX`、`IPC_RX`、`IPC_TX` 升级为 `bytes64`（`DIAG_TRACE_MAX_PAYLOAD_LEN = 72u`），KV 按 `min(len, 64)` 实际长度输出无尾零，单行仍严格 ≤ 256B（DLT 超 96B 自动分片 `[DLT:i/n]`）。
   - 全局关中断递增 Running Counter（`[#seq]`），KV 与 DLT `MCNT` 同源，`SYS_DROP` 同步原子递增；`analyze.py` 自动检测跳号并告警 `LOG_SEQ_GAP`。
3. **三文件全自动代码生成与工具落库**：
   - 随车工具落库至 `mcu_app_j6_v2/tools/trace/`（同步本地 `tools/DiagLogAnalyzer/`），`gen_schema.py --sync` 一键生成并拷贝 `DiagTrace_Events.h`、`DiagTrace.h`、`DiagTrace.c` 及 Fibex XML / JSON 字典，并校验 `os_cfg_core0.c`（可选 `--wire-os` 自动挂载）。
   - `analyze.py` 支持递归扫描 `/log/mcu/` 及 `archive/` 子目录（含 `.gz`），按文件独立输出各自报告目录与总览 `index.html`，自动识别 `PDUR/TX` 中 `7F<SID>78` 消除 P2* 误报，并在 HTML 中新增 DIA/EVM/IPC 业务事件表。
4. **旧日志清理与 ETAS Patch 规范**：
   - 彻底清除 `Dcm_DocanLogHexData` 及 DIA/EVM/IPC/Cdd 旧打印；
   - 8 个 ETAS `BswRta` 埋点文件全部按 `autosar-code-generation.md` 包裹 `/* <J02PATCH P{id}> */ ... /* </J02PATCH P{id}> */`（共 22 处）。
5. **实机验证闭环**：
   - GHS 全量编译 0 错误；全量 DCM 压测 **144/144 PASS (100.0%)**；冒烟 **6/6 PASS**；1 分钟采集与两级 `/log/mcu/` + `archive/` 目录实机拉取解析 **0 丢包、0 异常、0 告警**。
