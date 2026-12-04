"""DEM 阶段 1（report dem-plan）：从 Dem_Cfg 头文件与 dtc_map 生成 01_dem_items.yaml/.md。"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from .dem_cfg import (
    DEM_CATEGORY_LABELS,
    DEM_CATEGORY_ORDER,
    DEM_MODULE_LABELS,
    DEM_MODULE_ORDER,
    parse_dem_cfg,
    resolve_extdata_records,
    resolve_field_record,
    resolve_snapshot_dids,
)


def _load_config(config_path: str | Path) -> dict[str, Any]:
    path = Path(config_path)
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Invalid DEM config YAML (expected mapping): {path}")
    return data


def _render_dem_items_markdown(plan: dict[str, Any]) -> str:
    meta = plan["meta"]
    items = plan["items"]
    lines = [
        f"# {meta['project']} DEM 诊断测试项目清单（阶段 1 · 参考 DCM 分模块单表格式）",
        "",
        f"- **数据源**：`{meta['questionnaire_file']}`（`{meta['questionnaire_version']}`）",
        f"- **生成时间**：{meta['created_at']}",
        f"- **项目统计**：共 **{meta['summary']['total']}** 项（默认启用 **{meta['summary']['enabled']}** 项，默认跳过 **{meta['summary']['disabled']}** 项）",
        "",
        "> 审阅说明：如需增删或开关测试项，直接修改同目录下的 `01_dem_items.yaml`（改 `enabled: true/false`），然后运行 `report dem-run`。",
        "> 执行说明：测试全程在 Dem Debug Mode (`2E 2A80 01`) 隔离态下执行，结束时无论通过或异常均自动执行 `2E 2A80 00` + `14 FF FF FF` + `10 01` 恢复现场。",
        "",
    ]

    by_mod: dict[str, list[dict[str, Any]]] = {}
    for it in items:
        by_mod.setdefault(it["module"], []).append(it)
    ordered_mods = [m for m in DEM_MODULE_ORDER if m in by_mod]

    lines.append("## 按模块汇总")
    lines.append("")
    lines.append("| DEM 模块 | 总计 | NRC | 正向 | 门控 | 联动 | 持久性 | 启用 | 跳过 |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for mod in ordered_mods:
        m_items = by_mod[mod]
        cnt = {c: sum(1 for x in m_items if x.get("category") == c) for c in DEM_CATEGORY_ORDER}
        en = sum(1 for x in m_items if x["enabled"])
        lines.append(
            f"| {DEM_MODULE_LABELS.get(mod, mod)} | {len(m_items)} | "
            f"{cnt['nrc']} | {cnt['positive']} | {cnt['gating']} | {cnt['linkage']} | {cnt['persistence']} | "
            f"{en} | {len(m_items) - en} |"
        )
    lines.append("")

    for mod in ordered_mods:
        m_items = by_mod[mod]
        lines.append(f"## {DEM_MODULE_LABELS.get(mod, mod)}（{len(m_items)} 项）")
        lines.append("")
        lines.append("| 编号 | 类型 | 启用 | 测试项 | 配置依据 | 备注 / 跳过原因 |")
        lines.append("| :---: | :---: | :---: | :--- | :--- | :--- |")
        for it in m_items:
            flag = "✅" if it["enabled"] else "⏭️"
            cat_lbl = DEM_CATEGORY_LABELS.get(it.get("category", ""), it.get("category", ""))
            reason = it.get("skip_reason") or ""
            lines.append(f"| {it['id']} | {cat_lbl} | {flag} | {it['title']} | `{it['ref']}` | {reason} |")
        lines.append("")

    return "\n".join(lines)


def plan_dem_report(
    dem_cfg_dir: str | Path,
    config_path: str | Path,
    out_dir: str | Path,
    project: str = "J02",
) -> tuple[Path, Path, dict[str, Any]]:
    """阶段 1（report dem-plan）：解析 Dem_Cfg 头文件与 dtc_map 生成 01_dem_items.yaml/.md。"""
    parsed = parse_dem_cfg(dem_cfg_dir, config_path)
    items: list[dict[str, Any]] = []
    seq = 0

    cfg = _load_config(config_path)
    dem_cfg = cfg.get("dem") or {}
    ext_records = resolve_extdata_records(cfg)
    occ_rec = resolve_field_record(ext_records, "occurrence") or 1
    ag_rec = resolve_field_record(ext_records, "aging") or 2
    occ_record_refs = "/".join(f"Rec{r:02X}" for r in ([occ_rec] + ([ag_rec] if ag_rec != occ_rec else [])))
    inject_spec = dem_cfg.get("snapshot_inject") or {}
    inject_ids: list[int] = []
    for msg in inject_spec.get("messages") or []:
        raw_id = msg.get("can_id")
        if raw_id is None:
            continue
        inject_ids.append(int(raw_id, 0) if isinstance(raw_id, str) else int(raw_id))
    if not inject_ids:
        inject_ids = [int(dem_cfg.get("can_odo_id", 0x6B2)), int(dem_cfg.get("can_time_id", 0x630))]
    snap_can_ref = "+".join(f"0x{cid:X}" for cid in inject_ids)

    def add(module: str, category: str, title: str, ref: str, kind: str,
            enabled: bool = True, skip_reason: str = "", params: dict[str, Any] | None = None):
        nonlocal seq
        seq += 1
        items.append({
            "id": f"DEM-{seq:03d}",
            "module": module,
            "category": category,
            "category_label": DEM_CATEGORY_LABELS.get(category, category),
            "title": title,
            "ref": ref,
            "kind": kind,
            "enabled": enabled,
            "skip_reason": skip_reason,
            "params": params or {},
        })

    non_volt = [e for e in parsed["dtc_entries"]
                if "overvoltage" not in e["dtc_name"].lower() and "undervoltage" not in e["dtc_name"].lower()]
    rep = non_volt[0] if non_volt else (parsed["dtc_entries"][0] if parsed["dtc_entries"] else None)

    # 1. Debug Mode 门控
    add("dem_debug_gate", "nrc", "NRC 0x22：2A80=00 时发 31 01 2A81 与 2E 2A82 均返回 NRC 0x22",
        "2A80 / 2A81 / 2A82", "debug_mode_gate")
    add("dem_debug_gate", "positive", "开启 Dem Debug Mode (2E 2A80 01 -> 22 2A80 = 01) 并放开全部 EC",
        "2E 2A80 / 2E 2A82", "debug_mode_enable",
        params={"ec_count": parsed["ec_count"]})

    # 2. 0x85 ControlDTCSetting 门控（排在 19 0A 之前）
    if rep:
        add("dem_ctrl_85", "gating",
            f"0x85 02 关 DTC 拦截 0x{rep['dtc_code']}，0x85 01 开启后正常报出",
            "0x85 02/01", "ctrl_85_gating",
            params={"dtc_code": rep["dtc_code"], "event_id": rep["event_id"]})

    # 3. 静态对账
    add("dem_static", "positive", f"19 0A 支持 DTC 列表与 dtc_map.yaml ({parsed['dtc_count']} 个) 1:1 对账",
        "0x19 0A vs dtc_map.yaml", "static_19_0a",
        params={"expected_dtcs": sorted(parsed["code_to_name"].keys())})

    # 4. Debounce 去抖边界验证（挑非电压且 2 <= max_threshold <= 10 的代表性 DTC）
    deb_cand = next((e for e in non_volt if 2 <= e.get("deb_max", 0) <= 10), None)
    if deb_cand:
        add("dem_debounce", "positive",
            f"Counter 去抖边界校验：DTC 0x{deb_cand['dtc_code']} (阈值={deb_cand['deb_max']}) 发 {deb_cand['deb_max']-1} 次 PREFAILED 不置位，第 {deb_cand['deb_max']} 次精准置位",
            f"EventId={deb_cand['event_id']} (min={deb_cand['deb_min']}, max={deb_cand['deb_max']})",
            "debounce_counter",
            params={
                "dtc_code": deb_cand["dtc_code"], "event_id": deb_cand["event_id"],
                "deb_min": deb_cand["deb_min"], "deb_max": deb_cand["deb_max"],
            })

    # 5. 全量 DTC 置位/恢复/清除闭环
    # 过/欠压 Event 也默认执行：Debug Mode 下经 31 01 2A81 事件注入只改 DEM 内部事件状态，
    # 不会真正拉低/抬高供电电压，故不会触发业务层电源保护断通（仅真实电压故障才联动）。
    for entry in parsed["dtc_entries"]:
        add("dem_dtc_cycle", "positive",
            f"DTC 0x{entry['dtc_code']} ({entry['dtc_name']}) 注入 FAILED→核对置位→PASSED→核对恢复→清除",
            f"EventId={entry['event_id']} ({entry['event_name']})",
            "dtc_inject_cycle",
            params={
                "dtc_code": entry["dtc_code"],
                "dtc_name": entry["dtc_name"],
                "event_id": entry["event_id"],
                "event_name": entry["event_name"],
            })

    # 6. 故障发生次数验证（19 06 Occurrence Counter）
    if rep:
        add("dem_occurrence", "positive",
            f"19 06 故障发生次数校验（0x{rep['dtc_code']}：首次 Occ=1 → 重复 FAILED 仍=1 → 复发 Occ=2）",
            f"0x19 06 {occ_record_refs} / DTC 0x{rep['dtc_code']}", "extdata_19_06",
            params={"dtc_code": rep["dtc_code"], "event_id": rep["event_id"]})

    # 7. 快照冻结帧双场景构造与回读校验（独立模块：模拟快照1→造故障读回校验；模拟快照2→造故障读回校验）
    if rep:
        add("dem_snapshot", "positive",
            f"19 04 快照双场景构造校验（0x{rep['dtc_code']}：场景1 里程/时间1 注入读回匹配 → 场景2 里程/时间2 注入读回匹配）",
            f"0x19 04 / CAN {snap_can_ref} / DTC 0x{rep['dtc_code']}", "snapshot_19_04",
            params={"dtc_code": rep["dtc_code"], "event_id": rep["event_id"]})

    # 8. Enable Condition 逐项门控（每个 EC 单独 1 条用例：仅置该 EC=false 拦截对应 Event，置 true 放行）
    for ec in parsed.get("enable_conditions", []):
        ec_id = int(ec["id"])
        ec_name = ec["name"]
        ec_bit = 1 << ec_id
        cand = next((e for e in non_volt if (e.get("ec_mask", 0) & ec_bit) != 0), rep)
        if cand:
            add("dem_enable_cond", "gating",
                f"Enable Condition[{ec_id}] ({ec_name}) 单项门控：置 false 拦截 0x{cand['dtc_code']}，置 true 正常报出",
                f"2E 2A82 EC[{ec_id}] / EventId={cand['event_id']} ({cand.get('ec_group', '')})",
                "ec_gating",
                params={
                    "dtc_code": cand["dtc_code"], "event_id": cand["event_id"],
                    "ec_id": ec_id, "ec_name": ec_name, "ec_count": parsed["ec_count"],
                })

    # 9. FiM 抑制联动与 Event 位图（严格 4 步：全清 → 读 Event/FiM 确认全清 → 造 Event → 再读 Event/FiM 核对）
    if rep:
        fim_map = parsed.get("fim_ev_mask") or {}
        fim_cand = next(
            (e for e in non_volt if any(b != 0 for b in fim_map.get(e["event_id"], b""))),
            rep,
        )
        exp_fim_bytes = fim_map.get(fim_cand["event_id"], b"")
        add("dem_fim", "linkage",
            f"FiM 与 Event 位图闭环（0x{fim_cand['dtc_code']}：全清→验 2A0D/2A1D 全 0→造故障→验 2A0D 置位与 2A1D 符合配置）",
            f"EventId={fim_cand['event_id']} / 22 2A0D / 22 2A1D", "fim_event_check",
            params={
                "dtc_code": fim_cand["dtc_code"],
                "event_id": fim_cand["event_id"],
                "expected_fim_prefix_hex": exp_fim_bytes.hex().upper(),
            })

    # 10. Aging 老化计数步进至 Aged 清除（涉及 11 01 复位，排在最后）
    if rep:
        aging_thr = int(rep.get("aging_threshold", 40))
        add("dem_aging", "persistence",
            f"Aging 老化计数步进至 Aged 清除全周期校验（0x{rep['dtc_code']}，阈值={aging_thr}：注入→恢复→循环 11 01 复位→验 bit1=0、Aging 递增至 {aging_thr - 1} 并于阈值自动清除及 19 06 扩展数据清空）",
            f"0x19 06 Rec{ag_rec:02X} / 0x11 01 / DTC 0x{rep['dtc_code']} (thr={aging_thr})", "aging_reset_cycle",
            params={
                "dtc_code": rep["dtc_code"], "event_id": rep["event_id"],
                "aging_threshold": aging_thr, "wait_ms": 1500,
            })

    plan = {
        "meta": {
            "project": project.upper(),
            "report_type": "DEM",
            "questionnaire_file": Path(dem_cfg_dir).name + " + dtc_map.yaml",
            "questionnaire_version": f"{parsed['dtc_count']} DTCs / {parsed['ec_count']} ECs",
            "dem_cfg_dir": str(Path(dem_cfg_dir).resolve()),
            "config_path": str(Path(config_path).resolve()),
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "ec_count": parsed["ec_count"],
            "summary": {
                "total": len(items),
                "enabled": sum(1 for x in items if x["enabled"]),
                "disabled": sum(1 for x in items if not x["enabled"]),
            },
        },
        "items": items,
    }

    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    yaml_p = out / "01_dem_items.yaml"
    md_p = out / "01_dem_items.md"
    yaml_p.write_text(yaml.safe_dump(plan, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    md_p.write_text(_render_dem_items_markdown(plan), encoding="utf-8")
    return yaml_p, md_p, plan
