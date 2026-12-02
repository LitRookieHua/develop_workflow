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

    # 11 01, 11 02, 11 81, 10 02, NVM 持久性复位均 exec_order >= 890（末尾执行）且默认启用
    late_items = [x for x in items if x["exec_order"] >= 890]
    assert len(late_items) == 5
    assert all(x["enabled"] for x in late_items)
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

