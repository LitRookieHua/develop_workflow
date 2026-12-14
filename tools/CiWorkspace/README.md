# CiWorkspace — CI 工作区创建与管理工具

在构建服务器（默认 `yaohua@10.0.12.42`）上通过 SSH 一键创建并初始化 CI 工作区，避免在 Y: 盘误做 git/写操作，且全程不回显 `.imobuilder` 内容（保护 CI token）。

## 执行步骤（`create`）

1. 校验远端根目录存在、目标工作区名合法且尚不存在、`.imobuilder` 源文件存在
2. `mkdir <workspace_name>` 并进入目录
3. 复制 `.imobuilder` 并执行 `sync`
4. `git clone <build_config_url>` 并重命名为 `config/`
5. 若指定 `--build-product`：校验 `config/<product>` 存在，并更新 `.imobuilder` 中的 `build_product`
6. 执行 `imobuilder init <target> -r`（若传 `--skip-init` 则跳过）

## 配置文件（`config.json`）

所有路径与主机配置集中在同目录 `config.json`，并支持命令行参数按次覆盖（优先级：**CLI 参数 > 配置文件 > 内置默认**）：

```json
{
  "ssh_host": "yaohua@10.0.12.42",
  "workspace_root": "/comp/user_data/yaohua/01_Src",
  "imobuilder_src": "/comp/user_data/yaohua/01_Src/02_Workspace_J6/.imobuilder",
  "build_config_url": "ssh://git@bitbucket.imotion.ai:7999/bldtools/build_config.git",
  "default_target": "mcu_app_j6_v2"
}
```

## CLI 用法

```bash
# 按 config.json 默认配置创建工作区并 init mcu_app_j6_v2
python tools/CiWorkspace/ci_workspace.py create <workspace-name>

# 通过参数覆盖根目录与 init 目标仓库
python tools/CiWorkspace/ci_workspace.py create <workspace-name> \
  --root /comp/user_data/yaohua/01_Src \
  --target mcu_app_j6_v2

# 创建时一并设置 build_product（先校验 config/<product> 存在）
python tools/CiWorkspace/ci_workspace.py create <workspace-name> \
  --build-product FAWVW/J02_C097/mcu/develop

# 仅预演远端脚本，不实际执行
python tools/CiWorkspace/ci_workspace.py create <workspace-name> --dry-run

# 仅搭建目录与 config/，先不执行 imobuilder init
python tools/CiWorkspace/ci_workspace.py create <workspace-name> --skip-init

# 列出远端根目录下已有工作区
python tools/CiWorkspace/ci_workspace.py list
```

### 参数说明

| 参数 | 默认（来自 `config.json`） | 说明 |
| --- | --- | --- |
| `workspace_name` | 必填（`create`） | 新工作区目录名（仅允许 `A-Za-z0-9._-`） |
| `--config` | `tools/CiWorkspace/config.json` | 自定义配置文件路径 |
| `--host` | `yaohua@10.0.12.42` | SSH 目标主机 |
| `--root` | `/comp/user_data/yaohua/01_Src` | 远端工作区根目录（绝对路径） |
| `--imobuilder-src` | `/comp/user_data/yaohua/01_Src/02_Workspace_J6/.imobuilder` | `.imobuilder` 模板路径（绝对路径或相对 `--root`） |
| `--build-config-url` | `ssh://git@bitbucket.imotion.ai:7999/bldtools/build_config.git` | `build_config` 仓库地址 |
| `--target` | `mcu_app_j6_v2` | `imobuilder init` 目标仓库（如 `mcu_app_j6`、`mcu_app_tda4`） |
| `--build-product` | 无 | 可选，自动写入新工作区 `.imobuilder` 的 `build_product` |
| `-x` / `--exclude` | 无 | 可选，透传给 `imobuilder init` 的排除包列表 |
| `--skip-init` | `false` | 跳过 `imobuilder init` |
| `--dry-run` | `false` | 仅打印远端脚本，不执行 |

退出码：`0` 成功 / 非 `0` 失败（参数错误返回 `1`，远端命令失败透传 SSH 退出码）。
