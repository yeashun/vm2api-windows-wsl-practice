# vm2api Windows / WSL2 部署实践

这是我借鉴 **[dofastted/vm2api](https://github.com/dofastted/vm2api)** 后完成的非商用本地部署实践，重点记录从“能够启动”到“可以复现和维护”的过程。

**网关主体、协议适配、OAuth、槽位与数据库能力来自上游 vm2api。** 本仓库的实践贡献是 Windows / WSL2 部署流程、参数化运维脚本、局域网访问、备份与自启动经验，以及少量可审查的本地修复补丁。项目关系、版本与许可见 [来源说明](NOTICE.md)；不将上游成果作为个人原创。

## 这个实践解决了什么

- 将 Ubuntu / Docker 数据放在 D 盘的 WSL2 虚拟磁盘中；应用运行目录使用 Linux 文件系统。
- 通过现有 HTTP 代理连接上游，在官方授权页完成本人账号授权。
- 用单独的 API Key 隔离客户端；案例参数是每 Key 4 并发 / 60 RPM、槽位合计 12 并发 / 120 RPM。
- 用户登录 Windows 后自动启动，独立保活任务没有执行时限。
- 可选开放同一局域网访问；可选创建仅能查看总览的 `viewer` 账号。
- 每日面板备份、D 盘导出工具，以及区分网络、额度、请求错误的检查方法。

这些参数是一次实践的配置样本，不代表订阅权益、上游容量保证或所有人的最优配置。请使用自己有权使用的账号和网络，遵循平台规则与 [上游许可](LICENSE)。本仓库不提供账号、Token 或现成 API Key。

## 先看版本与边界

| 项目 | 本实践基线 |
| --- | --- |
| Windows | Windows 11；PowerShell 5.1 或以上 |
| Linux | WSL2 / Ubuntu 24.04，启用 systemd |
| 网关 | `ghcr.io/dofastted/vm2api:v1.4.225` |
| 上游源码 | `018a822e611ba5698321b69590b4444b6f767179` |
| 数据服务 | PostgreSQL 18、Redis 8 |
| 访问方式 | 本机优先，局域网可选；未配置公网入口 |
| 文档整理时间 | 2026-12-11，Asia/Shanghai |

安装脚本固定旧版基线，**不会自动追随上游 main/latest**。旧镜像、二进制载荷或授权机制将来可能变化；缺失时脚本应停止，不应随意混用新旧补丁。核心内核包含非本仓库维护的预编译组件。详见 [验证范围](docs/05-verification.md)。

## 复现入口

先按 [安装前准备](docs/01-install.md) 在 D 盘准备 WSL2、Docker Engine、Python 和 HTTP 代理。此步骤会明确哪些操作在 Windows、哪些在 Ubuntu 中执行。

然后在 **Windows PowerShell** 中：

```powershell
git clone https://github.com/yeashun/vm2api-windows-wsl-practice.git D:\vm2api-practice
Set-Location D:\vm2api-practice
Copy-Item .\config\practice.example.json .\config.local.json
notepad .\config.local.json
```

在 `config.local.json` 中确认发行版名、端口、代理端口和备份路径，保存后运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Initialize.ps1 -ConfigPath .\config.local.json
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Install.ps1
```

管理台：<http://127.0.0.1:8787/console/#/overview>。管理员名为 `admin`，随机密码在本机 `.private/runtime.env` 的 `VM2API_ADMIN_PASSWORD` 中。**OAuth 授权由本人在官方网页完成，安装脚本不会替你登录。** 后续步骤见 [授权与接入](docs/02-access.md)。

已有配置时 `Initialize.ps1` 会停止，保留原密码。不要覆盖 `.private` 或在已有运行目录上反复套用安装。

初始化后，端口、运行目录和项目名已写入 `.private/runtime.env`，应与 `.private/config.json` 保持一致。修改这些部署参数需在停用该实践实例后同步调整运行配置，不能只改一个文件。日常接入参数见后续文档。

## 阅读顺序

1. [D 盘、WSL2、Docker 与代理](docs/01-install.md)
2. [官方授权、API Key、客户端与只读账号](docs/02-access.md)
3. [启动、局域网、监控、备份与恢复](docs/03-operations.md)
4. [真实踩坑与故障判断](docs/04-troubleshooting.md)
5. [验证范围与已知限制](docs/05-verification.md)
6. [本地补丁的作用、版本边界和升级方式](docs/06-patches.md)

## 数据流

```mermaid
flowchart LR
  C[本机或局域网客户端] --> W[Windows 回环或限定 LAN 转发]
  W --> A[WSL2 vm2api 控制面]
  A --> D[(PostgreSQL / Redis)]
  A --> K[上游项目的 Codex 内核与账号槽位]
  K --> P[已有 HTTP 代理]
  P --> U[ChatGPT / Codex 后端]
```

## 仓库内容

- `config/`：可以公开的参数模板，使用示例用户名。
- `scripts/`：初始化、版本固定安装、启动、分享、健康检查与备份工具。
- `patches/`：本次实践相对固定上游提交的完整文本补丁。
- `tests/`：发布文件检查、主机侧测试与隔离容器测试入口。
- `.private/`：运行后生成，已忽略；包含管理员密码、用户凭据、状态和临时测试数据。

原部署中的个人账号名称、局域网地址、数据库、OAuth 文件、真实调用日志与完整备份均未放入本仓库。故障记录经过归纳，不能当成当前服务状态。

## 致谢与反馈

感谢 [dofastted/vm2api](https://github.com/dofastted/vm2api) 的实现和文档。遇到上游功能问题应对照上游版本排查；本仓库的脚本、复现文档问题可在这里提 Issue。提交 Issue 前请移除 Key、密码、Token、Cookie 和请求正文中的私密内容。
