"""AGY module_router_agy 端到端自测（通过子进程 stdin/stdout 验证协议与编码）。
用法：python selftest_agy.py
"""
import json
import subprocess
import sys
from pathlib import Path

AGENTS_DIR = Path(__file__).resolve().parents[1]
CLAUDE_HOOKS_DIR = Path(__file__).resolve().parents[2] / ".claude" / "hooks"
if str(CLAUDE_HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(CLAUDE_HOOKS_DIR))

import selftest as claude_selftest  # noqa: E402


def invoke_hook(payload: dict) -> dict:
    proc = subprocess.run(
        [sys.executable, "hooks/module_router_agy.py"],
        cwd=AGENTS_DIR,
        input=json.dumps(payload, ensure_ascii=False),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(proc.stdout)


def main() -> None:
    # 1. 复用 Claude 版全部正/负用例，验证 AGY PreToolUse 协议端到端一致
    for cmd, expect in claude_selftest.CASES:
        payload = {
            "hookEventName": "PreToolUse",
            "toolCall": {
                "id": "toolu_test",
                "name": "run_command",
                "args": {"CommandLine": cmd},
            },
        }
        out = invoke_hook(payload)
        if expect is None:
            assert out == {"decision": "ask"}, f"不应触发却触发: {cmd!r} -> {out!r}"
        else:
            assert out.get("decision") == "ask", f"decision 异常: {out!r}"
            assert expect in (out.get("reason") or ""), f"应含『{expect}』: {cmd!r} -> {out!r}"

    # 2. 非 run_command 工具应直接返回 {"decision": "ask"}
    non_cmd_out = invoke_hook({
        "hookEventName": "PreToolUse",
        "toolCall": {
            "id": "toolu_read",
            "name": "read_file",
            "args": {"Path": "Y:/01_Src/foo.c"},
        },
    })
    assert non_cmd_out == {"decision": "ask"}, f"非 run_command 不应触发: {non_cmd_out!r}"

    print(f"selftest_agy OK: {len(claude_selftest.CASES) + 1} cases passed")


if __name__ == "__main__":
    main()
