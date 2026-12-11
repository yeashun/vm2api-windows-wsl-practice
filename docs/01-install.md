# 1. 安装前准备与固定版本部署

## 先确认环境

需要 Windows 11、已启用硬件虚拟化、WSL2 / Ubuntu 24.04、Windows Python 3.11+、Git，以及 Ubuntu 中的 Docker Engine、Compose 插件、Python 3、Git、curl。应预留 Docker 镜像、WSL 虚拟磁盘和备份空间。

本实践使用 **WSL 内 Docker Engine**；不需要同时安装 Docker Desktop。推荐给实践准备独立发行版。仓库脚本不会调整整个 Windows 的 `.wslconfig`，也不会停止其他发行版。

官方参考：[安装 WSL](https://learn.microsoft.com/en-us/windows/wsl/install)、[WSL 命令](https://learn.microsoft.com/en-us/windows/wsl/basic-commands)、[Ubuntu 安装 Docker Engine](https://docs.docker.com/engine/install/ubuntu/)。

## Windows：把发行版放在 D 盘

管理员 PowerShell 中，先查看已有发行版，避免覆盖现有环境：

```powershell
wsl --list --verbose
wsl --list --online
```

对尚未安装的 Ubuntu，较新版 WSL 支持指定位置：

```powershell
wsl --install --distribution Ubuntu-24.04 --location D:\WSL\Ubuntu-24.04
```

若安装提示重启，重启后继续；首次打开 Ubuntu 时自行设置 Linux 用户。命令不支持 `--location` 时先更新 WSL，或按官方 export/import 文档迁移。**不要为了迁移直接注销已有发行版**，注销会删除其数据。

“源码克隆到 D 盘”与“WSL 虚拟磁盘位于 D 盘”是两回事：Docker 的 `/var/lib/docker` 位于发行版的虚拟磁盘内。通过 `wsl --list --verbose` 确认使用 WSL2。

## Ubuntu：启用 systemd，安装 Docker

先按官方文档配置 `/etc/wsl.conf` 中的 systemd，并在没有正在使用的任务时重新启动该发行版。Ubuntu 中运行 `systemctl is-system-running`，应能使用 systemd 命令。

按照 Docker 官方 Ubuntu 安装文档完成仓库签名与软件包安装。需要的软件包包括 `docker-ce`、`docker-ce-cli`、`containerd.io`、`docker-buildx-plugin`、`docker-compose-plugin`。另外安装 `git python3 curl ca-certificates`。

```bash
sudo systemctl enable --now docker
sudo docker info
sudo docker compose version
```

脚本用 `wsl -u root` 管理此发行版中的 Docker，不需要为了实践把 Docker socket 暴露到网络。

## Ubuntu 与 Docker 都要能访问镜像来源

案例使用 Windows 本机的 HTTP 代理端口 `7897`。它只是样例，需要在初始化前按自己的代理软件修改 `config.local.json`。代理必须允许所选 WSL 网络路径连接。

NAT 模式的示例检查，在 Ubuntu 中执行：

```bash
gateway=$(ip -4 route show default | awk 'NR==1 {print $3}')
curl --proxy "http://${gateway}:7897" --connect-timeout 5 --max-time 15 \
  https://auth.openai.com/.well-known/openid-configuration -o /dev/null
```

`proxy_host: "auto"` 使用此默认网关；镜像网络或自定义网络应把 `proxy_host` 改为实际可达的 Windows 地址。应用显式指定代理，不依赖 Windows 的“系统代理”开关。

Docker daemon 拉镜像的代理需要单独配置，终端的 `HTTPS_PROXY` 不会自动替代 daemon 配置。参考 [Docker daemon 代理说明](https://docs.docker.com/engine/daemon/proxy/)，配置后在新安装环境中重启 Docker。代理软件放行范围应限定到自己需要的本机 / WSL 网络。

## Windows：初始化并安装

按照首页命令克隆到 D 盘，复制参数模板为 `config.local.json` 并编辑，然后运行 `scripts/Initialize.ps1 -ConfigPath .\config.local.json`。它会创建受当前用户、Administrators 和 SYSTEM 访问控制的 `.private/`，并生成新的随机管理员密码、网关主密钥、数据库密码和 Redis 密码。

默认 Linux 目录为 `/opt/vm2api-practice`，Compose 项目名为 `vm2api-practice`。数据库端口选用 15432 / 16379；应用端口是 8787。如果端口已被其他部署占用，务必在初始化前修改模板中的对应端口。初始化会同时写出 `.private/config.json` 与 `.private/runtime.env`；部署目录、项目名和端口必须在两者及 Linux 运行配置中保持一致，避免初始化后只改一个文件。

运行 `scripts/Install.ps1`。安装会：

1. 检查现有 Docker / Git / Python 环境。
2. 仅在带实践归属标记的指定目录操作；拒绝覆盖未知目录。
3. 克隆上游并检出固定提交，再执行可以校验的文本补丁。
4. 拉取固定网关版本和案例的数据服务 / 客体镜像。
5. 从固定网关镜像提取前端静态文件，校验并修改三个已知位置，生成新的内容哈希文件名。
6. 生成只读挂载覆盖文件并启动；轮询 `/healthz`。

安装过程不导入原实践者的数据，不复制任何授权文件，不更改已有 Docker daemon 的全局设置。若端口冲突、镜像不可拉取或补丁不匹配，按错误提示处理；不要改成 `latest` 试图跳过版本校验。

完成后继续 [授权与接入](02-access.md)。
