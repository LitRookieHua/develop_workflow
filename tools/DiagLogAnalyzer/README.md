# J02 Diagnostic Trace & Log Analyzer (`veh_j02/tools/trace`)

本目录存放 J02 R 核全链路诊断追踪系统（`DiagTrace`）的 **Schema 单一真源、代码生成器、离线日志解析/趋势分析工具** 与 **AUTOSAR DLT Non-Verbose Fibex 描述文件**。

---

## 1. 目录结构

```text
tools/trace/
├── README.md                        # 本说明文档
├── schema/
│   └── diag_trace_schema.yaml       # 单一真源：24 个结构化事件与枚举定义
├── gen_schema.py                    # 从 YAML 一键生成 C 头文件 / Fibex XML / JSON 字典
├── analyze.py                       # 离线日志解析与事务关联工具（支持 KV / [DLT] / .dlt）
├── test_e2e.py                      # 三格式一致校验端到端自测脚本
└── generated/
    ├── DiagTrace_Events.h           # 自动生成：事件 ID、结构体与 DLT 元数据表
    ├── DiagTrace.h                  # 自动生成：配置宏与 DiagTrace_Log* 接口声明
    ├── DiagTrace.c                  # 自动生成：无锁 RingBuffer、KV/DLT 编码与全事件实现
    ├── j02_diag_trace.xml           # 自动生成：标准 AUTOSAR DLT Non-Verbose Fibex
    └── diag_trace_schema.json       # 自动生成：analyze.py 运行时事件字典
```

---

## 2. 支持的日志格式与核心能力

MCU 侧通过 `DiagTrace.c` 经 `LogSyncAcoreOnly` 输出至 A 核 `/log/mcu/message`（单行严格 ≤ 256B），支持两种可切换格式：

1. **规范化 KV 文本（默认）**：
   - 格式：`[#<seq>][<ts_us>][<MOD>][<EVT>] key=val ...`
   - 含全局原子递增 Running Counter（`#seq`），可立即发现 MCU RingBuffer 或 A 核持久化链路丢行；
   - 数据字段最大支持 **64 字节**并按 `min(len, 64)` 实际长度输出（无冗余尾零）。
2. **标准 AUTOSAR DLT v1 Non-Verbose（Plan A）**：
   - 格式：`[DLT] <HEX>`（超 96B 自动分片为 `[DLT:i/n] <HEX>`）；
   - `analyze.py` 可自动重组分片并导出标准 `.dlt` 文件，配合 `generated/j02_diag_trace.xml` 直接导入 **DLT Viewer** 解析。

### 覆盖模块（24 个结构化事件）

| 模块 | APID | 事件（CTID） | 说明 |
| :--- | :--- | :--- | :--- |
| **SYS** | `SYS ` | `DROP` | RingBuffer 溢出丢包统计 |
| **CANIF** | `CANI` | `RX`, `TXCF`, `BUSO` | 诊断 CAN 帧收发与 BusOff |
| **CANTP** | `CANT` | `RX`, `TXCF`, `ERR` | ISO-TP SF/FF/RxEnd 与超时/流控异常 |
| **PDUR** | `PDUR` | `RX`, `TX` | PduR 诊断路由（含响应总长与前 64B 数据） |
| **DCM** | `DCM ` | `RX`, `TXCF`, `PEND`, `FSM` | UDS 服务请求/确认/NRC78/会话与安全状态跃迁 |
| **IPCT** | `IPCT` | `RX`, `MUTX` | DoIP/IPC Cat1 ISR 入队与通道互斥仲裁 |
| **DIA** | `DIA ` | `SEC`, `RID`, `OTA`, `CAL` | 0x27 安全访问、0x31 例程、OTA 控制、标定全生命周期 |
| **EVM** | `EVM ` | `EC`, `DTC` | DEM 使能条件跃迁、DTC 状态变化回调 |
| **IPC** | `IPC ` | `ERR`, `RX`, `TX` | IPC 异常告警与诊断/OTA/UDS/控制通道收发数据 |

---

## 3. 快速使用

### 3.1 环境依赖

- Python 3.8+
- 生成 Schema 需安装 `pyyaml`（`pip install pyyaml`）；仅运行 `analyze.py` 无需任何第三方库（纯标准库）。

### 3.2 解析 A 核 `/log/mcu/` 整目录、轮转归档或单文件

```bash
# 方式 1：直接传入整个 /log/mcu/ 目录（按文件分别生成独立报告 ./report_out/<文件名>/，并生成总览 index.html，不合并日志）
python3 analyze.py /path/to/log_mcu_dir/ -o ./report_out

# 方式 2：传入单个或多个日志文件（支持 KV / [DLT] / .dlt / .gz）
python3 analyze.py /path/to/message -o ./report_out
```

输出产物（位于 `./report_out/`）：
- `report.html`：交互式诊断事务与异常报告（含 P2/P2* 超时、NRC、丢包 `LOG_SEQ_GAP` / `LOG_RING_DROP`、S3 回退、IPC 异常汇总）
- `transactions.csv`：每笔 UDS 事务明细表（信道、SID、状态、NRC、Pending 次数、总耗时与各层分段耗时、请求/响应数据）
- `trace.perfetto.json`：可在 [ui.perfetto.dev](https://ui.perfetto.dev) 或 `chrome://tracing` 打开的微秒级全链路时序甘特图
- `extracted.dlt`：（当输入包含 `[DLT]` 行时自动生成）标准二进制 DLT 日志，可配合 `generated/j02_diag_trace.xml` 导入 DLT Viewer

### 3.3 修改事件定义并一键同步至 MCU

1. 编辑 `schema/diag_trace_schema.yaml`；
2. 一键重新生成 5 份产物、自动同步 `DiagTrace_Events.h` / `DiagTrace.h` / `DiagTrace.c` 到 MCU 目录，并校验 OS 10ms 调度挂载与单元测试：
   ```bash
   python3 gen_schema.py --sync && python3 tests/test_diag_trace.py
   ```
3. 首次接入新车型时，可通过 `--inc-dir` / `--src-dir` / `--os-cfg` 指定目标路径，并附加 `--wire-os` 自动在 `os_cfg_core0.c` 的 10ms Runnable 中插入 `DiagTrace_MainFunction_10ms()`：
   ```bash
   python3 gen_schema.py --sync --wire-os --inc-dir <inc> --src-dir <src> --os-cfg <os_cfg_core0.c>
   ```

---

## 4. 如何在业务代码中添加 Log

### 4.1 调用已有事件（推荐优先复用）

在需要打点的 `.c` / `.cpp` 文件顶部引入头文件（内部已含 `extern "C"`，C/C++ 通用）：

```c
#include "DiagTrace.h"
```

在目标位置直接调用对应 `DiagTrace_Log*` 接口即可（**Cat1 ISR / Cat2 ISR / Task 均安全**，入队耗时 < 2 µs，由 `DiagTrace_MainFunction_10ms()` 统一按微秒时序刷出）：

```c
/* 1. DIA 安全访问 / 标定 / OTA */
DiagTrace_LogDiaSec(0x03u, DIAG_TRACE_DIA_SEC_OP_KEY_OK, 0u, 0u);
DiagTrace_LogDiaCal((uint8)g_caliType, DIAG_TRACE_DIA_CAL_STAGE_FAIL, g_caliProgress, 0xFFu, failCode);
DiagTrace_LogDiaOta(DIAG_TRACE_DIA_OTA_CMD_PRECOND, (uint8)status, 0u);

/* 2. EVM 使能条件变化 / DTC 状态跃迁 */
DiagTrace_LogEvmEc(prevMask, curMask);
DiagTrace_LogEvmDtc((uint32)DTC, (uint8)DTCStatusOld, (uint8)DTCStatusNew);

/* 3. IPC 收发数据（自动按 min(len, 64) 打印实际长度）与异常告警 */
DiagTrace_LogIpcDataRx(instance, channel, (uint16)size, (const uint8 *)buf);
DiagTrace_LogIpcDataTx(instance, channel, (uint16)wireLen, buf);
DiagTrace_LogIpcErr(instance, channel, DIAG_TRACE_IPC_ERR_TYPE_SEND_FAIL, (uint8)retVal, (uint16)size);
```

### 4.2 新增一个自定义事件

若现有 24 个事件无法覆盖新场景，按以下 4 步扩展：

1. **定义事件**：在 `schema/diag_trace_schema.yaml` 中追加事件（`apid`/`ctid` 严格 4 字节，单事件载荷 ≤ 72B）；
2. **补充 API**：在 `gen_schema.py` 的 `generate_diag_trace_h()` 与 `generate_diag_trace_c()` 中增加对应 `DiagTrace_LogXxx(...)` 声明与入队实现（KV 格式化与枚举字符串表会自动生成，无需手写）；
3. **生成并同步**：执行 `python3 gen_schema.py --sync && python3 tests/test_diag_trace.py`；
4. **业务调用**：在目标 `.c/.cpp` 中 `#include "DiagTrace.h"` 并调用新接口。

### 4.3 埋点规范与红线

- **禁止高频周期刷屏**：严禁在 10ms/20ms 周期任务或高频传感器 IPC 回调中无条件打点；仅在**状态跃迁、事件触发、终态或首次失败边沿**时打点。
- **数据长度与 256B 约束**：`bytes64` 字段最多保存前 64 字节并按 `min(len, 64)` 输出，保证单行严格 ≤ 256B（DLT 超 96B 自动分片为 `[DLT:i/n]`）。
- **统一入口**：诊断/DIA/EVM/IPC 模块统一走 `DiagTrace_Log*`，禁止再直接 `#include "Log.h"` 或在中断中调用 `LogSync` / `LogSyncAcoreOnly`。
- **运行时开关**：可通过全局变量 `g_DiagTraceCtrl`（`fmt` / `level` / `modMask` / `suppress3E80`）动态切换 KV / DLT / OFF 或按模块过滤。

