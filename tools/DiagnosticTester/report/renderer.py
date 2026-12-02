"""阶段 3b（report render）：从 03_results.json 渲染 HTML / Excel / Markdown 三格式诊断测试报告。"""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .planner import CATEGORY_LABELS, MODULE_LABELS, service_sort_key


def _sw_version_summary(meta: dict[str, Any]) -> str:
    """拼装报告顶部醒目的软件版本摘要（优先显示手工 --sw-version + ECU 自动读取的软件版本 DID）。"""
    parts = []
    if meta.get("sw_version"):
        parts.append(str(meta["sw_version"]))
    ecu = meta.get("ecu_info") or {}
    for key_prefix, tag in (
        ("0xF289", "MCU编译时间"),
        ("0xF195", "供应商SW"),
        ("0xF189", "AppSW"),
        ("0xF180", "BootSW"),
    ):
        for k, v in ecu.items():
            if k.startswith(key_prefix) and v:
                parts.append(f"{tag}:{v}")
                break
    return " / ".join(parts) if parts else "N/A"


def _render_markdown(data: dict[str, Any]) -> str:
    meta = data["meta"]
    summary = data["summary"]
    env = meta.get("environment", {})
    ecu = meta.get("ecu_info", {})
    cases = data.get("cases", [])
    sw_summary = _sw_version_summary(meta)

    lines = [
        f"# {meta.get('project', 'ECU')} UDS 诊断测试报告",
        "",
        "## 一、基础信息与测试环境",
        "",
        "| 项目 | 内容 |",
        "| :--- | :--- |",
        f"| 项目名称 | **{meta.get('project', '')}** |",
        f"| 软件版本 | `{sw_summary}` |",
        f"| 诊断问卷 | `{meta.get('questionnaire_file', '')}`（版本 `{meta.get('questionnaire_version', 'N/A')}`） |",
        f"| 执行时间 | {meta.get('executed_at', '')}（耗时 {meta.get('duration_s', 0)}s） |",
        f"| CAN 设备 | `{env.get('device', '')}` ch{env.get('channel', 0)} ({'CAN FD' if env.get('fd') else 'CAN'}, {env.get('baudrate', '')}/{env.get('data_baudrate', '')}) |",
        f"| 诊断寻址 | Req `{env.get('request_id', '')}` / Resp `{env.get('response_id', '')}` / Func `{env.get('functional_id', '')}` |",
        f"| 原始取证 | 同目录 `run.log` / `result.csv` / `trace.blf` |",
    ]
    for k, v in ecu.items():
        lines.append(f"| ECU {k} | `{v}` |")

    lines.extend([
        "",
        "## 二、执行汇总",
        "",
        f"- **总计**：{summary['total']} 项 ｜ **执行**：{summary['executed']} 项 ｜ "
        f"**PASS**：{summary['pass']} ｜ **FAIL**：{summary['fail']} ｜ "
        f"**TIMEOUT**：{summary['timeout']} ｜ **SKIP**：{summary['skip']} ｜ "
        f"**通过率**：**{summary['pass_rate']}%**",
        "",
        "| 模块 | 总计 | PASS | FAIL | TIMEOUT | SKIP |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ])
    for m in summary.get("modules", []):
        lines.append(f"| {m['label']} | {m['total']} | {m['pass']} | {m['fail']} | {m['timeout']} | {m['skip']} |")

    failed = [c for c in cases if c["verdict"] in ("FAIL", "TIMEOUT")]
    lines.extend(["", f"## 三、失败 / 超时项清单（{len(failed)} 项）", ""])
    if not failed:
        lines.append("> 全部已执行测试项均通过，无失败或超时项。")
    else:
        lines.append("| 编号 | 模块 | 测试项 | 结果 | 请求 | 期望 | 实际响应 | 说明 |")
        lines.append("| :---: | :--- | :--- | :---: | :--- | :--- | :--- | :--- |")
        for c in failed:
            lines.append(
                f"| {c['id']} | {MODULE_LABELS.get(c['module'], c['module'])} | {c['title']} | "
                f"**{c['verdict']}** | `{c.get('summary_req', '')}` | `{c.get('summary_expect', '')}` | "
                f"`{c.get('summary_resp', '')}` | {c.get('summary_note', '')} |"
            )

    lines.extend(["", "## 四、分模块测试明细", ""])
    by_mod: dict[str, list[dict[str, Any]]] = {}
    for c in cases:
        by_mod.setdefault(c["module"], []).append(c)

    for mod in sorted(by_mod.keys(), key=service_sort_key):
        m_cases = by_mod[mod]
        lines.append(f"### {MODULE_LABELS.get(mod, mod)}")
        lines.append("")
        lines.append("| 编号 | 类型 | 测试项 | 结果 | 请求 | 实际响应 | 解析/说明 | 耗时(ms) |")
        lines.append("| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: |")
        for c in m_cases:
            resp = c.get("summary_resp", "")
            if len(resp) > 36:
                resp = resp[:36] + "..."
            note = c.get("summary_note") or c.get("summary_decoded") or c.get("skip_reason") or ""
            cat_lbl = CATEGORY_LABELS.get(c.get("category", ""), c.get("category", ""))
            lines.append(
                f"| {c['id']} | {cat_lbl} | {c['title']} | **{c['verdict']}** | "
                f"`{c.get('summary_req', '')}` | `{resp}` | {note} | {c.get('elapsed_ms', 0)} |"
            )
        lines.append("")

    return "\n".join(lines)


def _render_html(data: dict[str, Any]) -> str:
    meta = data["meta"]
    summary = data["summary"]
    env = meta.get("environment", {})
    ecu = meta.get("ecu_info", {})
    cases = data.get("cases", [])

    def esc(s: Any) -> str:
        return html.escape(str(s) if s is not None else "")

    ecu_rows = "".join(
        f"<tr><th>{esc(k)}</th><td><code>{esc(v)}</code></td></tr>"
        for k, v in ecu.items()
    )

    mod_rows = ""
    for m in summary.get("modules", []):
        ex = m["total"] - m["skip"]
        rate = f"{(m['pass'] / ex * 100):.1f}%" if ex > 0 else "N/A"
        mod_rows += (
            f"<tr><td>{esc(m['label'])}</td><td>{m['total']}</td>"
            f"<td class='v-pass'>{m['pass']}</td><td class='v-fail'>{m['fail']}</td>"
            f"<td class='v-timeout'>{m['timeout']}</td><td class='v-skip'>{m['skip']}</td>"
            f"<td><strong>{rate}</strong></td></tr>"
        )

    by_mod: dict[str, list[dict[str, Any]]] = {}
    for c in cases:
        by_mod.setdefault(c["module"], []).append(c)

    sections_html = ""
    for mod in sorted(by_mod.keys(), key=service_sort_key):
        m_cases = by_mod[mod]
        rows = ""
        for c in m_cases:
            v = c["verdict"]
            v_cls = f"badge-{v.lower()}"
            resp_full = c.get("summary_resp", "")
            resp_disp = resp_full if len(resp_full) <= 44 else resp_full[:44] + "…"
            note = c.get("summary_note") or c.get("summary_decoded") or c.get("skip_reason") or ""
            cat_lbl = CATEGORY_LABELS.get(c.get("category", ""), c.get("category", ""))
            rows += (
                f"<tr class='case-row' data-verdict='{esc(v)}'>"
                f"<td><code>{esc(c['id'])}</code></td>"
                f"<td><span class='cat-tag'>{esc(cat_lbl)}</span></td>"
                f"<td>{esc(c['title'])}<div class='ref'>{esc(c.get('ref', ''))}</div></td>"
                f"<td><span class='badge {v_cls}'>{esc(v)}</span></td>"
                f"<td><code>{esc(c.get('summary_req', ''))}</code></td>"
                f"<td><code>{esc(c.get('summary_expect', ''))}</code></td>"
                f"<td title='{esc(resp_full)}'><code>{esc(resp_disp)}</code></td>"
                f"<td>{esc(note)}</td>"
                f"<td class='num'>{c.get('elapsed_ms', 0)}</td>"
                f"</tr>"
            )
        label = MODULE_LABELS.get(mod, mod)
        sections_html += (
            f"<details class='mod-card' open>"
            f"<summary><span>{esc(label)}</span><span class='cnt'>{len(m_cases)} 项</span></summary>"
            f"<table class='detail-tbl'><thead><tr>"
            f"<th>编号</th><th>类型</th><th>测试项</th><th>结果</th><th>请求</th><th>期望</th><th>实际响应</th><th>解析 / 说明</th><th>耗时(ms)</th>"
            f"</tr></thead><tbody>{rows}</tbody></table></details>"
        )

    rate = summary["pass_rate"]
    bar_color = "#16a34a" if summary["fail"] == 0 and summary["timeout"] == 0 else ("#d97706" if rate >= 80 else "#dc2626")

    sw_summary = _sw_version_summary(meta)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{esc(meta.get('project', 'ECU'))} 诊断测试报告</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif; margin: 0; background: #f8fafc; color: #0f172a; }}
  .wrap {{ max-width: 1360px; margin: 0 auto; padding: 24px; }}
  h1 {{ margin: 0 0 8px; font-size: 24px; }}
  .sub {{ color: #475569; font-size: 13px; margin-bottom: 20px; }}
  .cards {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; margin-bottom: 18px; }}
  .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px 16px; }}
  .card .k {{ font-size: 12px; color: #64748b; }}
  .card .v {{ font-size: 24px; font-weight: 700; margin-top: 4px; }}
  .bar-bg {{ background: #e2e8f0; border-radius: 999px; height: 10px; overflow: hidden; margin-bottom: 20px; }}
  .bar-fg {{ height: 100%; background: {bar_color}; width: {rate}%; }}
  .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 20px; }}
  .box {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px 16px; }}
  .box h2 {{ font-size: 15px; margin: 0 0 10px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ border-bottom: 1px solid #e2e8f0; padding: 7px 8px; text-align: left; vertical-align: top; }}
  th {{ background: #f1f5f9; color: #334155; font-weight: 600; }}
  code {{ font-family: Consolas, "Courier New", monospace; font-size: 12px; background: #f1f5f9; padding: 1px 4px; border-radius: 4px; }}
  .ref {{ font-size: 11px; color: #64748b; margin-top: 2px; }}
  .filters {{ margin: 16px 0; display: flex; gap: 8px; }}
  .filters button {{ border: 1px solid #cbd5e1; background: #fff; padding: 6px 14px; border-radius: 6px; cursor: pointer; font-size: 13px; }}
  .filters button.active {{ background: #0f172a; color: #fff; border-color: #0f172a; }}
  .mod-card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; margin-bottom: 14px; overflow: hidden; }}
  .mod-card summary {{ padding: 12px 16px; font-weight: 600; cursor: pointer; background: #f8fafc; display: flex; justify-content: space-between; }}
  .mod-card summary .cnt {{ color: #64748b; font-weight: 400; font-size: 12px; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; }}
  .cat-tag {{ display: inline-block; padding: 2px 6px; border-radius: 4px; font-size: 11px; background: #e0f2fe; color: #0369a1; white-space: nowrap; }}
  .badge-pass {{ background: #dcfce7; color: #166534; }}
  .badge-fail {{ background: #fee2e2; color: #991b1b; }}
  .badge-timeout {{ background: #fef3c7; color: #92400e; }}
  .badge-skip {{ background: #e2e8f0; color: #475569; }}
  .v-pass {{ color: #16a34a; font-weight: 600; }}
  .v-fail {{ color: #dc2626; font-weight: 600; }}
  .v-timeout {{ color: #d97706; font-weight: 600; }}
  .v-skip {{ color: #64748b; }}
  .num {{ text-align: right; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>{esc(meta.get('project', 'ECU'))} UDS 诊断测试报告</h1>
  <div class="sub">
    软件版本：<code>{esc(sw_summary)}</code> ｜
    问卷：{esc(meta.get('questionnaire_file', ''))}（{esc(meta.get('questionnaire_version', 'N/A'))}） ｜
    执行时间：{esc(meta.get('executed_at', ''))} ｜ 总耗时：{meta.get('duration_s', 0)}s ｜
    原始日志：<code>run.log</code> / <code>result.csv</code> / <code>trace.blf</code>
  </div>

  <div class="cards">
    <div class="card"><div class="k">总测试项</div><div class="v">{summary['total']}</div></div>
    <div class="card"><div class="k">PASS</div><div class="v v-pass">{summary['pass']}</div></div>
    <div class="card"><div class="k">FAIL</div><div class="v v-fail">{summary['fail']}</div></div>
    <div class="card"><div class="k">TIMEOUT</div><div class="v v-timeout">{summary['timeout']}</div></div>
    <div class="card"><div class="k">SKIP</div><div class="v v-skip">{summary['skip']}</div></div>
    <div class="card"><div class="k">通过率</div><div class="v">{rate}%</div></div>
  </div>
  <div class="bar-bg"><div class="bar-fg"></div></div>

  <div class="grid2">
    <div class="box">
      <h2>测试环境与被测 ECU 信息</h2>
      <table>
        <tr><th>CAN 设备</th><td><code>{esc(env.get('device', ''))}</code> ch{env.get('channel', 0)} ({'CAN FD' if env.get('fd') else 'CAN'}, {env.get('baudrate', '')}/{env.get('data_baudrate', '')})</td></tr>
        <tr><th>诊断寻址</th><td>Req <code>{esc(env.get('request_id', ''))}</code> / Resp <code>{esc(env.get('response_id', ''))}</code> / Func <code>{esc(env.get('functional_id', ''))}</code></td></tr>
        {ecu_rows}
      </table>
    </div>
    <div class="box">
      <h2>分模块统计</h2>
      <table>
        <thead><tr><th>模块</th><th>总计</th><th>PASS</th><th>FAIL</th><th>TIMEOUT</th><th>SKIP</th><th>通过率</th></tr></thead>
        <tbody>{mod_rows}</tbody>
      </table>
    </div>
  </div>

  <div class="filters">
    <button class="active" onclick="filterCases('ALL', this)">全部 ({summary['total']})</button>
    <button onclick="filterCases('FAIL', this)">仅看 FAIL ({summary['fail']})</button>
    <button onclick="filterCases('TIMEOUT', this)">仅看 TIMEOUT ({summary['timeout']})</button>
    <button onclick="filterCases('PASS', this)">仅看 PASS ({summary['pass']})</button>
    <button onclick="filterCases('SKIP', this)">仅看 SKIP ({summary['skip']})</button>
  </div>

  {sections_html}
</div>
<script>
function filterCases(v, btn) {{
  document.querySelectorAll('.filters button').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('.case-row').forEach(tr => {{
    tr.style.display = (v === 'ALL' || tr.dataset.verdict === v) ? '' : 'none';
  }});
}}
</script>
</body>
</html>
"""


def _render_excel(data: dict[str, Any], out_path: Path):
    wb = openpyxl.Workbook()
    meta = data["meta"]
    summary = data["summary"]
    env = meta.get("environment", {})
    ecu = meta.get("ecu_info", {})
    cases = data.get("cases", [])

    hdr_fill = PatternFill("solid", fgColor="1E293B")
    hdr_font = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Microsoft YaHei", size=10)
    bold_font = Font(name="Microsoft YaHei", size=10, bold=True)
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    verdict_fills = {
        "PASS": PatternFill("solid", fgColor="DCFCE7"),
        "FAIL": PatternFill("solid", fgColor="FEE2E2"),
        "TIMEOUT": PatternFill("solid", fgColor="FEF3C7"),
        "SKIP": PatternFill("solid", fgColor="E2E8F0"),
    }

    def style_table(ws, header_row: int, widths: list[int]):
        ws.freeze_panes = ws.cell(header_row + 1, 1)
        for ci, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(ci)].width = w
            c = ws.cell(header_row, ci)
            c.fill = hdr_fill
            c.font = hdr_font
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = border
        for row in ws.iter_rows(min_row=header_row + 1, max_row=ws.max_row, max_col=len(widths)):
            for cell in row:
                cell.font = body_font
                cell.border = border
                cell.alignment = Alignment(vertical="center", wrap_text=True)

    # Sheet 1: Summary
    ws_sum = wb.active
    ws_sum.title = "Summary"
    ws_sum.append([f"{meta.get('project', 'ECU')} UDS 诊断测试报告汇总"])
    ws_sum["A1"].font = Font(name="Microsoft YaHei", size=14, bold=True)
    ws_sum.append([])

    info_rows = [
        ("项目名称", meta.get("project", "")),
        ("软件版本", _sw_version_summary(meta)),
        ("诊断问卷", f"{meta.get('questionnaire_file', '')} ({meta.get('questionnaire_version', 'N/A')})"),
        ("执行时间", f"{meta.get('executed_at', '')} (耗时 {meta.get('duration_s', 0)}s)"),
        ("CAN 设备", f"{env.get('device', '')} ch{env.get('channel', 0)} ({'CAN FD' if env.get('fd') else 'CAN'}, {env.get('baudrate', '')}/{env.get('data_baudrate', '')})"),
        ("诊断寻址", f"Req={env.get('request_id', '')} / Resp={env.get('response_id', '')} / Func={env.get('functional_id', '')}"),
        ("总体统计", f"总计 {summary['total']} | 执行 {summary['executed']} | PASS {summary['pass']} | FAIL {summary['fail']} | TIMEOUT {summary['timeout']} | SKIP {summary['skip']} | 通过率 {summary['pass_rate']}%"),
    ]
    for k, v in ecu.items():
        info_rows.append((f"ECU {k}", v))

    for k, v in info_rows:
        ws_sum.append([k, v])
        r = ws_sum.max_row
        ws_sum.cell(r, 1).font = bold_font
        ws_sum.cell(r, 2).font = body_font

    ws_sum.append([])
    mod_hdr_row = ws_sum.max_row + 1
    ws_sum.append(["模块", "总计", "PASS", "FAIL", "TIMEOUT", "SKIP", "通过率"])
    for m in summary.get("modules", []):
        ex = m["total"] - m["skip"]
        rate = f"{(m['pass'] / ex * 100):.1f}%" if ex > 0 else "N/A"
        ws_sum.append([m["label"], m["total"], m["pass"], m["fail"], m["timeout"], m["skip"], rate])
    style_table(ws_sum, mod_hdr_row, [36, 10, 10, 10, 12, 10, 12])

    # Sheet 2: Failed Items
    ws_fail = wb.create_sheet("Failed Items")
    fail_hdr = ["编号", "模块", "测试项", "问卷依据", "结果", "请求", "期望", "实际响应", "NRC", "说明", "耗时(ms)"]
    ws_fail.append(fail_hdr)
    for c in cases:
        if c["verdict"] not in ("FAIL", "TIMEOUT"):
            continue
        ws_fail.append([
            c["id"], MODULE_LABELS.get(c["module"], c["module"]), c["title"], c.get("ref", ""),
            c["verdict"], c.get("summary_req", ""), c.get("summary_expect", ""),
            c.get("summary_resp", ""), c.get("summary_nrc", ""),
            c.get("summary_note", ""), c.get("elapsed_ms", 0),
        ])
        ws_fail.cell(ws_fail.max_row, 5).fill = verdict_fills.get(c["verdict"], PatternFill())
    style_table(ws_fail, 1, [10, 24, 38, 24, 10, 22, 22, 28, 10, 32, 10])

    # Sheet 3: All Cases
    ws_all = wb.create_sheet("All Cases")
    all_hdr = ["编号", "模块", "测试项", "问卷依据", "结果", "请求", "期望", "实际响应", "解析 / 说明", "耗时(ms)"]
    ws_all.append(all_hdr)
    for c in cases:
        note = c.get("summary_note") or c.get("summary_decoded") or c.get("skip_reason") or ""
        ws_all.append([
            c["id"], MODULE_LABELS.get(c["module"], c["module"]), c["title"], c.get("ref", ""),
            c["verdict"], c.get("summary_req", ""), c.get("summary_expect", ""),
            c.get("summary_resp", ""), note, c.get("elapsed_ms", 0),
        ])
        ws_all.cell(ws_all.max_row, 5).fill = verdict_fills.get(c["verdict"], PatternFill())
    style_table(ws_all, 1, [10, 24, 40, 24, 10, 22, 22, 30, 34, 10])

    # Per-module sheets
    by_mod: dict[str, list[dict[str, Any]]] = {}
    for c in cases:
        by_mod.setdefault(c["module"], []).append(c)
    for mod in sorted(by_mod.keys(), key=service_sort_key):
        m_cases = by_mod[mod]
        ws_m = wb.create_sheet(mod[:31])
        ws_m.append(["编号", "类型", "测试项", "问卷依据", "结果", "请求", "期望", "实际响应", "解析 / 说明", "耗时(ms)"])
        for c in m_cases:
            note = c.get("summary_note") or c.get("summary_decoded") or c.get("skip_reason") or ""
            cat_lbl = CATEGORY_LABELS.get(c.get("category", ""), c.get("category", ""))
            ws_m.append([
                c["id"], cat_lbl, c["title"], c.get("ref", ""), c["verdict"],
                c.get("summary_req", ""), c.get("summary_expect", ""),
                c.get("summary_resp", ""), note, c.get("elapsed_ms", 0),
            ])
            ws_m.cell(ws_m.max_row, 5).fill = verdict_fills.get(c["verdict"], PatternFill())
        style_table(ws_m, 1, [10, 14, 42, 24, 10, 22, 22, 30, 34, 10])

    wb.save(out_path)


def _resolve_results_dir(target_dir: str | Path) -> Path:
    """支持传入具体运行目录 (<dir>/runs/<ts>) 或报告根目录 (<dir>，自动取最新一次 runs 子目录)。"""
    p = Path(target_dir).resolve()
    if (p / "03_results.json").is_file():
        return p
    runs_dir = p / "runs"
    if runs_dir.is_dir():
        candidates = sorted(
            (d for d in runs_dir.iterdir() if d.is_dir() and (d / "03_results.json").is_file()),
            key=lambda d: d.name,
        )
        if candidates:
            return candidates[-1]
    raise FileNotFoundError(f"未找到执行结果文件 03_results.json：{p}（请先运行 report run）")


def render_reports(report_dir: str | Path) -> tuple[Path, Path, Path]:
    """阶段 3b 入口：读取 03_results.json -> 生成 report.html / report.xlsx / report.md。"""
    out = _resolve_results_dir(report_dir)
    res_path = out / "03_results.json"

    data = json.loads(res_path.read_text(encoding="utf-8"))
    html_path = out / "report.html"
    xlsx_path = out / "report.xlsx"
    md_path = out / "report.md"

    html_path.write_text(_render_html(data), encoding="utf-8")
    _render_excel(data, xlsx_path)
    md_path.write_text(_render_markdown(data), encoding="utf-8")

    return html_path, xlsx_path, md_path
