# ci-workspace-creation：CI 工作区创建手册（按需）

仅在需要**新建独立 CI 工作区**时按需查阅与调用；日常需求开发（V1 老工作区）与问题分析（V2 工作区）均复用既有工作区，**不需要执行本手册**。

## 1. 创建工具

统一使用 [tools/CiWorkspace/ci_workspace.py](../../tools/CiWorkspace/ci_workspace.py)（通过 SSH 在构建服务器 `yaohua@10.0.12.42` 上执行，严守 Y: 盘安全红线，且全程不回显 `.imobuilder` 内容）。

### 底层执行步骤（与手工流程等价）

1. 校验远端根目录存在、工作区名合法且尚不存在、`.imobuilder` 模板存在
2. `mkdir <workspace-name>` 并进入该目录
3. `cp <imobuilder_src> .imobuilder && sync`
4. `git clone ssh://git@bitbucket.imotion.ai:7999/bldtools/build_config.git && mv build_config/ config/`
5. 可选（传 `--build-product` 时）：校验 `config/<product>` 存在并更新 `.imobuilder` 中的 `build_product`
6. `imobuilder init <target> -r`（传 `--skip-init` 可跳过）

## 2. 配置与 CLI 用法

默认配置位于 [tools/CiWorkspace/config.json](../../tools/CiWorkspace/config.json)，支持命令行参数按次覆盖（优先级：**CLI 参数 > 配置文件 > 内置默认**）：

```bash
# 按 config.json 默认根目录（/comp/user_data/yaohua/01_Src）创建并 init mcu_app_j6_v2
python tools/CiWorkspace/ci_workspace.py create <workspace-name>

# 指定自定义根目录 / init 目标仓库 / build_product
python tools/CiWorkspace/ci_workspace.py create <workspace-name> \
  --root /comp/user_data/yaohua/src \
  --target mcu_app_j6_v2 \
  --build-product FAWVW/J02_C097/mcu/develop

# 仅预演远端脚本（不实际执行） / 查看已有工作区
python tools/CiWorkspace/ci_workspace.py create <workspace-name> --dry-run
python tools/CiWorkspace/ci_workspace.py list --root /comp/user_data/yaohua/src
```

完整参数表与自测说明见 [tools/CiWorkspace/README.md](../../tools/CiWorkspace/README.md)。
