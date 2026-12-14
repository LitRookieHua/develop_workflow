"""CiWorkspace — 远端 CI 工作区创建与管理工具。

在构建服务器（默认 yaohua@10.0.12.42）上自动完成 CI 工作区创建：
  1. 在 <workspace_root> 下创建 <workspace-name> 目录
  2. 复制 .imobuilder 并执行 sync（绝不回显文件内容，保护 CI token）
  3. clone build_config 并重命名为 config/
  4. 可选：校验并写入 .imobuilder 中的 build_product
  5. 执行 imobuilder init <target> -r（可用 --skip-init 跳过）

目录与主机等参数支持「配置文件 + 命令行覆盖」（优先级：CLI > 配置文件 > 内置默认）。

用法示例:
  python ci_workspace.py create 02_Workspace_J6_V3
  python ci_workspace.py create 02_Workspace_J6_V3 --root /comp/user_data/yaohua/01_Src --target mcu_app_j6_v2
  python ci_workspace.py create 02_Workspace_J6_V3 --build-product FAWVW/J02_C097/mcu/develop --dry-run
  python ci_workspace.py list
"""
import argparse
import json
import posixpath
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.json"

BUILTIN_DEFAULTS: Dict[str, str] = {
    "ssh_host": "yaohua@10.0.12.42",
    "workspace_root": "/comp/user_data/yaohua/01_Src",
    "imobuilder_src": "/comp/user_data/yaohua/01_Src/02_Workspace_J6/.imobuilder",
    "build_config_url": "ssh://git@bitbucket.imotion.ai:7999/bldtools/build_config.git",
    "default_target": "mcu_app_j6_v2",
}

WORKSPACE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
TARGET_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
BUILD_PRODUCT_RE = re.compile(r"^[A-Za-z0-9._/-]{1,256}$")


class CiWorkspaceError(Exception):
    """工具参数校验或远端执行失败。"""


def load_config(config_path: Optional[str] = None) -> Dict[str, str]:
    """加载配置文件并与内置默认值合并。"""
    cfg = dict(BUILTIN_DEFAULTS)
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if config_path and not path.is_file():
        raise CiWorkspaceError(f"配置文件不存在: {path}")
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            raise CiWorkspaceError(f"配置文件读取失败 ({path}): {e}") from e
        if not isinstance(raw, dict):
            raise CiWorkspaceError(f"配置文件顶层必须是 JSON 对象: {path}")
        for key in BUILTIN_DEFAULTS:
            val = raw.get(key)
            if val is not None and str(val).strip():
                cfg[key] = str(val).strip()
    return cfg


def validate_workspace_name(name: str) -> str:
    if not name or name in (".", "..") or not WORKSPACE_NAME_RE.match(name):
        raise CiWorkspaceError(
            f"非法工作区名称 {name!r}：仅允许字母/数字/._-，且不能以特殊符号开头或包含路径分隔符"
        )
    return name


def validate_remote_root(root: str) -> str:
    root = root.strip()
    if not root or not root.startswith("/"):
        raise CiWorkspaceError(f"工作区根目录必须是远端绝对路径（以 / 开头）: {root!r}")
    normalized = posixpath.normpath(root)
    if normalized == "/":
        raise CiWorkspaceError("工作区根目录不能为 /")
    return normalized


def validate_target(target: str) -> str:
    if not target or not TARGET_NAME_RE.match(target):
        raise CiWorkspaceError(f"非法 init target 名称: {target!r}")
    return target


def validate_build_product(product: str) -> str:
    product = product.strip().strip("/")
    if not product or ".." in product.split("/") or not BUILD_PRODUCT_RE.match(product):
        raise CiWorkspaceError(f"非法 build_product: {product!r}")
    return product


def resolve_imobuilder_src(imobuilder_src: str, workspace_root: str) -> str:
    src = imobuilder_src.strip()
    if not src:
        raise CiWorkspaceError("imobuilder_src 不能为空")
    if src.startswith("/"):
        return posixpath.normpath(src)
    return posixpath.normpath(posixpath.join(workspace_root, src))


def _build_update_product_snippet(build_product: str) -> List[str]:
    """生成远端更新 .imobuilder 中 build_product 的命令（绝不打印文件内容）。"""
    q_prod = shlex.quote(build_product)
    py_code = (
        "import json, pathlib, re, sys; "
        "p = pathlib.Path('.imobuilder'); "
        "prod = sys.argv[1]; "
        "txt = p.read_text(encoding='utf-8'); "
        "try:\n"
        "    data = json.loads(txt)\n"
        "    if isinstance(data, dict):\n"
        "        data['build_product'] = prod\n"
        "        p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\\n', encoding='utf-8')\n"
        "        sys.exit(0)\n"
        "except Exception:\n"
        "    pass\n"
        "new_txt, n = re.subn(r'(?m)^(\\s*build_product\\s*[:=]\\s*).*$', r'\\g<1>' + prod, txt, count=1)\n"
        "if n == 0:\n"
        "    sys.stderr.write('ERROR: 未在 .imobuilder 中找到 build_product 字段\\n')\n"
        "    sys.exit(2)\n"
        "p.write_text(new_txt, encoding='utf-8')\n"
    )
    return [
        f'if [ ! -e "config/"{q_prod} ]; then echo "ERROR: config/{build_product} 不存在" >&2; exit 1; fi',
        f"python3 -c {shlex.quote(py_code)} {q_prod}",
        f'echo "[CiWorkspace] 已更新 build_product -> "{q_prod}',
    ]


def build_create_script(
    workspace_name: str,
    workspace_root: str,
    imobuilder_src: str,
    build_config_url: str,
    target: str,
    build_product: Optional[str] = None,
    excludes: Optional[List[str]] = None,
    skip_init: bool = False,
) -> str:
    """构造在远端服务器通过 bash 执行的完整脚本。"""
    workspace_name = validate_workspace_name(workspace_name)
    workspace_root = validate_remote_root(workspace_root)
    imobuilder_src = resolve_imobuilder_src(imobuilder_src, workspace_root)
    target = validate_target(target)
    if build_product:
        build_product = validate_build_product(build_product)

    ws_dir = posixpath.join(workspace_root, workspace_name)
    q_root = shlex.quote(workspace_root)
    q_ws = shlex.quote(ws_dir)
    q_imo = shlex.quote(imobuilder_src)
    q_url = shlex.quote(build_config_url)

    lines = [
        "set -euo pipefail",
        f'if [ ! -d {q_root} ]; then echo "ERROR: 根目录不存在: {workspace_root}" >&2; exit 1; fi',
        f'if [ -e {q_ws} ]; then echo "ERROR: 工作区已存在，拒绝覆盖: {ws_dir}" >&2; exit 1; fi',
        f'if [ ! -f {q_imo} ]; then echo "ERROR: .imobuilder 源文件不存在: {imobuilder_src}" >&2; exit 1; fi',
        f"cd {q_root}",
        f"mkdir {shlex.quote(workspace_name)}",
        f"cd {q_ws}",
        f"cp {q_imo} .imobuilder",
        "sync",
        f"git clone {q_url}",
        "mv build_config/ config/",
    ]

    if build_product:
        lines.extend(_build_update_product_snippet(build_product))

    if not skip_init:
        init_cmd = f"imobuilder init {shlex.quote(target)} -r"
        if excludes:
            for pkg in excludes:
                if not TARGET_NAME_RE.match(pkg):
                    raise CiWorkspaceError(f"非法 exclude 包名: {pkg!r}")
            init_cmd += " -x " + " ".join(shlex.quote(p) for p in excludes)
        lines.append(init_cmd)
    else:
        lines.append('echo "[CiWorkspace] 已跳过 imobuilder init (--skip-init)"')

    lines.append(f'echo "[CiWorkspace] 完成: {ws_dir}"')
    return "\n".join(lines) + "\n"


def build_list_script(workspace_root: str) -> str:
    workspace_root = validate_remote_root(workspace_root)
    q_root = shlex.quote(workspace_root)
    return "\n".join([
        "set -euo pipefail",
        f'if [ ! -d {q_root} ]; then echo "ERROR: 根目录不存在: {workspace_root}" >&2; exit 1; fi',
        f"ls -1 {q_root}",
    ]) + "\n"


def run_remote_script(ssh_host: str, script: str, dry_run: bool = False) -> int:
    """通过 SSH 在远端以 bash -s 执行脚本，流式输出 stdout/stderr。"""
    if dry_run:
        print(f"# [DRY-RUN] ssh {ssh_host} bash -s")
        print(script, end="")
        return 0

    cmd = ["ssh", ssh_host, "bash", "-s"]
    # 以二进制 UTF-8 (LF) 发送，避免 Windows 下 text=True 自动转 CRLF 导致 Linux bash 报错
    payload = script.replace("\r\n", "\n").encode("utf-8")
    proc = subprocess.run(cmd, input=payload)
    return proc.returncode


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--config",
        default=None,
        help=f"JSON 配置文件路径（默认 {DEFAULT_CONFIG_PATH.name}）",
    )
    common.add_argument("--host", default=None, help="SSH 目标主机（覆盖配置）")
    common.add_argument("--root", default=None, help="远端工作区根目录（覆盖配置）")
    common.add_argument(
        "--dry-run",
        action="store_true",
        help="仅打印将要执行的远端脚本，不实际连接服务器",
    )

    ap = argparse.ArgumentParser(
        description="远端 CI 工作区创建与管理工具（通过 SSH 在构建服务器执行）"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_create = sub.add_parser("create", parents=[common], help="创建并初始化 CI 工作区")
    p_create.add_argument("workspace_name", help="新工作区目录名，如 02_Workspace_J6_V3")
    p_create.add_argument(
        "--imobuilder-src",
        default=None,
        help=".imobuilder 模板文件路径（覆盖配置；支持绝对路径或相对 --root 的路径）",
    )
    p_create.add_argument(
        "--build-config-url",
        default=None,
        help="build_config 仓库地址（覆盖配置）",
    )
    p_create.add_argument(
        "--target",
        default=None,
        help="imobuilder init 目标仓库（覆盖配置，默认 mcu_app_j6_v2）",
    )
    p_create.add_argument(
        "--build-product",
        default=None,
        help="可选：校验 config/<product> 存在后写入新工作区 .imobuilder 的 build_product",
    )
    p_create.add_argument(
        "-x",
        "--exclude",
        nargs="+",
        default=None,
        help="可选：透传给 imobuilder init 的 -x 排除包列表",
    )
    p_create.add_argument(
        "--skip-init",
        action="store_true",
        help="仅创建目录、拷贝 .imobuilder 与 clone config/，不执行 imobuilder init",
    )

    sub.add_parser("list", parents=[common], help="列出远端工作区根目录下的已有目录")
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    try:
        cfg = load_config(args.config)
        ssh_host = args.host or cfg["ssh_host"]
        workspace_root = args.root or cfg["workspace_root"]

        if args.cmd == "create":
            script = build_create_script(
                workspace_name=args.workspace_name,
                workspace_root=workspace_root,
                imobuilder_src=args.imobuilder_src or cfg["imobuilder_src"],
                build_config_url=args.build_config_url or cfg["build_config_url"],
                target=args.target or cfg["default_target"],
                build_product=args.build_product,
                excludes=args.exclude,
                skip_init=args.skip_init,
            )
            return run_remote_script(ssh_host, script, dry_run=args.dry_run)

        if args.cmd == "list":
            script = build_list_script(workspace_root)
            return run_remote_script(ssh_host, script, dry_run=args.dry_run)

        raise CiWorkspaceError(f"未知子命令: {args.cmd}")
    except CiWorkspaceError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
