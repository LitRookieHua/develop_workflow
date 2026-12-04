---
name: diagnostic-test-report
description: UDS 诊断测试报告全流程工作流（3 阶段同目录落盘）：阶段 1 解析诊断问卷生成待测项目清单（01_test_items.yaml/.md）→ 阶段 2 根据项目清单生成可执行测试用例（02_testcases.yaml）→ 阶段 3 调用 tools/DiagnosticTester 执行测试并输出 HTML + Excel + Markdown 三格式诊断测试报告及原始日志（run.log/result.csv/trace.blf）。当用户提到 诊断测试报告、生成测试报告、跑诊断报告、针对诊断问卷写测试报告、诊断回归报告 时使用，即使用户只提到其中某一个阶段。
---

# 诊断测试报告工作流（Diagnostic Test Report）

本 skill 负责编排并调用 `tools/DiagnosticTester/DiagnosticTester.py report` 完成 UDS 诊断测试报告的**三阶段生成与执行**。

## 核心约定

1. **所有逻辑与执行脚本归口 `tools/DiagnosticTester/`**：skill 只负责参数确认、分阶段调度、结果审阅与交付汇报，不重写解析/测试/渲染脚本。
2. **三阶段产物全部落在同一个目录 `<report_dir>`**（推荐路径：`tools/DiagnosticTester/reports/<项目名>/<dcm|dem>/`，例如 `tools/DiagnosticTester/reports/j02/dcm/`、`tools/DiagnosticTester/reports/j02/dem/`），且**每次执行自动按时间戳追加在 `runs/` 下，永不覆盖历史报告**（`runs/` 已加入 `.gitignore`，仅留本地不进 git）：
   ```text
   <report_dir>/
   ├── 01_test_items.yaml            # 阶段 1：测试项目清单（可人工编辑 enabled: true/false）
   ├── 01_test_items.md              # 阶段 1：人读版测试项目清单（审阅确认用）
   ├── 02_testcases.yaml             # 阶段 2：可执行测试用例集（可微调）
   └── runs/
       └── <YYYYMMDD_HHMMSS>/        # 阶段 3：每次运行独立目录（历史自动保留不覆盖）
           ├── run.log               # UDS 收发流水日志
           ├── result.csv            # 逐步骤原始结果表
           ├── trace.blf             # CAN 原始报文（CANoe 可回放）
           ├── 03_results.json       # 结构化结果（支持离线重渲染）
           ├── report.html           # 交互式 HTML 报告
           ├── report.xlsx           # 多 Sheet Excel 交付报告
           └── report.md             # Markdown 汇总报告
   ```
3. **CAN 卡优先策略**：按 `tools/DiagnosticTester/README.md`，优先使用创芯卡配置（`configs/<项目>/<项目>_cx.yaml`），不可用时再切周立功卡（`_zlg.yaml`）。

---

## 阶段 0：确定输入（问卷、配置、输出目录）

确认三项输入（缺省时按项目名自动定位）：

| 输入 | 查找位置 | J02 示例 |
| :--- | :--- | :--- |
| 诊断问卷（`.xlsx`） | `tools/autosar_gen/Dcm_AutoGen/UDS_Diagnostic_Questionnaire/<项目>/` | `.../J02/UDS_Diagnostic_Questionnaire_J02.xlsx` |
| 工具配置（`.yaml`） | `tools/DiagnosticTester/configs/<项目>/` | `tools/DiagnosticTester/configs/j02/j02_cx.yaml` |
| 报告目录（`<report_dir>`） | `tools/DiagnosticTester/reports/<项目>/<dcm\|dem>/` | `tools/DiagnosticTester/reports/j02/dcm/` |

---

## 阶段 1：出测试项目清单（`report plan`）

```powershell
python tools/DiagnosticTester/DiagnosticTester.py report plan `
  --questionnaire <问卷.xlsx> `
  --dir <report_dir> `
  --project <项目名>
```

- 产出 `<report_dir>/01_test_items.yaml` 与 `<report_dir>/01_test_items.md`。
- **检查点**：向用户展示模块汇总与默认跳过项（如 600s 错密钥锁、硬件摄像头标定 RID），确认是否需要编辑 `01_test_items.yaml` 增减或启停测试项。

---

## 阶段 2：根据测试项目写对应 Case（`report gen`）

```powershell
python tools/DiagnosticTester/DiagnosticTester.py report gen `
  --dir <report_dir> `
  --config <config.yaml>
```

- 读取 `<report_dir>/01_test_items.yaml`，产出 `<report_dir>/02_testcases.yaml`。
- 覆盖规则：
  - 可写 DID 自动采用**备份原值 → 锁态拒绝 → 对应安全等级解锁 → 写入测试值 → 回读核对 → 恢复原值 → 回读确认**闭环，保护台架数据。
  - `0x11 01/02` ECU 复位与 `0x10 02` 编程会话自动排在末尾，并自带重启等待与通讯恢复确认步骤。
  - `0x28` / `0x85` 均配对恢复（`28 00` / `85 01`）。

---

## 阶段 3：上电 → 跑 Case 出三格式报告 → 下电（`report run` / `report render`）

### 3.1 台架上电（必做）

先确认程控电源串口（KORAD KA3005P 默认 `COM44`，漂移时按 `.claude/references/serial-port-identification.md` 查 `VID:PID=0416:5011`），上电并等待约 4 秒待 ECU 启动：

```powershell
python tools/PowerControl/power_control.py --port COM44 on
Start-Sleep -Seconds 4
```

### 3.2 执行测试并生成三格式报告

```powershell
python tools/DiagnosticTester/DiagnosticTester.py report run `
  --dir <report_dir> `
  --config <config.yaml>
```

- 工具开头自带 ECU 连通性预检（发 `10 01`，不通则秒级中止报错）。
- 可选参数：`--modules 0x10,0x22`（只跑指定服务，其余自动记 `SKIP`）。
- 退出码：`0` 全通过；`1` 有 FAIL 或 TIMEOUT；`2` 配置/文件错误；`3` CAN 驱动/预检/传输异常。
- 如需离线调整或重生成三格式报告（不重连硬件、无需上电）：
  ```powershell
  python tools/DiagnosticTester/DiagnosticTester.py report render --dir <report_dir>
  ```

### 3.3 台架下电（必做）

无论测试全部通过还是有失败/异常，执行结束后统一给台架下电：

```powershell
python tools/PowerControl/power_control.py --port COM44 off
```

## 阶段 3 交付汇报

向用户汇报：
1. 总体汇总（PASS / FAIL / TIMEOUT / SKIP / 通过率 / 耗时）；
2. 若有 FAIL/TIMEOUT 项，列出失败摘要与 NRC 含义；
3. 给出同目录下 `report.html`、`report.xlsx`、`report.md` 及 `trace.blf` 的可点击链接。

---

## 阶段 4：测出问题后自动提报 JIRA Problem 单（指派姚华）

当阶段 3 存在 FAIL / TIMEOUT 项时：
1. **先过滤非缺陷项**：剔除环境/协议限制导致的非问题项（例如 DoCAN 不支持 `0x36/0x37/0x38`、台架未接外设等），其余确认为软件问题项并按根因归类。
2. **创建 JIRA Problem 单并指派给姚华（`Hua.Yao`）**：
   - 认证与字段参数严格按 `.claude/references/token-authentication.md` 与 `.claude/references/jira-operation.md` / `jira-story-params.json` 执行（如 J02 项目为 `C097FAWVW`，`issuetype: {"id": "10902"}`，`assignee: {"name": "Hua.Yao"}`，`reporter: {"name": "Hua.Yao"}`，正文写入 `customfield_12007`）；
   - `summary` 使用英文，正文清晰写明：被测固件版本（`0xF289`）、每类问题的用例编号、请求/期望/实际响应报文、问题现象与根因判断、本地报告路径；
   - 创建完成后向用户汇报 Problem 单号与链接。

---

## DEM 诊断测试报告（基于 Dem Debug Mode：`report dem-plan` / `report dem-run`）

支持从 `Dem_Cfg_*.h` 与 `dtc_map.yaml` 自动生成并执行 9 大 DEM 模块（Debug Mode 门控、19 0A 静态对账、Counter Debounce 边界、全量 DTC 置位/恢复/清除闭环、19 04 快照逐 DID 解码、19 06 扩展数据 Occurrence Counter、11 01 NVM 复位持久性与 Aging、Enable Condition 门控、0x85 门控、FiM/Event 位图 2A1D/2A0D）：

```powershell
# 阶段 1：生成 01_dem_items.yaml/.md
python tools/DiagnosticTester/DiagnosticTester.py report dem-plan `
  --dem-cfg-dir <Dem_Cfg目录> `
  --config <config.yaml> `
  --dir <report_dir> `
  --project <项目名>

# 阶段 3：上电（COM44 on + 4s）-> 执行 DEM 报告（可选 --modules 过滤）-> 下电（COM44 off）
python tools/DiagnosticTester/DiagnosticTester.py report dem-run `
  --dir <report_dir> `
  --config <config.yaml>
# 单模块快速回归示例：--modules dem_snapshot,dem_fim
```

> 安全约定：过/欠压类 DTC 不默认跳过——Debug Mode 下 `31 01 2A81` 事件注入只改 DEM 内部事件状态，不会真的拉低/抬高供电电压，故不会触发业务层电源保护断通（仅真实电压故障才联动）。测试全程在 `2E 2A80 01` 隔离态执行，收尾无论异常均自动 `2E 2A80 00` + `14 FF FF FF` + `10 01` 恢复现场。
