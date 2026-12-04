"""诊断测试报告三阶段工作流（plan / gen / run / render）单元测试。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import openpyxl
import pytest
import yaml

TOOLS_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = TOOLS_DIR.parent.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import DiagnosticTester as cli  # noqa: E402
from report import (  # noqa: E402
    generate_testcases,
    load_questionnaire,
    plan_from_questionnaire,
    render_reports,
    run_report,
)

J02_Q = (
    REPO_ROOT
    / "tools"
    / "autosar_gen"
    / "Dcm_AutoGen"
    / "UDS_Diagnostic_Questionnaire"
    / "J02"
    / "UDS_Diagnostic_Questionnaire_J02.xlsx"
)
MOCK_CFG = TOOLS_DIR / "configs" / "example_mock.yaml"


@pytest.mark.skipif(not J02_Q.is_file(), reason="J02 questionnaire not present")
def test_load_j02_questionnaire():
    q = load_questionnaire(J02_Q)
    assert len(q.services) == 31
    assert len(q.dids) == 46
    assert len(q.rids) == 5
    assert len(q.sessions) == 3
    assert len(q.securities) == 3
    assert q.version

    did_map = {d.did: d for d in q.dids}
    assert did_map["F15A"].support_22 is False
    assert did_map["F15A"].support_2e is True
    assert did_map["2A18"].w_app is False
    assert did_map["2A18"].w_imotion is True
    assert did_map["2B42"].w_app is True
    assert did_map["2B42"].length == 1


@pytest.mark.skipif(not J02_Q.is_file(), reason="J02 questionnaire not present")
def test_plan_and_gen_same_dir(tmp_path: Path):
    yaml_p, md_p, plan = plan_from_questionnaire(J02_Q, tmp_path, project="J02")
    assert yaml_p == tmp_path / "01_test_items.yaml"
    assert md_p == tmp_path / "01_test_items.md"
    assert yaml_p.is_file() and md_p.is_file()

    items = plan["items"]
    # 按服务号分类
    mods = {x["module"] for x in items}
    for sid_mod in ("0x10", "0x11", "0x14", "0x19", "0x22", "0x27", "0x28", "0x2E", "0x31", "0x3E", "0x85", "general_nrc"):
        assert sid_mod in mods

    # 11 01/02/81, 10 02, NVM 持久性复位, 车速超限 10 02 / 11 01 NRC 22 均 exec_order >= 890（末尾执行）
    # J02 无车速 NRC 0x22 要求，因此 5 项默认启用 + 2 项 nrc22_speed 跳过
    late_items = [x for x in items if x["exec_order"] >= 890]
    assert len(late_items) == 7
    assert len([x for x in late_items if x["enabled"]]) == 5
    assert all(not x["enabled"] for x in items if x["kind"] == "nrc22_speed")
    assert {x["module"] for x in late_items} == {"0x10", "0x11", "0x2E"}

    # 类型已合并 gate -> nrc，且包含 sprmib 与 timing_persistence
    cats = {x["category"] for x in items}
    assert cats == {"nrc", "functional", "sprmib", "positive", "timing_persistence"}
    assert "gate" not in cats
    nrc_items = [x for x in items if x["category"] == "nrc"]
    assert len(nrc_items) >= 35

    # 验证各服务 NRC 严格符合 ISO 14229-1 优先级顺序 (11->7F->12->7E->13->33->31->24->22->35->36->37->72)
    from report.planner import nrc_sort_key
    for mod in ("0x10", "0x11", "0x27", "0x28", "0x2E", "0x31"):
        mod_nrc = [x for x in items if x["module"] == mod and x["category"] == "nrc"]
        keys = [nrc_sort_key(x) for x in mod_nrc]
        assert keys == sorted(keys), f"{mod} NRC 未按 ISO 14229 排序：{keys}"

    # 错密钥 600s 锁和标定例程默认跳过
    lockout = next(x for x in items if x["kind"] == "sec_wrong_key_lockout")
    assert lockout["enabled"] is False
    calib_rids = [x for x in items if x["kind"] == "rid_execute" and x["params"]["rid"] in ("8510", "8511")]
    assert len(calib_rids) == 4
    assert all(not x["enabled"] for x in calib_rids)

    # 阶段 2 生成用例到同一目录
    tc_p, suite = generate_testcases(tmp_path, config_path=MOCK_CFG)
    assert tc_p == tmp_path / "02_testcases.yaml"
    assert tc_p.is_file()

    # 验证所有测试用例步骤均不使用多选模糊 expect_any（单一精确期望）
    for c in suite["cases"]:
        for st in c.get("steps", []):
            assert not st.get("expect_any"), f"{c['id']} 步骤 '{st['name']}' 存在模糊多选 expect_any: {st.get('expect_any')}"

    # 校验 2A18 用 develop 解锁，2B42 用 app 解锁
    cases_by_title = {c["title"]: c for c in suite["cases"]}
    c_2a18 = next(c for t, c in cases_by_title.items() if "0x2A18" in t and c["module"] == "0x2E")
    c_2b42 = next(c for t, c in cases_by_title.items() if "0x2B42" in t and c["module"] == "0x2E")
    assert any(s.get("security_access") == "develop" for s in c_2a18["steps"])
    assert any(s.get("security_access") == "app" for s in c_2b42["steps"])


@pytest.mark.skipif(not J02_Q.is_file(), reason="J02 questionnaire not present")
def test_cli_report_end_to_end_mock(tmp_path: Path):
    # Stage 1: plan
    rc1 = cli.main(["report", "plan", "--questionnaire", str(J02_Q), "--dir", str(tmp_path), "--project", "J02"])
    assert rc1 == 0

    # Stage 2: gen
    rc2 = cli.main(["report", "gen", "--dir", str(tmp_path), "--config", str(MOCK_CFG)])
    assert rc2 == 0

    # Stage 3: 连续跑两次（只跑 0x3E 服务，mock 驱动），验证追加到 runs/<ts>/ 且互不覆盖
    rc3a = cli.main(["report", "run", "--dir", str(tmp_path), "--config", str(MOCK_CFG),
                     "--modules", "0x3E"])
    rc3b = cli.main(["report", "run", "--dir", str(tmp_path), "--config", str(MOCK_CFG),
                     "--modules", "0x3E"])
    assert rc3a in (0, 1) and rc3b in (0, 1)

    for fname in ("01_test_items.yaml", "01_test_items.md", "02_testcases.yaml"):
        p = tmp_path / fname
        assert p.is_file() and p.stat().st_size > 0, f"缺少或为空：{fname}"

    run_dirs = sorted(d for d in (tmp_path / "runs").iterdir() if d.is_dir())
    assert len(run_dirs) == 2, f"两次运行应生成 2 个独立目录，实际：{run_dirs}"
    latest = run_dirs[-1]

    for fname in ("03_results.json", "run.log", "result.csv", "trace.blf",
                  "report.html", "report.xlsx", "report.md"):
        p = latest / fname
        assert p.is_file() and p.stat().st_size > 0, f"运行目录缺少或为空：{fname}"

    # 校验 JSON / HTML / Excel / MD 内容基本结构
    data = json.loads((latest / "03_results.json").read_text(encoding="utf-8"))
    assert data["meta"]["project"] == "J02"
    assert data["summary"]["total"] > 0

    html_text = (latest / "report.html").read_text(encoding="utf-8")
    assert "J02 UDS 诊断测试报告" in html_text

    md_text = (latest / "report.md").read_text(encoding="utf-8")
    assert "# J02 UDS 诊断测试报告" in md_text

    wb = openpyxl.load_workbook(latest / "report.xlsx")
    assert "Summary" in wb.sheetnames
    assert "Failed Items" in wb.sheetnames
    assert "All Cases" in wb.sheetnames
    wb.close()

    # 离线重渲染（支持传根目录自动定位最新 runs 子目录，也支持传具体运行目录）
    assert cli.main(["report", "render", "--dir", str(tmp_path)]) == 0
    assert cli.main(["report", "render", "--dir", str(latest)]) == 0


def test_sprmib_with_nrc78_iso14229_rule():
    """ISO 14229-1 §7.5.5: SPRMIB=1 若收到 NRC 0x78，必须返回最终肯定响应；未收到 0x78 必须无响应。"""
    from report.runner import _judge_step
    from uds import UdsResult

    step = {"name": "11 81 SPRMIB", "request": "1181", "expect_no_response": True}

    # 1. 未收 0x78 + 超时无响应 -> PASS
    v, _ = _judge_step(step, UdsResult(timeout=True, pendings=0), {})
    assert v == "PASS"

    # 2. 未收 0x78 + 收到 5101 -> FAIL（未抑制肯定响应）
    v, _ = _judge_step(step, UdsResult(response=bytes.fromhex("5101"), pendings=0), {})
    assert v == "FAIL"

    # 3. 收到 1 次 0x78 + 最终返回 5101 -> PASS（符合 ISO 14229-1）
    v, note = _judge_step(step, UdsResult(response=bytes.fromhex("5101"), pendings=1), {})
    assert v == "PASS" and "0x78" in note

    # 4. 收到 1 次 0x78 + 最终超时无响应 -> FAIL（违反 ISO 14229-1）
    v, _ = _judge_step(step, UdsResult(timeout=True, pendings=1), {})
    assert v == "FAIL"


def test_dem_snapshot_and_extdata_parsers():
    """验证 DEM 19 04 快照逐 DID 解码与 19 06 Rec01/Rec02 扩展数据解码。"""
    from report.dem_report import _parse_19_04_snapshot, _parse_19_06_extdata

    # 59 04 <DTC 3B> <Status 1B> <RecNum 01> <DidCnt 04>
    #   2B50(2B)=04B0  2B51(2B)=0000  2B52(3B)=001234  2B53(5B)=2612031030
    snap_hex = "59049B80182F0104" "2B5004B0" "2B510000" "2B52001234" "2B532612031030"
    sp = _parse_19_04_snapshot(bytes.fromhex(snap_hex))
    assert sp["dtc"] == "9B8018"
    assert sp["status"] == 0x2F
    assert sp["dids"] == {
        "2B50": "04B0",
        "2B51": "0000",
        "2B52": "001234",
        "2B53": "2612031030",
    }

    # 19 06 Rec01: Priority=0x03, Occurrence=0x02
    r1 = _parse_19_06_extdata(bytes.fromhex("59069B80182F010302"))
    assert r1["priority"] == 3 and r1["occurrence"] == 2 and r1["aging"] is None

    # 19 06 Rec02: Aging=0x01 + 7B mileage/time
    r2 = _parse_19_06_extdata(bytes.fromhex("59069B801828020100123400000000"))
    assert r2["aging"] == 1 and r2["occurrence"] is None

    # 19 06 FF (Rec01 + Rec02)
    rff = _parse_19_06_extdata(bytes.fromhex("59069B80182F010302022800123400000000"))
    assert rff["priority"] == 3 and rff["occurrence"] == 2 and rff["aging"] == 0x28

    # 22 2A0D Event 位图 (1-based: EventId=38 -> byte 4, bit 5 = 0x20)
    from report.dem_report import (
        _build_j02_bdu_tiinfo,
        _build_j02_diagnose01,
        _check_event_bit,
        _ec_payload_except,
    )
    assert _check_event_bit(bytes.fromhex("622A0D000000002000"), 38) is True
    assert _check_event_bit(bytes.fromhex("622A0D000000000000"), 38) is False

    # 2E 2A82 单项 EC 置 0 其余置 1
    ec2_off = _ec_payload_except(2)
    assert len(ec2_off) == 64 and ec2_off[4:6] == "00" and ec2_off[0:4] == "0101" and ec2_off[6:8] == "01"

    # CAN 0x6B2 (里程) & 0x630 (日期时间) 帧构造
    f_odo, exp_odo = _build_j02_diagnose01(0x012345)
    assert len(f_odo) == 8 and exp_odo == "012345" and f_odo[1:4] == bytes([0x45, 0x23, 0x01])
    f_ti, exp_ti = _build_j02_bdu_tiinfo(2026, 12, 3, 10, 20, 30)
    assert len(f_ti) == 8 and len(exp_ti) == 10 and (f_ti[0] & 0x7F) == 26

    # J02 iBRS_01 (0xA0, 16B) 车速帧 + CRC8-H2F 校验
    from report.can_sim import DEFAULT_J02_IBRS01_KF, build_j02_ibrs_01_frame, crc8_h2f
    f_spd = build_j02_ibrs_01_frame(50.0, counter=3)
    assert len(f_spd) == 16
    assert (f_spd[1] & 0x0F) == 3 and ((f_spd[1] >> 4) & 0x03) == 1
    assert (f_spd[6] | ((f_spd[7] & 0x7F) << 8)) == 5000
    assert f_spd[0] == crc8_h2f(f_spd, 3, crc_index=0, kf=DEFAULT_J02_IBRS01_KF)


def test_dem_rx_config_driven_layouts():
    """RX：19 06 Rec01=[Occ,Aging,Aged] 与 0x0601/0x15A2 字段期望、CRC8-H1D 数据驱动解析。"""
    from report.dem_report import (
        CRC8_H1D_TABLE,
        _parse_19_06_extdata,
        compute_expected_snapshot_fields,
        crc8_h1d,
        resolve_extdata_records,
        resolve_field_record,
        resolve_snapshot_dids,
    )

    cfg = {
        "dem": {
            "extdata_records": {"01": {"length": 3, "fields": {"occurrence": 0, "aging": 1, "aged": 2}}},
            "snapshot_dids": {
                "15A0": {"name": "事件优先级", "length": 1},
                "0601": {"name": "里程", "length": 6, "fields": [
                    {"role": "odo_scale", "offset": 0, "length": 1, "value": 1},
                    {"role": "odo_upper", "offset": 1, "length": 1},
                    {"role": "odo_lower", "offset": 2, "length": 2},
                ]},
                "15A2": {"name": "环境数据", "length": 20, "fields": [
                    {"role": "runtime_upper", "offset": 7, "length": 1},
                    {"role": "runtime_lower", "offset": 8, "length": 2},
                ]},
            },
        }
    }

    ext = resolve_extdata_records(cfg)
    assert resolve_field_record(ext, "occurrence") == 1 and resolve_field_record(ext, "aging") == 1

    # 59 06 33 00 09 2F 01 01 01 00 -> Rec01 occurrence=1 aging=1 aged=0
    r = _parse_19_06_extdata(bytes.fromhex("59063300092F01010100"), ext)
    assert r["occurrence"] == 1 and r["aging"] == 1 and r["priority"] is None
    assert r["record_fields"][1] == {"occurrence": 1, "aging": 1, "aged": 0}
    r2 = _parse_19_06_extdata(bytes.fromhex("59063300092F01020100"), ext)
    assert r2["occurrence"] == 2 and r2["aging"] == 1

    snap = resolve_snapshot_dids(cfg)
    assert snap["0601"]["length"] == 6 and snap["15A2"]["length"] == 20
    exp = compute_expected_snapshot_fields(snap, {"odo_km": 74565.0, "engine_on": "10:20:30"})
    # 74565 km -> raw 745650 = 0x0B60B2；运行 37230s = 0x916E
    assert exp["0601"] == [(0, "01", "odo_scale"), (1, "0B", "odo_upper"), (2, "60B2", "odo_lower")]
    assert exp["15A2"] == [(7, "00", "runtime_upper"), (8, "916E", "runtime_lower")]

    exp2 = compute_expected_snapshot_fields(snap, {"odo_km": 344865.0, "engine_on": "14:35:45"})
    assert exp2["0601"][2] == (2, "9F4A", "odo_lower")  # 3448650 = 0x349F4A
    assert exp2["15A2"][1] == (8, "CD41", "runtime_lower")  # 52545 = 0xCD41

    # CRC8-H1D 表与 RX NetCom_CRC.cpp 前 4 项一致（poly 0x1D, MSB-first）
    assert CRC8_H1D_TABLE[:4] == (0x00, 0x1D, 0x3A, 0x27)
    # crc 字节自身被跳过：任意改写被跳过字节不影响结果
    buf = bytearray.fromhex("0000000000C00100")
    c1 = crc8_h1d(buf, 0x34E, init=0x77, crc_index=7)
    buf[7] = 0xFF
    assert crc8_h1d(buf, 0x34E, init=0x77, crc_index=7) == c1


def test_dem_plan_generates_debounce_and_aging(tmp_path: Path):
    """验证 DEM plan 能解析 Dem_Cfg_Deb.h 并生成 Debounce / Snapshot / ExtData / Aging 9 大模块。"""
    from report.dem_report import plan_dem_report

    cfg_dir = tmp_path / "cfg"
    dem_dir = tmp_path / "dem"
    out_dir = tmp_path / "out"
    cfg_dir.mkdir()
    dem_dir.mkdir()

    (cfg_dir / "dtc_map.yaml").write_text(
        "0x9B8017: DemDTC_OverVoltage\n0x9B8020: DemDTC_CamLost\n", encoding="utf-8"
    )
    (cfg_dir / "proj.yaml").write_text("diagnostic: {}\n", encoding="utf-8")
    (dem_dir / "Dem_Cfg_EventId.h").write_text(
        "#define DemConf_DemEventParameter_EvOverVolt 10u\n"
        "#define DemConf_DemEventParameter_EvCamLost 20u\n",
        encoding="utf-8",
    )
    (dem_dir / "Dem_Cfg_DtcId.h").write_text(
        "const uint16 Dem_MapDtcIdToEventId_DemDTC_OverVoltage[] = { DemConf_DemEventParameter_EvOverVolt };\n"
        "const uint16 Dem_MapDtcIdToEventId_DemDTC_CamLost[] = { DemConf_DemEventParameter_EvCamLost };\n",
        encoding="utf-8",
    )
    (dem_dir / "Dem_Cfg_EnableCondition.h").write_text(
        "#define DemConf_DemEnableCondition_EC_Bus 0u\n", encoding="utf-8"
    )
    (dem_dir / "Dem_Cfg_Deb.h").write_text(
        "DEM_DEBCOUNTERBASECLASS_CALIB_INIT(-5, 5, 1, -1)\n"
        "#define DEM_DEBPARAMCLASS_IDX_DEBCNTBAS_EVCAMLOST 0u\n",
        encoding="utf-8",
    )
    (dem_dir / "Dem_Cfg_Events_DataStructures.c").write_text(
        "\t{ 40u }, /* EvCamLost */\n",
        encoding="utf-8",
    )

    yp, mp, plan = plan_dem_report(dem_dir, cfg_dir / "proj.yaml", out_dir, project="J02")
    assert yp.is_file() and mp.is_file()
    kinds = {it["kind"] for it in plan["items"]}
    assert {"debounce_counter", "snapshot_19_04", "extdata_19_06", "aging_reset_cycle"}.issubset(kinds)
    deb_item = next(it for it in plan["items"] if it["kind"] == "debounce_counter")
    assert deb_item["params"]["deb_max"] == 5 and deb_item["params"]["dtc_code"] == "9B8020"
    aging_item = next(it for it in plan["items"] if it["kind"] == "aging_reset_cycle")
    assert aging_item["params"]["aging_threshold"] == 40
    ov_item = next(it for it in plan["items"] if it["kind"] == "dtc_inject_cycle" and it["params"]["dtc_code"] == "9B8017")
    assert ov_item["enabled"] is True and ov_item["skip_reason"] == ""


def test_rx_prog_only_rids_and_data_driven_nrc12_and_s3(tmp_path: Path):
    """RX 问卷：编程专用 RID 不在扩展会话正向启用、0x31 NRC12 用存在 RID、S3 用 27 01、extdata hex 键解析。"""
    from report.dem_cfg import resolve_extdata_records
    from report.dem_planner import _load_config

    rx_xlsx = REPO_ROOT / "tools/autosar_gen/Dcm_AutoGen/UDS_Diagnostic_Questionnaire/RX/UDS_Diagnostic_Questionnaire_RX.xlsx"
    rx_cfg = REPO_ROOT / "tools/DiagnosticTester/configs/rx/rx_cx.yaml"
    yaml_p, _, plan = plan_from_questionnaire(rx_xlsx, tmp_path, project="RX")
    items = plan["items"]

    # 1. 编程专用 RID (F001 / FF00 / FF01)：扩展会话校验 7F3131，正向默认跳过且 unlock=boot
    for rid in ("F001", "FF00", "FF01"):
        ext_rej = [it for it in items if it["module"] == "0x31" and f"RID 0x{rid} (Ext=N, Prog=Y)" == it["ref"]]
        assert len(ext_rej) == 1 and ext_rej[0]["enabled"] is True
        assert any(s.get("expect") == "7F3131" for s in ext_rej[0]["params"]["steps"])
        assert not any(it["ref"] == f"RID 0x{rid} (Locked=N)" for it in items)
        pos = [it for it in items if it["kind"] == "rid_execute" and it["params"]["rid"] == rid]
        assert len(pos) == 1 and pos[0]["enabled"] is False and pos[0]["params"]["unlock"] == "boot"

    # 2. 0x31 NRC 0x12 使用 RX 存在且扩展会话无锁的 RID 0xF002
    nrc12 = next(it for it in items if it["ref"] == "0x31 NRC 12")
    assert any(s.get("request") == "317FF002" for s in nrc12["params"]["steps"])

    # 3. 生成用例后，S3 超时校验发送 2701 而非硬编码 2703
    _, cases_doc = generate_testcases(tmp_path, rx_cfg)
    s3_case = next(c for c in cases_doc["cases"] if c["kind"] == "s3_timeout_check")
    assert any(s.get("request") == "2701" for s in s3_case["steps"])
    assert not any(s.get("request") == "2703" for s in s3_case["steps"])

    # 4. extdata_records 十六进制键解析 & 非法键报错；缺失 config 抛错
    ext = resolve_extdata_records({"dem": {"extdata_records": {"0A": {"length": 2, "fields": {"occurrence": 0}}}}})
    assert 0x0A in ext
    with pytest.raises(ValueError):
        resolve_extdata_records({"dem": {"extdata_records": {"ZZ": {"length": 1, "fields": {}}}}})
    with pytest.raises(FileNotFoundError):
        _load_config(tmp_path / "missing.yaml")

    # 5. 报告渲染包含前置/收尾所有步骤（含 is_check=False 的 10 03 / 10 01 与安全解锁期望 67 02）
    from report.renderer import _case_frame_lines
    reqs, exps, resps = _case_frame_lines({
        "steps": [
            {"request": "1003", "expect": "5003", "response": "5003003200C8", "is_check": False},
            {"request": "2701+2702", "expect": "", "response": "6702", "is_check": False},
            {"request": "3101F00100000000", "expect": "7F3131", "response": "7101F00100", "is_check": True},
            {"request": "1001", "expect": "5001", "response": "5001003200C8", "is_check": False},
        ]
    })
    assert reqs == ["10 03", "27 01+2702", "31 01 F0 01 00 00 00 00", "10 01"]
    assert exps == ["50 03", "67 02", "7F 31 31", "50 01"]
    assert resps == ["50 03 00 32 00 C8", "67 02", "71 01 F0 01 00", "50 01 00 32 00 C8"]



