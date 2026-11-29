# POB2Shopper + poe2brain

一个仓库完成两件事：

- 安装 `POB2Shopper`：把 pobb.in 的 PoB2 链接转换成可复核的购物清单。
- 安装 `poe2brain`：提供 PoE2 0.5.5 的本地知识库、PoB2 计算、市集与做装能力。

安装后会提供两个独立 MCP：

- `pob2shopper`：`pob2shopper_analyze`
- `poe2brain`：上游提供的 `poe2_*` 工具

> `pob2shopper` 的当前确定性流程只对已验证的 ICE SHOT 300D 清单返回精确结果；其他 PoB 会进入低置信度 fallback，不会伪造价格。

## 前置条件

- Windows 10/11
- Git
- 网络连接

`uv` 未安装时，安装脚本会自动调用官方安装器。

## 一条命令安装

```powershell
git clone <你的仓库地址> pob2shopper
cd pob2shopper
.\install.ps1
```

脚本会：

1. 安装或定位 `uv`。
2. 安装本仓库的 `POB2Shopper` 和 MCP 依赖。
3. 把固定版本的 `poe2brain` 克隆到 `.deps/poe2brain`。
4. 安装 `poe2brain` 依赖并执行 `poe2 bootstrap pob2`。
5. 生成当前目录的 `.mcp.json`。
6. 验证两个命令行入口。

下载 `poe2brain` 时默认优先 GitHub；主仓库连接失败会尝试 `install.ps1` 中配置的 GitCode 镜像。

如果已经配置好 PoB2 runtime，可跳过较大的 runtime 下载：

```powershell
.\install.ps1 -SkipPoe2Bootstrap
```

如果使用 Codex，并希望脚本同时覆盖注册这两个 MCP：

```powershell
.\install.ps1 -RegisterCodex
```

不想覆盖 Codex 中已有的同名服务器时，不要加 `-RegisterCodex`。安装后可以手动执行：

```powershell
codex mcp add pob2shopper -- uv --directory <当前仓库绝对路径> run pob2shopper-mcp
codex mcp add poe2brain -- uv --directory <当前仓库绝对路径>/.deps/poe2brain run poe2brain-mcp
```

## 使用

POB2Shopper CLI：

```powershell
uv --directory . run pob2shopper analyze "https://pobb.in/kWmATsVFYWOP"
```

本地网页：

```powershell
.\run.ps1
```

打开 <http://127.0.0.1:8877>。

poe2brain：

```powershell
uv --directory .deps/poe2brain run poe2 version --json
uv --directory .deps/poe2brain run poe2 doctor
```

重新打开 Codex、Claude Code、Cursor 或其他 MCP 客户端后，应分别看到：

- 一个 `pob2shopper_analyze` 工具。
- `poe2brain` 的 `poe2_*` 工具。

poe2brain 首次使用时会要求选择国服或国际服。

## 分享给别人

把本仓库推送到 GitHub、GitLab 或 Gitee，然后让对方按上面的“一条命令安装”执行。不要把本机的 `.mcp.json`、`.deps`、`.venv` 或 `data/cache.sqlite3*` 发给别人。

本仓库不包含 `poe2brain` 源码；安装时从上游仓库拉取并固定在 `install.ps1` 中的 commit。这样上游许可、更新和归属保持独立。

`poe2brain` 使用 GPL-3.0-only。POB2Shopper 自身目前未声明许可证；公开发布前请根据你的意图补上 `LICENSE`。

## 开发与测试

```powershell
uv --directory . sync
uv --directory . run python -m unittest discover -s tests -v
```

本机已有 `uv` 但不在 `PATH` 时：

```powershell
.\install.ps1 -UvPath "C:/path/to/uv.exe"
```

