# F1A3 ECU 硬件版本号 versionDID→NVM 写一次 需求与设计说明文档

| 文档基础属性 | 内容说明 | 架构与合规属性 | 内容说明 |
| :--- | :--- | :--- | :--- |
| **功能模块名称** | F1A3 VW ECU Hardware Version Number 写一次策略 | **所属软件层级** | BSW (Diag / Memory Stack) |
| **文档状态** | 🟢 开发中 | **安全与质量要求** | MISRA C:2012 ｜ 零警告 |
| **模块负责人 / 作者** | @Hua.Yao | **关联输入/输出** | 📊 UDS 诊断问卷 F1A3 行 ｜ 📑 C097FAWVWREQ-447 |

> **📝 变更记录**
> * `2026-12-03`｜@Hua.Yao｜V1.0｜F1A3 由纯 NvmDid 改为「versionDID 代码定义 + NVM 首次上电写一次」

> **📋 模板使用说明**(评审前删除本段)
> 本需求为单点小改动（F1A3 一个 DID 的读逻辑 + 一个 NVM 块初值 + version_did 一个值），按模板「小改动」规则精简：保留概述/架构/核心逻辑/详细设计/异常/验证，追溯见附录A。

---

## 一、 概述 (Overview)

### 1.1 功能背景与目标
* **业务背景**：C097FAWVWREQ-447 要求 F1A3（VW ECU Hardware Version Number，ASCII 3B，默认 `H01`，NVM 存储）客户侧只读、仅 iMotion 解锁允许 0x2E 写（知行工厂后门，防丢失时写入）。硬件版本号需放入 versionDID（代码定义），并采用「首次上电写入 NVM 一次，之后一直读 NVM，软件再更新不再覆盖」的策略。
* **核心目标**：
  1. 版本号值在代码中定义（version_did），便于随软件版本统一管理；
  2. NVM 仅在「尚未写入」（全 0x00）时写入一次 versionDID 值；
  3. 写入后（NVM 非全 0）任何软件更新、重新上电都不再覆盖，保证硬件版本号跨软件升级保持稳定；
  4. 工厂后门（0x2E，iMotion 解锁）允许随时重写，用于值丢失/纠错时补写。
* **设计原则**：值定义与存储解耦（versionDID 定义值、NVM 持久化）；写一次以「全 0」为唯一触发条件，幂等。

### 1.2 适用范围 (Scope)
* **适用控制器/平台**：J02（一汽 FAWVW C097，mcu_app_j6_v2，`cpj_fawvw/veh_j02`）。
* **涉及仓库**：`version_did`（值定义）、`mcu_app_j6_v2`（dia_cfg 读逻辑 + pdm_cfg NVM 初值）、`develop_workflow` tools（`gen_did_code.py` 生成器配套）。
* **修改分支**：`develop` + `release/FAWVW/J02_C097/DV`。
* **范围边界**：不改 F1A3 的会话/安全矩阵、0x2E 写门控（沿用 C097FAWVW-24 生成的 lookup table）；不改其它 DID。

### 1.3 术语与缩略语
| 缩略语/术语 | 全称 | 本文中含义 |
| :--- | :--- | :--- |
| versionDID | Version DID | version_did 仓库由 JSON + 模板在编译期生成的常量数组（`g_DidData_XXXX_au8`） |
| NvmDid | NVM-stored DID | 读/写直通 NVM 块的 DID 类型 |
| 全0 / 未写入 | — | NVM 块 3 字节全为 `0x00`，表示尚未写入过硬件版本号 |
| 写一次 | write-once | 仅在 NVM 全 0 时写入 versionDID 值，写入后不再覆盖 |

### 1.4 参考文档
| 编号 | 文档名称/链接 | 版本 | 关联内容 |
| :--- | :--- | :--- | :--- |
| R1 | C097FAWVWREQ-447 | — | 需求来源（F1A3 属性、写策略） |
| R2 | C097FAWVW-24 / [设计文档](2026-11-12-C097FAWVW-24-j02-change-did-function-design.md) | — | 原实现：F1A3 纯 NvmDid + Z013 |
| R3 | C097FAWVW-84 | — | 本 Story |
| R4 | `components/idia/src/0x22`、`components/idia/inc/idia/idia_dcm_helper.hpp` | — | C097FAWVW-24 引用的 idia 读写语义 |

### 1.5 设计约束与假设
* **技术约束**：Dcm/NvM/dia_cfg 生成代码由问卷 + NVM 表驱动；Dcm_AutoGen/Nvm_AutoGen 内部的 ISOLAR BSW 全量再生成代价高（ADR-3，C097FAWVW-24 先例）。因此本单采用**最小改动**：手改生成物 + 同步更新源头表 + 同步更新生成器，避免触发 ISOLAR 全量 BSW 再生成。
* **外部假设**：version_did 的 `g_DidData_F1A3_au8` 与 dia_cfg 读处理器同时链接进 mcu_app_j6_v2 固件包（已具备，`version_did.hpp` 已 include）。
* **假设验证**：编译通过 + DiagnosticTester 实测（见 §六）。

---

## 二、 架构设计与模块间交互

### 2.1 生成链与依赖
```
version_did: modules/FAWVW/J02_C097.json (ZX_DID_F1A3="H01")
  + templates/version_did.cpp.in (g_DidData_F1A3_au8)
  ──CMake configure_file（构建期）──▶ generated/version_did.cpp|hpp（构建产物，不入库）
        │
        ▼
mcu_app_j6_v2:
  dia_cfg 0x22 F1A3 读处理器 ──全0检测──▶ versionDID 值 ──写──▶ NVM 块 Z013
  pdm_cfg Pdm_Z013_EcuHwVersionNumber_Ram 初值 = 0x00×3
```

### 2.2 调用链
`Dcm 0x22 ReadDataByIdentifier` ➡️ `gType_ov_dia_DID_ReadHandler_0xF1A3` ➡️ `idia::idiaIdBasedReadWrite(Z013, READ)` ➡️ 全 0？→ `idiaIdBasedReadWrite(Z013, WRITE, g_DidData_F1A3_au8)` ➡️ 拷贝 3B 回响应。
`Dcm 0x2E WriteDataByIdentifier`（iMotion 解锁）➡️ `gType_ov_dia_DID_WriteHandler_0xF1A3` ➡️ `idiaIdBasedReadWrite(Z013, WRITE)`（沿用，允许随时重写）。

### 2.3 并发与调度上下文
| 接口 / 共享资源 | 执行上下文 | 临界区保护 | 备注 |
| :--- | :--- | :--- | :--- |
| F1A3 读/写处理器 | Dcm 任务上下文（同步） | NVM 读写走 iPdm pending 轮询（既有机制），不新增锁 | 读处理器内触发的一次性写与 0x2E 写互斥由 Dcm 单请求串行保证 |

---

## 三、 核心逻辑与参数规则

### 3.1 F1A3 读逻辑（写一次）
```
gType_ov_dia_DID_ReadHandler_0xF1A3:
  读 Z013 到 l_data[3]
  resp = idiaIdBasedReadWrite(Z013, READ, l_data, 3)
    PENDING          -> return E_DID_BUSY
    != POSITIVE      -> return E_DID_NVMERROR
  全 0 判定（3 字节全 0x00）:
    是（未写入）: memcpy(l_data, g_DidData_F1A3_au8, 3)
                  idiaIdBasedReadWrite(Z013, WRITE, l_data, 3)   // 值来自 versionDID，幂等
    否（已写入）: 保持 NVM 值，不写
  memcpy(响应buffer, l_data, 3); return E_DID_OK
```

### 3.2 关键参数
| 参数 | 名称 | 取值 | 说明 |
| :--- | :--- | :--- | :--- |
| DID | F1A3 | 3B ASCII | 读全 3B |
| versionDID 值 | `ZX_DID_F1A3` | `"H01"` | 需求默认值；左对齐不足补 0x20 由其它版本 DID 规则约束，本 DID 恰 3B |
| NVM 块 | `Pdm_Z013_EcuHwVersionNumber` | 3B | Z013，`iPdm_ReadWriteImmediately` |
| NVM 初值 | Init Value | `ALL-00` | 由 `48 30 31` 改为全 0x00 |
| 「未写入」判定 | — | 全 0x00 | 3 字节全 0 |
| 0x2E 门控 | — | iMotion 解锁 | 沿用 C097FAWVW-24 lookup table，未改动 |

### 3.3 状态语义
| NVM 内容 | 含义 | 读返回 | 是否写 NVM |
| :--- | :--- | :--- | :--- |
| 全 0x00 | 从未写入（首次上电） | versionDID 值（H01） | 写一次 versionDID |
| 非全 0 | 已写入（可能被 2E 工厂改写） | NVM 现有值 | 不写（软件更新也不写） |

---

## 四、 详细设计

### 4.1 修改点清单
| 文件/仓库 | 方式 | 内容 |
| :--- | :--- | :--- |
| `version_did/modules/FAWVW/J02_C097.json` | 手改 | 新增 `"ZX_DID_F1A3": "H01"` |
| `version_did/templates/version_did.cpp.in` | 手改 | 新增 `g_DidData_F1A3_au8[APP_INFO_LEN] = { "ZX_DID_F1A3" }` |
| `version_did/templates/version_did.hpp.in` | 手改 | 新增 `extern const uint8_t g_DidData_F1A3_au8[APP_INFO_LEN];` |
| `mcu_app_j6_v2/dia_cfg/src/0x22/...read_data_by_identifier_handler.cpp` | 手改 + `<J02PATCH P8>` | F1A3 读处理器改为 §3.1 写一次逻辑 |
| `mcu_app_j6_v2/pdm_cfg/src/pdm_cfg_BswAdapter.c` | 手改 + `<J02PATCH P1>` | Z013 RAM 初值 `0x48,0x30,0x31` → `0x00,0x00,0x00` |
| `mcu_app_j6_v2/pdm_cfg/Pdm_Script/J02_NVM_List.xlsx` | 手改 | Z013 Init Value `48 30 31` → `ALL-00`；History 增 V1.10 |
| `develop_workflow/tools/autosar_gen/Dcm_AutoGen/Dcm_AutoGen_User/gen_did_code.py` | 手改 | 增加 `NVM_WRITE_ONCE_VERSION_DID={0xF1A3:"F1A3"}` 与 `_read_handler_nvm_writeonce` 模板，NvmDid 命中时生成写一次读处理器 |
| F1A3 0x2E 写处理器 | 不动 | 保持直写 Z013（工厂后门，允许重写） |

> 生成物与生成器一致性：手改的 dia_cfg/pdm_cfg 生成物与源头表（问卷/NVM 表）+ 生成器保持等价；下次 Dcm/Nvm 再生成可复现（前提：10.0.13.10 的 `gen_did_code.py`、`J02_NVM_List.xlsx` 同步更新）。

### 4.2 F1A3 读处理器伪代码（落地形态）
```cpp
/* <J02PATCH P8> C097FAWVWREQ-447: F1A3 versionDID 首次写 NVM 一次, 全0才写 */
idia::EDidResult gType_ov_dia_DID_ReadHandler_0xF1A3(zos::uint16_t f_index_u16, zos::uint8_t * const f_readDataBuffer_u8_p)
{
    zos::uint8_t l_data_au8[DID_LENGTH_0xF1A3] = {0u};
    zos::uint8_t l_notWritten_u8 = 1u;
    Dcm_NegativeResponseCodeType l_respCode = idia::idiaIdBasedReadWrite(
        NvMConf_NvMBlockDescriptor_SWC_NVM_ID_Z013_EcuHwVersionNumber,
        idia::E_DIA_READ_REQUEST, l_data_au8,
        NVM_CFG_NV_BLOCK_LENGTH_NVM_PDM_Z013_EcuHwVersionNumber);
    if (l_respCode == idia::E_RESPONSE_PENDING) { return idia::E_DID_BUSY; }
    if (l_respCode != idia::E_POSITIVE_RESPONSE) { return idia::E_DID_NVMERROR; }
    for (zos::uint8_t i = 0u; i < DID_LENGTH_0xF1A3; ++i) {
        if (l_data_au8[i] != 0u) { l_notWritten_u8 = 0u; break; }
    }
    if (l_notWritten_u8 != 0u) {
        (void)memcpy(l_data_au8, g_DidData_F1A3_au8, DID_LENGTH_0xF1A3);
        (void)idia::idiaIdBasedReadWrite(
            NvMConf_NvMBlockDescriptor_SWC_NVM_ID_Z013_EcuHwVersionNumber,
            idia::E_DIA_WRITE_REQUEST, l_data_au8,
            NVM_CFG_NV_BLOCK_LENGTH_NVM_PDM_Z013_EcuHwVersionNumber);
    }
    (void)memcpy(f_readDataBuffer_u8_p, l_data_au8, DID_LENGTH_0xF1A3);
    return idia::E_DID_OK;
}
/* </J02PATCH P8> */
```

### 4.3 内部数据结构
无新增结构。使用既有 `g_DidData_F1A3_au8[APP_INFO_LEN]`（0x24B，值 "H01\0..."）与 Z013 RAM 块（3B）。`APP_INFO_LEN` 从 version_did.hpp 取得，DID 只拷 3B，长度安全。

---

## 五、 异常处理与容错
| 场景 | 防御策略 |
| :--- | :--- |
| NVM 读 pending | 返回 `E_DID_BUSY`（0x78），Dcm 重试，符合 P2 时序 |
| NVM 读失败 | 返回 `E_DID_NVMERROR`，不写 NVM，避免误判全 0 后乱写 |
| 首次写 NVM 失败 | 不阻断本次读（返回 versionDID 值）；下次读仍全 0 会幂等重试 |
| 值丢失（NVM 被擦除） | 全 0 → 读时自动补写 versionDID；工厂亦可用 0x2E 后门补写 |
| 软件升级保留 NVM | NVM 非全 0 → 不写，硬件版本号保持不变（核心需求） |

---

## 六、 验证、测试与集成要求

### 6.1 验证方案（DiagnosticTester + 刷写）
1. 编译：12.42 SSH 编译 mcu_app_j6_v2（J6 参数按 build.md），零错误。
2. 刷写：J6 自动刷写工具，冷启动后验证。
3. 用例（`tools/DiagnosticTester/testcase/<j02 新用例>`）：
   - TC1 首次上电（NVM 全 0）读 F1A3 → 返回 `62F1A3 483031`（"H01"），即读时补写。
   - TC2 断电重启再读 → 仍 `H01`（读 NVM，值稳定）。
   - TC3 iMotion 解锁 0x2E 写 F1A3 测试值 → 回读一致；断电重启 → 保持写入值（不被 versionDID 覆盖）。
   - TC4 未解锁 0x2E 写 → NRC 0x33（门控沿用）。
   - TC5 重新刷软件（保留 NVM）→ 读 F1A3 仍为 TC3 写入值（软件更新不覆盖）。
   - TC6（可选，NVM 擦除）→ 读 F1A3 回到 `H01`（自动补写）。
4. 用户台架手动验证（阶段 4 停下等确认）。

### 6.2 验收标准
- [ ] 编译零错误、零新增警告；
- [ ] TC1~TC5 PASS（A/B：改前直接读 NVM 初值 H01；改后全 0 自动补写且跨重启/升级保持）；
- [ ] 用户台架手动验证通过。

---

## 附录A：需求追溯矩阵
| 需求编号 | 需求摘要 | 设计章节 | 验证用例 |
| :--- | :--- | :--- | :--- |
| C097FAWVWREQ-447 | F1A3 放 versionDID，首次上电写 NVM 一次，更新软件不覆盖；NVM 初值全 0 | §3.1 / §4.1 / §4.2 | §6.1 TC1~TC5 |

## 附录B：设计决策记录 (ADR)
| # | 决策 | 备选方案 | 选择理由 |
| :--- | :--- | :--- | :--- |
| 1 | 值源用 version_did（代码定义） | 仅 NVM 表初值 / HW_Version ADC 检测 | 需求明确「放入 versionDID」；HW_Version 是板型 ADC 检测，非本 DID 字符串 |
| 2 | 全 0x00 作为「未写入」哨兵 | 全 0xFF（F190 先例）/ 独立有效位块 | 用户明确 NVM 初值改全 0；全 0 与 CheckSNStatus「SN_NotWritten」判定一致，勿增块 |
| 3 | 0x2E 工厂后门允许随时重写 | 2E 也写一次（仅全 0 可写） | 用户确认「允许随时重写」，保工厂恢复/纠错能力 |
| 4 | 写一次逻辑放 dia_cfg 读处理器（DIA） | 上电初始化 runnable 写 | 用户指定放 DIA 随包；改动局限、可测试，免增启动 hook |
| 5 | 最小改动+同步生成器，不跑全量 ISOLAR BSW 再生成 | 完整 Dcm/Nvm_AutoGen 再生成 | 避免 ADR-3 先例中的 57 文件手改被覆盖与连带改动；手改物与源头表/生成器保持一致可复现 |

## 附录C：开放问题
| # | 问题描述 | 影响 | 责任方 | 跟踪截止时间 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | versionDID 值 `H01` 是否为最终量产硬件版本（后续批次是否变更） | 若变更，因 NVM 已写不会自动更新，需工厂 2E 或擦 NVM | 需求方 | 随需求确认 |
