"""Antigravity (AGY) PreToolUse Hook 适配层：复用 .claude/hooks/module_router.py。

stdin 接收 AGY PreToolUse JSON（camelCase，toolCall.name == "run_command"）；
AGY PreToolUse 要求 decision 为必填字段：无匹配输出 {"decision": "ask"}（沿用正常权限审批/Always Allow 缓存），
有匹配输出 {"decision": "ask", "reason": "..."}（只提醒不绕过审批也不拦截）。
自测：python selftest_agy.py
"""
import json
import sys
from pathlib import Path

CLAUDE_HOOKS_DIR = Path(__file__).resolve().parents[2] / ".claude" / "hooks"
if str(CLAUDE_HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(CLAUDE_HOOKS_DIR))

import module_router  # noqa: E402


def handle_payload(data: dict) -> dict:
    tool_call = data.get("toolCall") or {}
    if tool_call.get("name") != "run_command":
        return {"decision": "ask"}
    args = tool_call.get("args") or {}
    command = (
        args.get("CommandLine")
        or args.get("commandLine")
        or args.get("command")
        or ""
    )
    if not command:
        return {"decision": "ask"}
    notes = module_router.check(command)
    if not notes:
        return {"decision": "ask"}
    return {
        "decision": "ask",
        "reason": "；".join(notes),
    }


def main() -> None:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        print(json.dumps({"decision": "ask"}))
        return

    result = handle_payload(data)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
