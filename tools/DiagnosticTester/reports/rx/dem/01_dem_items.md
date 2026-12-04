# RX DEM 诊断测试项目清单（阶段 1 · 参考 DCM 分模块单表格式）

- **数据源**：`Dem + dtc_map.yaml`（`76 DTCs / 6 ECs`）
- **生成时间**：2026-12-04 16:58:39
- **项目统计**：共 **91** 项（默认启用 **91** 项，默认跳过 **0** 项）

> 审阅说明：如需增删或开关测试项，直接修改同目录下的 `01_dem_items.yaml`（改 `enabled: true/false`），然后运行 `report dem-run`。
> 执行说明：测试全程在 Dem Debug Mode (`2E 2A80 01`) 隔离态下执行，结束时无论通过或异常均自动执行 `2E 2A80 00` + `14 FF FF FF` + `10 01` 恢复现场。

## 按模块汇总

| DEM 模块 | 总计 | NRC | 正向 | 门控 | 联动 | 持久性 | 启用 | 跳过 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1. Dem Debug Mode 门控 (2A80/2A81/2A82) | 2 | 1 | 1 | 0 | 0 | 0 | 2 | 0 |
| 2. 0x85 ControlDTCSetting 门控 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0 |
| 3. DTC 清单静态对账 (19 0A / 19 01) | 1 | 0 | 1 | 0 | 0 | 0 | 1 | 0 |
| 4. Debounce 去抖边界验证 (PREFAILED / PREPASSED) | 1 | 0 | 1 | 0 | 0 | 0 | 1 | 0 |
| 5. 全量 DTC 置位/恢复/清除闭环 (31 01 2A81) | 76 | 0 | 76 | 0 | 0 | 0 | 76 | 0 |
| 6. 故障发生次数验证 (19 06 Occurrence) | 1 | 0 | 1 | 0 | 0 | 0 | 1 | 0 |
| 7. 快照冻结帧双场景构造与回读校验 (19 04) | 1 | 0 | 1 | 0 | 0 | 0 | 1 | 0 |
| 8. Enable Condition 逐项门控 (2E 2A82) | 6 | 0 | 0 | 6 | 0 | 0 | 6 | 0 |
| 9. FiM 抑制联动与 Event 位图 (2A1D / 2A0D) | 1 | 0 | 0 | 0 | 1 | 0 | 1 | 0 |
| 10. Aging 老化计数步进至 Aged 清除 (19 06 Aging / 11 01) | 1 | 0 | 0 | 0 | 0 | 1 | 1 | 0 |

## 1. Dem Debug Mode 门控 (2A80/2A81/2A82)（2 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-001 | NRC | ✅ | NRC 0x22：2A80=00 时发 31 01 2A81 与 2E 2A82 均返回 NRC 0x22 | `2A80 / 2A81 / 2A82` |  |
| DEM-002 | 正向 | ✅ | 开启 Dem Debug Mode (2E 2A80 01 -> 22 2A80 = 01) 并放开全部 EC | `2E 2A80 / 2E 2A82` |  |

## 2. 0x85 ControlDTCSetting 门控（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-003 | 门控 | ✅ | 0x85 02 关 DTC 拦截 0x330009，0x85 01 开启后正常报出 | `0x85 02/01` |  |

## 3. DTC 清单静态对账 (19 0A / 19 01)（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-004 | 正向 | ✅ | 19 0A 支持 DTC 列表与 dtc_map.yaml (76 个) 1:1 对账 | `0x19 0A vs dtc_map.yaml` |  |

## 4. Debounce 去抖边界验证 (PREFAILED / PREPASSED)（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-005 | 正向 | ✅ | Counter 去抖边界校验：DTC 0x330009 (阈值=10) 发 9 次 PREFAILED 不置位，第 10 次精准置位 | `EventId=82 (min=-1, max=10)` |  |

## 5. 全量 DTC 置位/恢复/清除闭环 (31 01 2A81)（76 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-006 | 正向 | ✅ | DTC 0x330009 (DemDTC_P330009_EMS_IimpError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=82 (DemEvent_EV_CANA_LIMP_HM_INVALID)` |  |
| DEM-007 | 正向 | ✅ | DTC 0x330109 (DemDTC_P330109_EMS_InvalidError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=31 (DemEvent_EV_CANA_ACCS_FAIL_INVALID)` |  |
| DEM-008 | 正向 | ✅ | DTC 0x516086 (DemDTC_C116086_SET_FCM_Error) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=105 (DemEvent_EV_CANA_SET_FCM_INVALID)` |  |
| DEM-009 | 正向 | ✅ | DTC 0x516186 (DemDTC_C116186_SET_LDW_Fault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=106 (DemEvent_EV_CANA_SET_LDW_INVALID)` |  |
| DEM-010 | 正向 | ✅ | DTC 0x516286 (DemDTC_C116286_ACCS_SW_STATE_PR_Fault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=39 (DemEvent_EV_CANA_ACCS_SW_STATE_PR_INVALID)` |  |
| DEM-011 | 正向 | ✅ | DTC 0x516386 (DemDTC_C116386_SET_TSR_Speedsetting_Error) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=102 (DemEvent_EV_CANA_MTR_TSR_Speedsetting_RQ_INVALID)` |  |
| DEM-012 | 正向 | ✅ | DTC 0x516486 (DemDTC_C116486_HL_SW_MODE_Fault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=80 (DemEvent_EV_CANA_HL_SW_MODE_INVALID)` |  |
| DEM-013 | 正向 | ✅ | DTC 0x516586 (DemDTC_C116586_SET_PVSN_DIST_Error) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=107 (DemEvent_EV_CANA_SET_PVSN_DIST_INVALID)` |  |
| DEM-014 | 正向 | ✅ | DTC 0x574786 (DemDTC_C174786_CVT_Fault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=103 (DemEvent_EV_CANA_PRND_STAT_PR_INVALID)` |  |
| DEM-015 | 正向 | ✅ | DTC 0x577109 (DemDTC_C177109_EPS_SteeringFault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=59 (DemEvent_EV_CANA_EPS_LatSteeringAgServiceST_INVALID)` |  |
| DEM-016 | 正向 | ✅ | DTC 0x577178 (DemDTC_C177178_SAS_NotCalibrated) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=64 (DemEvent_EV_CANA_EPS_TAS_Calibrated_INVALID)` |  |
| DEM-017 | 正向 | ✅ | DTC 0x577186 (DemDTC_C177186_EPS_TorqueFault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=67 (DemEvent_EV_CANA_EPS_TorsionBarTorque_INVALID)` |  |
| DEM-018 | 正向 | ✅ | DTC 0x577209 (DemDTC_C177209_SAS_InvalidError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=65 (DemEvent_EV_CANA_EPS_TAS_Failure_INVALID)` |  |
| DEM-019 | 正向 | ✅ | DTC 0x577386 (DemDTC_C177386_D_EPB_STAT_Fault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=50 (DemEvent_EV_CANA_D_EPB_STAT_INVALID)` |  |
| DEM-020 | 正向 | ✅ | DTC 0x579186 (DemDTC_C179186_VEH_SPEED_Fault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=110 (DemEvent_EV_CANA_VEH_SPEED_S_PR_INVALID)` |  |
| DEM-021 | 正向 | ✅ | DTC 0x579286 (DemDTC_C179286_MBRE_ESP_PRT_Fault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=84 (DemEvent_EV_CANA_MBRE_ESP_PRT_INVALID)` |  |
| DEM-022 | 正向 | ✅ | DTC 0x579609 (DemDTC_C179609_SZS_Fault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=109 (DemEvent_EV_CANA_SZS_INVALID1)` |  |
| DEM-023 | 正向 | ✅ | DTC 0x579A86 (DemDTC_C179A86_BRK_SW_Fault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=42 (DemEvent_EV_CANA_BRK_SW_INVALID)` |  |
| DEM-024 | 正向 | ✅ | DTC 0x614809 (DemDTC_C214809_ESP_Fault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=30 (DemEvent_EV_CANA_ACCS_FAIL_ASC_INVALID)` |  |
| DEM-025 | 正向 | ✅ | DTC 0x614909 (DemDTC_C214909_SZS_Fault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=108 (DemEvent_EV_CANA_SZS_INVALID)` |  |
| DEM-026 | 正向 | ✅ | DTC 0x614A86 (DemDTC_C214A86_WIP_OP_Fault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=111 (DemEvent_EV_CANA_WIP_OP_INVALID)` |  |
| DEM-027 | 正向 | ✅ | DTC 0x614B86 (DemDTC_C214B86_SET_Seatbelt_Error) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=49 (DemEvent_EV_CANA_DRV_SBLT_DISP_PR_INVALID)` |  |
| DEM-028 | 正向 | ✅ | DTC 0x627186 (DemDTC_C227186_SAS_SteeringAngleSignalInvalid) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=63 (DemEvent_EV_CANA_EPS_SteerPinionAg_INVALID)` |  |
| DEM-029 | 正向 | ✅ | DTC 0x627286 (DemDTC_C227286_SAS_SteeringAngleRateInvalid) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=62 (DemEvent_EV_CANA_EPS_SteerPinionAgRate_INVALID)` |  |
| DEM-030 | 正向 | ✅ | DTC 0x627A86 (DemDTC_C227A86_SAS_SteeringPinionAgInvalid) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=60 (DemEvent_EV_CANA_EPS_SteerPinionAgQF_INVALID)` |  |
| DEM-031 | 正向 | ✅ | DTC 0x627B86 (DemDTC_C227B86_SAS_SteeringPinionAgRateInvalid) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=61 (DemEvent_EV_CANA_EPS_SteerPinionAgRateQF_INVALID)` |  |
| DEM-032 | 正向 | ✅ | DTC 0x650378 (DemDTC_C250378_FWV_CalibParamOutRange) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=185 (DemEvent_HCTDTC_FLC_Wide_CalibParamOutRange)` |  |
| DEM-033 | 正向 | ✅ | DTC 0x650392 (DemDTC_C250392_FWV_MissingCalibration) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=181 (DemEvent_HCTDTC_CalibMissing_Cam_Front120)` |  |
| DEM-034 | 正向 | ✅ | DTC 0x650471 (DemDTC_C250471_FWV_CamBlind) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=182 (DemEvent_HCTDTC_CamBlind_Cam_Front120)` |  |
| DEM-035 | 正向 | ✅ | DTC 0x658049 (DemDTC_C258049_FWV_SystemPowerFault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=550 (DemEvent_SENSOR_VOLTAGE_ID_Cam_Front120)` |  |
| DEM-036 | 正向 | ✅ | DTC 0x658148 (DemDTC_C258148_TimeSync_Error) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=573 (DemEvent_TimeSync_Error)` |  |
| DEM-037 | 正向 | ✅ | DTC 0x658248 (DemDTC_C258248_FileSystemCorrupted) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=176 (DemEvent_FileSystemCorrupted_APP)` |  |
| DEM-038 | 正向 | ✅ | DTC 0x658348 (DemDTC_C258348_ASW_Error) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=15 (DemEvent_CPULoadHigh)` |  |
| DEM-039 | 正向 | ✅ | DTC 0x658448 (DemDTC_C258448_PerceptionFault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=189 (DemEvent_HCTDTC_PerceptionFault)` |  |
| DEM-040 | 正向 | ✅ | DTC 0x658548 (DemDTC_C258548_SafetyLibError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=380 (DemEvent_ModuleMain_Mapped_A520_Core_CF)` |  |
| DEM-041 | 正向 | ✅ | DTC 0x658647 (DemDTC_C258647_Acore_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=11 (DemEvent_Acore_Timeout)` |  |
| DEM-042 | 正向 | ✅ | DTC 0x658700 (DemDTC_C258700_CAMERA_ERROR) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=12 (DemEvent_CAMERA_INIT_ID_Cam_Front120)` |  |
| DEM-043 | 正向 | ✅ | DTC 0x658716 (DemDTC_C258716_ECU_UnderVoltageFault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=578 (DemEvent_VOLTAGE_KL30_UNDER_LEVEL1)` |  |
| DEM-044 | 正向 | ✅ | DTC 0x658717 (DemDTC_C258717_ECU_OverVoltageFault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=576 (DemEvent_VOLTAGE_KL30_OVER_LEVEL1)` |  |
| DEM-045 | 正向 | ✅ | DTC 0x65884B (DemDTC_C25884B_ECU_SOCTEMP_TOOHIGH) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=565 (DemEvent_TEMPERATURE_J6B_CMN_TS1_TOO_HIGH)` |  |
| DEM-046 | 正向 | ✅ | DTC 0x65904B (DemDTC_C25904B_ECU_MCUTEMP_TOOHIGH) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=567 (DemEvent_TEMPERATURE_J6B_MCU_TS1_TOO_HIGH)` |  |
| DEM-047 | 正向 | ✅ | DTC 0x65914B (DemDTC_C25914B_ECU_NTCTEMP_TOOHIGH) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=571 (DemEvent_TEMPERATURE_NTC_TEMP_AD_TOO_HIGH)` |  |
| DEM-048 | 正向 | ✅ | DTC 0x659249 (DemDTC_C259249_ECU_MCU_VoltageFault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=581 (DemEvent_VOLTAGE_VDD_CAM_1V8_OVER_LIMITATION)` |  |
| DEM-049 | 正向 | ✅ | DTC 0x659349 (DemDTC_C259349_ECU_SOC_VoltageFault) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=223 (DemEvent_MPQ70170_INT_ADC_ON_DEMAND_CHK)` |  |
| DEM-050 | 正向 | ✅ | DTC 0x659448 (DemDTC_C259448_MCU_Core_Dump) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=221 (DemEvent_MCU_BSW_STACK_OVERFLOW)` |  |
| DEM-051 | 正向 | ✅ | DTC 0x659648 (DemDTC_C259648_MCU_BSW_Error) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=220 (DemEvent_MCU_BSW_IPCCOM_TIMEOUT)` |  |
| DEM-052 | 正向 | ✅ | DTC 0x659948 (DemDTC_C259948_SystemStartupFailure) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=552 (DemEvent_Startup_CurrentSlotFailedAnotherSuccess)` |  |
| DEM-053 | 正向 | ✅ | DTC 0x660471 (DemDTC_C260471_FR_BlindError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=172 (DemEvent_EV_CANFR_ARS_SP_OperationMode_BLIND)` |  |
| DEM-054 | 正向 | ✅ | DTC 0x660482 (DemDTC_C260482_FR_RcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=114 (DemEvent_EV_CANFR_ARS_CFG_MsgCounter_RC)` |  |
| DEM-055 | 正向 | ✅ | DTC 0x660483 (DemDTC_C260483_FR_CrcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=113 (DemEvent_EV_CANFR_ARS_CFG_CRC16_Checksum_CRC)` |  |
| DEM-056 | 正向 | ✅ | DTC 0x660486 (DemDTC_C260486_FR_InvalidError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=168 (DemEvent_EV_CANFR_ARS_OD_TaskValidFlag_INVALID)` |  |
| DEM-057 | 正向 | ✅ | DTC 0x660487 (DemDTC_C260487_FR_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=115 (DemEvent_EV_CANFR_ARS_CONFIG_STATE_TO)` |  |
| DEM-058 | 正向 | ✅ | DTC 0xE14082 (DemDTC_U214082_EMS_RcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=99 (DemEvent_EV_CANA_MS_349h_CNT_RC)` |  |
| DEM-059 | 正向 | ✅ | DTC 0xE14083 (DemDTC_U214083_EMS_CrcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=100 (DemEvent_EV_CANA_MS_349h_CRC_CRC)` |  |
| DEM-060 | 正向 | ✅ | DTC 0xE14087 (DemDTC_U214087_EMS_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=96 (DemEvent_EV_CANA_MS_101h_TO)` |  |
| DEM-061 | 正向 | ✅ | DTC 0xE14182 (DemDTC_U214182_CVT_RcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=76 (DemEvent_EV_CANA_GS_338h_CNT_RC)` |  |
| DEM-062 | 正向 | ✅ | DTC 0xE14183 (DemDTC_U214183_CVT_CrcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=77 (DemEvent_EV_CANA_GS_338h_CRC_CRC)` |  |
| DEM-063 | 正向 | ✅ | DTC 0xE14187 (DemDTC_U214187_CVT_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=78 (DemEvent_EV_CANA_GS_338h_TO)` |  |
| DEM-064 | 正向 | ✅ | DTC 0xE14882 (DemDTC_U214882_ASC_RcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=32 (DemEvent_EV_CANA_ACCS_OUT2_CNT_RC)` |  |
| DEM-065 | 正向 | ✅ | DTC 0xE14883 (DemDTC_U214883_ASC_CrcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=33 (DemEvent_EV_CANA_ACCS_OUT2_CRC_CRC)` |  |
| DEM-066 | 正向 | ✅ | DTC 0xE14887 (DemDTC_U214887_ASC_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=34 (DemEvent_EV_CANA_ACCS_OUT2_TO)` |  |
| DEM-067 | 正向 | ✅ | DTC 0xE14A82 (DemDTC_U214A82_EPS_RcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=58 (DemEvent_EV_CANA_EPS_Counter_133_RC)` |  |
| DEM-068 | 正向 | ✅ | DTC 0xE14A83 (DemDTC_U214A83_EPS_CrcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=56 (DemEvent_EV_CANA_EPS_Checksum_133_CRC)` |  |
| DEM-069 | 正向 | ✅ | DTC 0xE14A87 (DemDTC_U214A87_EPS_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=54 (DemEvent_EV_CANA_EPS_Adas_2_TO)` |  |
| DEM-070 | 正向 | ✅ | DTC 0xE14B87 (DemDTC_U214B87_GW_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=79 (DemEvent_EV_CANA_GW_OUT_01_TO)` |  |
| DEM-071 | 正向 | ✅ | DTC 0xE14E82 (DemDTC_U214E82_METER_RcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=87 (DemEvent_EV_CANA_METER_OUT_07_CNT_RC)` |  |
| DEM-072 | 正向 | ✅ | DTC 0xE14E83 (DemDTC_U214E83_METER_CrcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=88 (DemEvent_EV_CANA_METER_OUT_07_CRC_CRC)` |  |
| DEM-073 | 正向 | ✅ | DTC 0xE14E87 (DemDTC_U214E87_METER_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=85 (DemEvent_EV_CANA_METER_OUT_03_TO)` |  |
| DEM-074 | 正向 | ✅ | DTC 0xE14F82 (DemDTC_U214F82_ETACS_RcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=41 (DemEvent_EV_CANA_BRK_COUNT_RC)` |  |
| DEM-075 | 正向 | ✅ | DTC 0xE14F83 (DemDTC_U214F83_ETACS_CrcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=72 (DemEvent_EV_CANA_ETACS_OUT3_CRC_CRC)` |  |
| DEM-076 | 正向 | ✅ | DTC 0xE14F87 (DemDTC_U214F87_ETACS_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=70 (DemEvent_EV_CANA_ETACS_OUT1_TO)` |  |
| DEM-077 | 正向 | ✅ | DTC 0xE15682 (DemDTC_U215682_SAS_RcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=57 (DemEvent_EV_CANA_EPS_Counter_070_RC)` |  |
| DEM-078 | 正向 | ✅ | DTC 0xE15683 (DemDTC_U215683_SAS_CrcError) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=55 (DemEvent_EV_CANA_EPS_Checksum_070_CRC)` |  |
| DEM-079 | 正向 | ✅ | DTC 0xE15687 (DemDTC_U215687_SAS_Timeout) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=66 (DemEvent_EV_CANA_EPS_TAS_Out_1_TO)` |  |
| DEM-080 | 正向 | ✅ | DTC 0xEA0788 (DemDTC_U2A0788_CAN_ACAN_Busoff) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=13 (DemEvent_CAN_ACAN_Busoff)` |  |
| DEM-081 | 正向 | ✅ | DTC 0xEA0888 (DemDTC_U2A0888_CAN_FRCAN_Busoff) 注入 FAILED→核对置位→PASSED→核对恢复→清除 | `EventId=14 (DemEvent_CAN_FRCAN_Busoff)` |  |

## 6. 故障发生次数验证 (19 06 Occurrence)（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-082 | 正向 | ✅ | 19 06 故障发生次数校验（0x330009：首次 Occ=1 → 重复 FAILED 仍=1 → 复发 Occ=2） | `0x19 06 Rec01 / DTC 0x330009` |  |

## 7. 快照冻结帧双场景构造与回读校验 (19 04)（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-083 | 正向 | ✅ | 19 04 快照双场景构造校验（0x330009：场景1 里程/时间1 注入读回匹配 → 场景2 里程/时间2 注入读回匹配） | `0x19 04 / CAN 0x154+0x34E / DTC 0x330009` |  |

## 8. Enable Condition 逐项门控 (2E 2A82)（6 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-084 | 门控 | ✅ | Enable Condition[0] (EC_FRCANBusNormal) 单项门控：置 false 拦截 0x660471，置 true 正常报出 | `2E 2A82 EC[0] / EventId=172 (ECG_NET_FRCAN)` |  |
| DEM-085 | 门控 | ✅ | Enable Condition[1] (EC_ACANBusNormal) 单项门控：置 false 拦截 0x516086，置 true 正常报出 | `2E 2A82 EC[1] / EventId=105 (ECG_NET_ACAN)` |  |
| DEM-086 | 门控 | ✅ | Enable Condition[2] (EC_NetDiagStart_FRCAN) 单项门控：置 false 拦截 0x330009，置 true 正常报出 | `2E 2A82 EC[2] / EventId=82 (ECG_NET_EMS)` |  |
| DEM-087 | 门控 | ✅ | Enable Condition[3] (EC_NetDiagStart_ACAN) 单项门控：置 false 拦截 0x330009，置 true 正常报出 | `2E 2A82 EC[3] / EventId=82 (ECG_NET_EMS)` |  |
| DEM-088 | 门控 | ✅ | Enable Condition[4] (EC_DiagStart) 单项门控：置 false 拦截 0x650378，置 true 正常报出 | `2E 2A82 EC[4] / EventId=185 (ECG_Rcore)` |  |
| DEM-089 | 门控 | ✅ | Enable Condition[5] (DemEnableCondition_VoltageNormal) 单项门控：置 false 拦截 0x330009，置 true 正常报出 | `2E 2A82 EC[5] / EventId=82 (ECG_NET_EMS)` |  |

## 9. FiM 抑制联动与 Event 位图 (2A1D / 2A0D)（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-090 | 联动 | ✅ | FiM 与 Event 位图闭环（0x330009：全清→验 2A0D/2A1D 全 0→造故障→验 2A0D 置位与 2A1D 符合配置） | `EventId=82 / 22 2A0D / 22 2A1D` |  |

## 10. Aging 老化计数步进至 Aged 清除 (19 06 Aging / 11 01)（1 项）

| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |
| :---: | :---: | :---: | :--- | :--- | :--- |
| DEM-091 | 持久性 | ✅ | Aging 老化计数步进至 Aged 清除全周期校验（0x330009，阈值=40：注入→恢复→循环 11 01 复位→验 bit1=0、Aging 递增至 39 并于阈值自动清除及 19 06 扩展数据清空） | `0x19 06 Rec01 / 0x11 01 / DTC 0x330009 (thr=40)` |  |
