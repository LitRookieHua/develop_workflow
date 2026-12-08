"""台架环境模拟：按 dem.snapshot_inject 配置周期性持续发送 CAN 报文。

台架常缺少部分环境报文发送方（如无 0x311 车外温度节点、0x328 发送方 E2E
CRC 错误被 ECU 丢弃），快照环境字段只能读到 SNA 哨兵。本模块让测试工具
扮演缺失/失效的发送方：复用报告注入同一套帧构造（含 E2E 滚动计数），
按各自周期持续发送，供手动台架验证时快照取到真实值。
"""
from __future__ import annotations

import time
from typing import Any, Callable

from can_driver import CanFrame

from .dem_runner import _build_inject_frame


def _coerce(value: str) -> int | float | str:
    v = value.strip()
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v


def _msg_can_id(msg: dict[str, Any]) -> int:
    raw = msg["can_id"]
    return int(raw, 0) if isinstance(raw, str) else int(raw)


def pick_scenario(scenarios: list[dict[str, Any]], selector: str | None = None) -> dict[str, Any]:
    """默认取第 1 个场景；selector 支持序号（1 起）或名称关键字匹配。"""
    if not scenarios:
        return {}
    if selector is None or str(selector).strip() == "":
        return scenarios[0]
    s = str(selector).strip()
    if s.isdigit():
        idx = int(s)
        if not 1 <= idx <= len(scenarios):
            raise ValueError(f"场景序号 {idx} 超出范围 1..{len(scenarios)}")
        return scenarios[idx - 1]
    for sc in scenarios:
        if s in str(sc.get("name", "")):
            return sc
    raise ValueError(f"未找到名称含 {s!r} 的场景")


def run_dem_env_sim(
    cfg: dict[str, Any],
    driver: Any,
    scenario_selector: str | None = None,
    overrides: list[str] | None = None,
    duration_s: float | None = None,
    log: Callable[[str], None] = print,
    on_send: Callable[[CanFrame], None] | None = None,
    status_s: float = 10.0,
) -> dict[str, Any]:
    """按 dem.snapshot_inject 配置周期发送环境报文，阻塞至 duration_s 结束或 Ctrl+C。

    返回 {"frames": {报文名: 发送帧数}, "elapsed_s": 实际运行秒数}。
    """
    inject_spec = (cfg.get("dem") or {}).get("snapshot_inject") or {}
    msgs = inject_spec.get("messages") or []
    if not msgs:
        raise ValueError("配置缺少 dem.snapshot_inject.messages，无可发送报文")
    scenario = dict(pick_scenario(inject_spec.get("scenarios") or [], scenario_selector))
    for kv in overrides or []:
        key, sep, val = kv.partition("=")
        if not sep or not key.strip():
            raise ValueError(f"--set 参数格式应为 key=value，收到 {kv!r}")
        scenario[key.strip()] = _coerce(val)

    log(f"台架环境模拟场景：{scenario.get('name', '（未命名）')}")
    names = []
    for msg in msgs:
        period_ms = int(msg.get("period_ms", 10))
        names.append(str(msg.get("name") or f"0x{_msg_can_id(msg):03X}"))
        log(f"  {names[-1]}：0x{_msg_can_id(msg):03X}，周期 {period_ms} ms")

    counters: dict[int, int] = {}
    periods = [max(0.005, int(m.get("period_ms", 10)) / 1000.0) for m in msgs]
    sent = [0] * len(msgs)
    t0 = time.perf_counter()
    next_t = [t0] * len(msgs)
    next_status = t0 + max(1.0, status_s)
    deadline = None if duration_s is None else t0 + float(duration_s)

    def _status(now: float) -> None:
        nonlocal next_status
        stats = "，".join(f"{n}={c}" for n, c in zip(names, sent))
        log(f"[{now - t0:8.1f}s] 已发送：{stats}")
        next_status = now + max(1.0, status_s)

    try:
        while True:
            now = time.perf_counter()
            if deadline is not None and now >= deadline:
                break
            if now >= next_status:
                _status(now)
            due_at = min(next_t)
            if due_at > now:
                sleep_to = due_at if deadline is None else min(due_at, deadline)
                time.sleep(max(0.0, sleep_to - now))
                continue
            for i in range(len(msgs)):
                if next_t[i] <= now:
                    frame = _build_inject_frame(msgs[i], scenario, counters)
                    driver.send(frame)
                    if on_send is not None:
                        on_send(frame)
                    sent[i] += 1
                    next_t[i] = now + periods[i]
    except KeyboardInterrupt:
        log("收到中断，停止发送")

    now = time.perf_counter()
    _status(now)
    return {"frames": dict(zip(names, sent)), "elapsed_s": now - t0}
