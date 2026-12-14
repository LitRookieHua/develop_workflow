# v2xsea systeminfo/OTA F187 改读 NVM 需求与设计说明文档

| 项 | 内容 |
| --- | --- |
| 工单 | D3ACYI-2486（v2xsea 同步项，v2xeu 主体已交付：PR 660/661） |
| 项目/变体 | iCAR V2X SEA（Chery D058，TDA4）/ 东南亚，`cpj_chery/veh_v2xsea` |
| 日期 | 2026-12-14 |
| 分支 | develop + release/Chery/V2XSEA_D058/V710 |
| 状态 | 已交付（PR 776 develop / PR 777 V710 均已合并，2026-12-14） |

## 一、概述

### 1.1 功能背景与目标

D3ACYI-2486 在 v2xeu 已把 F187（Vehicle Manufacturer Spare Part Number）的两条对 A 核输出路径统一为 NVM 读法（参考 0x22 handler `gType_ov_dia_DID_ReadHandler_0xF187`，NVM 块 `NVM_PDM_VehicleManufacturerSparePartNumber`）。本单为同需求的 v2xsea 同步移植，使 v2xsea 的 OTA 路径与 systeminfo 路径 F187 输出同样与 NVM 单一数据源一致，消除与 0x22 诊断读的不一致。

v2xsea 现状与 v2xeu 的差异（移植范围据此收窄）：

| 路径 | v2xeu 当时现状 | v2xsea 现状 | 本次动作 |
| --- | --- | --- | --- |
| OTA `udsReadManufacturerSparePartNumber` | 按变体索引静态数组 `g_DidData_F187_au8_v2xeu` | 直接用静态数组 `g_DidData_F187_au8`（无变体索引），恒返回 OK | 改 NVM 读，失败返回 NOT_OK（对齐 v2xeu 终态） |
| systeminfo `deliverMcuSystemInfo` F187 段 | 按变体索引静态数组 | **已经是 NVM 读法**（带编译期长度守卫） | **不动**（曾按 v2xeu 终态删守卫，PR 777 OCR 评审指出守卫在 v2xsea 结构下不可省，已恢复，见 ADR-4） |
| 0x22 handler | NVM 读法（不动） | NVM 读法（不动） | 不动 |

`g_DidData_F187_au8` 声明在共享头 `cpj_chery/dia_cfg/inc/ov_dia/app_info_cfg.h`（version_did 生成物，同头还有 F188/F189 等在用），OTA 路径是 v2xsea 内**唯一消费方**，改后数组自然失去 v2xsea 消费方，头文件声明保留。

### 1.2 适用范围

- 仓库：仅 `mcu_app_tda4`（cpj_chery/veh_v2xsea）
- 分支：develop + `release/Chery/V2XSEA_D058/V710`（V710 经 cherry-pick）
- 不含：0x22 读 handler（已是 NVM 读法）、version_did 仓库（静态数组仍保留）、相邻 F18B/F18C/F190 段的同类编译期守卫（v2xeu 未动，保持一致）

### 1.3 参考文档

| 编号 | 文档/单号 | 关联内容 |
| --- | --- | --- |
| R1 | [[V2xeu change systeminfo and ota F187 value]] / [v2xeu 设计文档](2026-11-13-D3ACYI-2486-v2xeu-systeminfo-ota-f187-nvm-design.md) | 本次同步的来源实现（PR 660/661 终态） |
| R2 | 0x22 handler `gType_ov_dia_DID_ReadHandler_0xF187`（v2xsea `dia_cfg/src/0x22/...:558`） | 目标读法参考实现（本仓库已存在） |

### 1.4 约束与假设

- NVM 块长度 16 字节（`NVM_CFG_NV_BLOCK_LENGTH_NVM_PDM_VehicleManufacturerSparePartNumber`），与 `VEHICLE_MANUFACTURER_SPARE_PART_NUMBER_LENGTH (16u)`、A 核字段 `MCU_INFO_DID_LENGTH_0xF187` 一致
- `uds_command_manager_cfg.cpp` 已在别处使用 `NvMConf_NvMBlockDescriptor_*`、`Dcm_NegativeResponseCodeType`、`idia::idiaIdBasedReadWrite`，无新增 include
- 假设 `idiaIdBasedReadWrite` 在两处调用上下文可安全调用——同函数既有 NVM 读法（uds 文件 308-458 行 NVM_PDM_FingerPrint/PublicKey 等、deliverMcuSystemInfo F18B/F18C/F190 段）已验证该模式

## 二、架构设计与数据流

```
NVM_PDM_VehicleManufacturerSparePartNumber (16B, NVM)
        │ idia::idiaIdBasedReadWrite(E_DIA_READ_REQUEST)
        ├─ gType_ov_dia_DID_ReadHandler_0xF187  （0x22 诊断读，不动，参考实现）
        ├─ udsReadManufacturerSparePartNumber   （OTA 路径，本次改：静态数组→NVM，失败 NOT_OK）
        │     └─ CReceiverManager.m_deliverData_au8 → IPC → OTA/下载管理
        └─ deliverMcuSystemInfo F187 段          （systeminfo，本次仅删编译期守卫）
              └─ CMCUSystemInfoOutput.m_vehicleManufacturerEcuPartNumber → IPC → A 核
```

修改点（净改动 1 文件，`cpj_chery/veh_v2xsea/dia_cfg/src/`；ov_diaRunnable.cpp 曾改守卫后按评审恢复，最终与基线一致）：

| 文件 | 函数 | 改动 |
| --- | --- | --- |
| `download_manager_cfg/uds_command_manager_cfg.cpp` | `udsReadManufacturerSparePartNumber()` | 删静态数组 `g_DidData_F187_au8` 读法，改 `idiaIdBasedReadWrite(NvMConf_NvMBlockDescriptor_NVM_PDM_VehicleManufacturerSparePartNumber, ...)` 读 16B，读成功填 m_deliverData 返回 OK，失败返回 NOT_OK（实现同 v2xeu 5dc2ce72 终态） |
| `ov_diaRunnable.cpp` | `deliverMcuSystemInfo()` F187 段 | 无净改动（评审后保持基线的守卫 + NVM 读法，见 ADR-4） |

并发上下文：两处均在既有 ov_dia/uds 命令任务上下文同步执行，不引入新临界区（与 v2xeu 相同）。

## 三、异常处理与容错

- NVM 读失败：OTA 路径返回 `RESPONSE_STATUS_NOT_OK`（原恒 OK）；systeminfo 路径保持 `m_vehicleManufacturerEcuPartNumber` 为 memset 默认值——均与 v2xeu 终态一致
- v2xeu 评审已确认的口径：守卫为编译期常量比较（两值均 16）恒真，删守卫读法受 `DIA_DID_READ_MAX_LENGTH` 暂存缓冲约束，memcpy 受 `MCU_INFO_DID_LENGTH_0xF187` 约束，越界安全

## 四、验证方案

1. 编译通过（SSH 12.42 TDA4 工作区，develop 与 V710 各一次）
2. 台架验证（用户手动）：OTA/systeminfo 路径 F187 输出与 NVM 块内容一致（2E 写入后读回）；0x22 读行为不变
3. 验收标准：v2xsea 三路 F187（0x22/OTA/systeminfo）单一数据源一致

## 附录A：需求追溯矩阵

| 需求 | 动作 |
| --- | --- |
| 用户需求：D3ACYI-2486 同步修改 v2xsea 项目，上传 develop 和 V710 | OTA 路径改 NVM 读 + systeminfo 删守卫，双分支上传 |

## 附录B：ADR

- **ADR-1 范围收窄到与 v2xeu 终态对齐**：v2xsea systeminfo 路径已是 NVM 读法（历史上已单独合入），本次仅做守卫删除对齐终态；OTA 路径全量移植。不引入 v2xeu 之外的新行为。
- **ADR-2 不动 version_did 与共享头**：`g_DidData_F187_au8` 声明在 `cpj_chery/dia_cfg/inc/ov_dia/app_info_cfg.h`（共享，F188/F189 等仍在用），仅移除 v2xsea 内唯一消费方；数组成为冗余后后续清理另行立项（同 v2xeu ADR-2）。
- **ADR-3 单 commit 直达终态**：v2xeu 分两步（功能 + 评审删守卫），v2xsea 初版直接实现终态；后因 ADR-4 恢复守卫，追加第二个 commit。
- **ADR-4 systeminfo 守卫不删（与 v2xeu 终态分叉，PR 777 OCR 评审结论）**：v2xeu 的守卫可删依赖其结构——NVM 读先入 `DIA_DID_READ_MAX_LENGTH` 暂存缓冲、memcpy 由 `MCU_INFO_DID_LENGTH_0xF187` 有界；v2xsea 是**直读 IPC 结构体字段** `m_vehicleManufacturerEcuPartNumber`，守卫是 NVM 块长与字段容量间唯一的运行期约束（本函数相邻 F18B/F18C/F190 段均保留同款守卫）。若 NVM 块长与字段长度发散，无守卫将越界写共享内存结构体。故 v2xsea 保留守卫，净改动收窄为 OTA 路径单项。

## 附录C：开放问题

无（沿用 v2xeu 评审结论，OTA 路径失败返回 NOT_OK 语义已在 v2xeu PR 660 评审确认）。
