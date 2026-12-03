# J02 DEM 诊断测试项目清单（阶段 1 · 参考 DCM 分模块单表格式）

- **数据源**：`Dem + dtc_map.yaml`（`42 DTCs / 4 ECs`）
- **生成时间**：2026-12-03 14:16:07
- **项目统计**：共 **55** 项（默认启用 **53** 项，默认跳过 **2** 项）

> 审阅说明：如需增删或开关测试项，直接修改同目录下的 `01_dem_items.yaml`（改 `enabled: true/false`），然后运行 `report dem-run`。
> 执行说明：测试全程在 Dem Debug Mode (`2E 2A80 01`) 隔离态下执行，结束时无论通过或异常均自动执行 `2E 2A80 00` + `14 FF FF FF` + `10 01` 恢复现场。

## 按模块汇总

| DEM 模块 | 总计 | NRC | 正向 | 门控 | 联动 | 持久性 | 启用 | 跳过 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1. Dem Debug Mode 门控 (2A80/2A81/2A82) | 2 | 1 | 1 | 0 | 0 | 0 | 2 | 0 |
| 2. 0x85 ControlDTCSetting 门控 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0 |
| 3. DTC 清单静态对账 (19 0A / 19 01) | 1 | 0 | 1 | 0 | 0 | 0 | 1 | 0 |
| 4. Debounce 去抖边界验证 (PREFAILED / PREPASSED) | 1 | 0 | 1 | 0 | 0 | 0 | 1 | 0 |
| 5. 全量 DTC 置位/恢复/清除闭环 (31 01 2A81) | 42 | 0 | 42 | 0 | 0 | 0 | 40 | 2 |
| 6. 故障发生次数验证 (19 06 Rec01 Occurrence) | 1 | 0 | 1 | 0 | 0 | 0 | 1 | 0 |
| 7. 快照冻结帧双场景构造与回读校验 (19 04) | 1 | 0 | 1 | 0 | 0 | 0 | 1 | 0 |
| 8. Enable Condition 逐项门控 (2E 2A82) | 4 | 0 | 0 | 4 | 0 | 0 | 4 | 0 |
| 9. FiM 抑制联动与 Event 位图 (2A1D / 2A0D) | 1 | 0 | 0 | 0 | 1 | 0 | 1 | 0 |
| 10. Aging 老化计数步进至 Aged 清除 (19 06 Rec02 / 11 01) | 1 | 0 | 0 | 0 | 0 | 1 | 1 | 0 |

## 1. Dem Debug Mode 门控 (2A80/2A81/2A82)（2 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-001 | NRC | ✅ | NRC 0x22：2A80=00 时发 31 01 2A81 与 2E 2A82 均返回 NRC 0x22 | `2A80 / 2A81 / 2A82` |  |
| DEM-002 | 正向 | ✅ | 开启 Dem Debug Mode (2E 2A80 01 -> 22 2A80 = 01) 并放开全部 EC | `2E 2A80 / 2E 2A82` |  |

## 2. 0x85 ControlDTCSetting 门控（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-003 | 门控 | ✅ | 0x85 02 关 DTC 拦截 0x9B8255，0x85 01 开启后正常报出 | `0x85 02/01` |  |

## 3. DTC 清单静态对账 (19 0A / 19 01)（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-004 | 正向 | ✅ | 19 0A 支持 DTC 列表与 dtc_map.yaml (42 个) 1:1 对账 | `0x19 0A vs dtc_map.yaml` |  |

## 4. Debounce 去抖边界验证 (PREFAILED / PREPASSED)（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-005 | 正向 | ✅ | Counter 去抖边界校验：DTC 0x9B8255 (阈值=5) 发 4 次 PREFAILED 不置位，第 5 次精准置位 | `EventId=38 (min=-5, max=5)` |  |

## 5. 全量 DTC 置位/恢复/清除闭环 (31 01 2A81)（42 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-006 | 正向 | ⏭️ | DTC 0x9B8017 (DemDTC_B1B8017_ECU_OverVoltageFault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=545 (DemEvent_VOLTAGE_KL30_OVER_LEVEL1)` | 过/欠压 Event 会触发业务层电源保护断通，默认跳过（单独测试时开启） |
| DEM-007 | 正向 | ⏭️ | DTC 0x9B8116 (DemDTC_B1B8116_ECU_UnderVoltageFault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=547 (DemEvent_VOLTAGE_KL30_UNDER_LEVEL1)` | 过/欠压 Event 会触发业务层电源保护断通，默认跳过（单独测试时开启） |
| DEM-008 | 正向 | ✅ | DTC 0x9B8255 (DemDTC_B1B8255_BDU_ProdModActvnSts_INVALID) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=38 (DemEvent_EV_CAN_BDU_0_BDU_ProdModActvnSts_INVALID)` |  |
| DEM-009 | 正向 | ✅ | DTC 0x9B8355 (DemDTC_B1B8355_BDU_TransptModActvnSts_INVALID) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=40 (DemEvent_EV_CAN_BDU_0_BDU_TransptModActvnSts_INVALID)` |  |
| DEM-010 | 正向 | ✅ | DTC 0x9B8455 (DemDTC_B1B8455_BDU_ShowroomModActvnSts_INVALID) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=39 (DemEvent_EV_CAN_BDU_0_BDU_ShowroomModActvnSts_INVALID)` |  |
| DEM-011 | 正向 | ✅ | DTC 0x9B8555 (DemDTC_B1B8555_BDU_DynoModActvnSts_INVALID) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=37 (DemEvent_EV_CAN_BDU_0_BDU_DynoModActvnSts_INVALID)` |  |
| DEM-012 | 正向 | ✅ | DTC 0x9B8654 (DemDTC_B1B8654_CalibMissing_Cam_Front120) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=149 (DemEvent_HCTDTC_CalibIntrinsicsError_Cam_Front120)` |  |
| DEM-013 | 正向 | ✅ | DTC 0xD58088 (DemDTC_U158088_PhyInitfail) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=163 (DemEvent_IBS_Eth_100M_InitFail)` |  |
| DEM-014 | 正向 | ✅ | DTC 0xD58188 (DemDTC_U158188_CAN_ACAN_Busoff) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=13 (DemEvent_CAN_ACAN_Busoff)` |  |
| DEM-015 | 正向 | ✅ | DTC 0xD58287 (DemDTC_U158287_Airbag_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=31 (DemEvent_EV_CAN_Airbag_01_TO)` |  |
| DEM-016 | 正向 | ✅ | DTC 0xD58383 (DemDTC_U158383_Airbag_CRC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=29 (DemEvent_EV_CAN_Airbag_01_ACU_01_CRC_CRC)` |  |
| DEM-017 | 正向 | ✅ | DTC 0xD58482 (DemDTC_U158482_Airbag_RC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=30 (DemEvent_EV_CAN_Airbag_01_ACU_01_counter_RC)` |  |
| DEM-018 | 正向 | ✅ | DTC 0xD58587 (DemDTC_U158587_MFL_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=44 (DemEvent_EV_CAN_BDU_MFLInfo03_TO)` |  |
| DEM-019 | 正向 | ✅ | DTC 0xD58683 (DemDTC_U158683_MFL_CRC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=42 (DemEvent_EV_CAN_BDU_MFLInfo03_BDU_MFLInfo03_Chks_CRC)` |  |
| DEM-020 | 正向 | ✅ | DTC 0xD58782 (DemDTC_U158782_MFL_RC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=43 (DemEvent_EV_CAN_BDU_MFLInfo03_BDU_MFLInfo03_MsgCntr_RC)` |  |
| DEM-021 | 正向 | ✅ | DTC 0xD58887 (DemDTC_U158887_CRRL_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=47 (DemEvent_EV_CAN_CRRL_Obj01_TO)` |  |
| DEM-022 | 正向 | ✅ | DTC 0xD58983 (DemDTC_U158983_CRRL_CRC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=45 (DemEvent_EV_CAN_CRRL_Obj01_CRRL_Obj01_Chks_CRC)` |  |
| DEM-023 | 正向 | ✅ | DTC 0xD58A82 (DemDTC_U158A82_CRRL_RC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=46 (DemEvent_EV_CAN_CRRL_Obj01_CRRL_Obj01_MsgCntr_RC)` |  |
| DEM-024 | 正向 | ✅ | DTC 0xD58B87 (DemDTC_U158B87_CRRR_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=77 (DemEvent_EV_CAN_CRRR_Obj01_TO)` |  |
| DEM-025 | 正向 | ✅ | DTC 0xD58C83 (DemDTC_U158C83_CRRR_CRC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=75 (DemEvent_EV_CAN_CRRR_Obj01_CRRR_Obj01_Chks_CRC)` |  |
| DEM-026 | 正向 | ✅ | DTC 0xD58D82 (DemDTC_U158D82_CRRR_RC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=76 (DemEvent_EV_CAN_CRRR_Obj01_CRRR_Obj01_MsgCntr_RC)` |  |
| DEM-027 | 正向 | ✅ | DTC 0xD58E87 (DemDTC_U158E87_EPS_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=107 (DemEvent_EV_CAN_EPS_Fr01_TO)` |  |
| DEM-028 | 正向 | ✅ | DTC 0xD58F83 (DemDTC_U158F83_EPS_CRC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=105 (DemEvent_EV_CAN_EPS_Fr01_EPS_Fr01_Checksum_CRC)` |  |
| DEM-029 | 正向 | ✅ | DTC 0xD59082 (DemDTC_U159082_EPS_RC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=106 (DemEvent_EV_CAN_EPS_Fr01_EPS_Fr01_MsgCounter_RC)` |  |
| DEM-030 | 正向 | ✅ | DTC 0xD59187 (DemDTC_U159187_SMLS_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=116 (DemEvent_EV_CAN_SMLS_01_TO)` |  |
| DEM-031 | 正向 | ✅ | DTC 0xD59283 (DemDTC_U159283_SMLS_CRC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=115 (DemEvent_EV_CAN_SMLS_01_SMLS_SMLS_01_CRC_CRC)` |  |
| DEM-032 | 正向 | ✅ | DTC 0xD59382 (DemDTC_U159382_SMLS_RC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=114 (DemEvent_EV_CAN_SMLS_01_SMLS_SMLS01_BZ_RC)` |  |
| DEM-033 | 正向 | ✅ | DTC 0xD59487 (DemDTC_U159487_VCU_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=117 (DemEvent_EV_CAN_VCU_03_TO)` |  |
| DEM-034 | 正向 | ✅ | DTC 0xD59583 (DemDTC_U159583_VCU_CRC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=118 (DemEvent_EV_CAN_VCU_03_VCU_03_Chks_CRC)` |  |
| DEM-035 | 正向 | ✅ | DTC 0xD59682 (DemDTC_U159682_VCU_RC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=119 (DemEvent_EV_CAN_VCU_03_VCU_03_MsgCntr_RC)` |  |
| DEM-036 | 正向 | ✅ | DTC 0xD59787 (DemDTC_U159787_Waehlhebel_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=128 (DemEvent_EV_CAN_Waehlhebel_04_TO)` |  |
| DEM-037 | 正向 | ✅ | DTC 0xD59883 (DemDTC_U159883_Waehlhebel_CRC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=127 (DemEvent_EV_CAN_Waehlhebel_04_SMLS_Waehlhebel_04_CRC_CRC)` |  |
| DEM-038 | 正向 | ✅ | DTC 0xD59982 (DemDTC_U159982_Waehlhebel_RC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=126 (DemEvent_EV_CAN_Waehlhebel_04_SMLS_Waehlhebel_04_BZ_RC)` |  |
| DEM-039 | 正向 | ✅ | DTC 0xD59A87 (DemDTC_U159A87_iBRS_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=129 (DemEvent_EV_CAN_iBRS_01_TO)` |  |
| DEM-040 | 正向 | ✅ | DTC 0xD59B83 (DemDTC_U159B83_iBRS_CRC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=130 (DemEvent_EV_CAN_iBRS_01_iBRS_SpdInfo1CRC8Checksum_CRC)` |  |
| DEM-041 | 正向 | ✅ | DTC 0xD59C82 (DemDTC_U159C82_iBRS_RC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=131 (DemEvent_EV_CAN_iBRS_01_iBRS_SpdInfo1MsgCounter_RC)` |  |
| DEM-042 | 正向 | ✅ | DTC 0xD59D87 (DemDTC_U159D87_LDC_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=113 (DemEvent_EV_CAN_LDC_01_TO)` |  |
| DEM-043 | 正向 | ✅ | DTC 0xD59E83 (DemDTC_U159E83_LDC_CRC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=111 (DemEvent_EV_CAN_LDC_01_LDC_01_Chks_CRC)` |  |
| DEM-044 | 正向 | ✅ | DTC 0xD59F82 (DemDTC_U159F82_LDC_RC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=112 (DemEvent_EV_CAN_LDC_01_LDC_01_MsgCntr_RC)` |  |
| DEM-045 | 正向 | ✅ | DTC 0xD5A087 (DemDTC_U15A087_BDU_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=41 (DemEvent_EV_CAN_BDU_0_TO)` |  |
| DEM-046 | 正向 | ✅ | DTC 0xD5A183 (DemDTC_U15A183_BDU_CRC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=35 (DemEvent_EV_CAN_BDU_0_BDU_0_Chks_CRC)` |  |
| DEM-047 | 正向 | ✅ | DTC 0xD5A282 (DemDTC_U15A282_BDU_RC_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=36 (DemEvent_EV_CAN_BDU_0_BDU_0_MsgCntr_RC)` |  |

## 6. 故障发生次数验证 (19 06 Rec01 Occurrence)（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-048 | 正向 | ✅ | 19 06 故障发生次数校验（0x9B8255：首次 Occ=1 → 重复 FAILED 仍=1 → 复发 Occ=2） | `0x19 06 Rec01/Rec02 / DTC 0x9B8255` |  |

## 7. 快照冻结帧双场景构造与回读校验 (19 04)（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-049 | 正向 | ✅ | 19 04 快照双场景构造校验（0x9B8255：场景1 里程/时间1 注入读回匹配 → 场景2 里程/时间2 注入读回匹配） | `0x19 04 / CAN 0x6B2+0x630 / DTC 0x9B8255` |  |

## 8. Enable Condition 逐项门控 (2E 2A82)（4 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-050 | 门控 | ✅ | Enable Condition[0] (EC_BusNormal) 单项门控：置 false 拦截 0x9B8255，置 true 正常报出 | `2E 2A82 EC[0] / EventId=38 (ECG_NET)` |  |
| DEM-051 | 门控 | ✅ | Enable Condition[1] (EC_NetDiagStart) 单项门控：置 false 拦截 0x9B8255，置 true 正常报出 | `2E 2A82 EC[1] / EventId=38 (ECG_NET)` |  |
| DEM-052 | 门控 | ✅ | Enable Condition[2] (DemEnableCondition_VoltageNormal) 单项门控：置 false 拦截 0x9B8255，置 true 正常报出 | `2E 2A82 EC[2] / EventId=38 (ECG_NET)` |  |
| DEM-053 | 门控 | ✅ | Enable Condition[3] (EC_DiagStart) 单项门控：置 false 拦截 0x9B8654，置 true 正常报出 | `2E 2A82 EC[3] / EventId=149 (ECG_Rcore)` |  |

## 9. FiM 抑制联动与 Event 位图 (2A1D / 2A0D)（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-054 | 联动 | ✅ | FiM 与 Event 位图闭环（0x9B8255：全清→验 2A0D/2A1D 全 0→造故障→验 2A0D 置位与 2A1D 符合配置） | `EventId=38 / 22 2A0D / 22 2A1D` |  |

## 10. Aging 老化计数步进至 Aged 清除 (19 06 Rec02 / 11 01)（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-055 | 持久性 | ✅ | Aging 老化计数步进至 Aged 清除全周期校验（0x9B8255，阈值=40：注入→恢复→循环 11 01 复位→验 bit1=0、Aging 递增至 39 并于阈值自动清除及 19 06 扩展数据清空） | `0x19 06 Rec02 / 0x11 01 / DTC 0x9B8255 (thr=40)` |  |
