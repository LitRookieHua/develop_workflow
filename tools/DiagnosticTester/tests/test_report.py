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
    assert ov_item["enabled"] is False


