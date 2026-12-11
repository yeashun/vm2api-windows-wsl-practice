# 3. 启动、局域网、检查与备份

## 日常启动与重启

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start.ps1
```

启动仅使用已缓存镜像，先等本地健康检查成功，再检查代理；代理不可达不会阻止本地管理页打开。首次安装负责拉镜像，日常启动不应长时间卡在 registry 下载。

管理员 PowerShell 中安装可选计划任务：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Register-Tasks.ps1
```

三个任务以配置的 `project_name` 为前缀：

| 任务 | 行为 |
| --- | --- |
| `…-keepalive` | 当前用户登录时运行 WSL `sleep infinity`，无执行时限 |
| `…-start` | 登录后延迟 45 秒启动应用，执行时限 10 分钟 |
| `…-monitor` | 每 2 分钟记录状态，独立执行 |

这是**登录用户任务**，不保证无人登录时启动。电脑关机、休眠、WSL 被关闭或代理退出时，远端客户端不能正常使用。原实践后来经历过整机重启后恢复，但本仓库的通用脚本没有替读者完成其电脑上的重启验收。

## 可选：受限局域网入口

先确认 Windows 当前网络是 Private / Domain。管理员运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Enable-Lan.ps1
```

脚本绑定当前物理 LAN 地址，转发到 Windows 回环端口；防火墙仅允许该接口同一 IPv4 子网。不使用 `0.0.0.0` 监听，也不放开数据库端口。输出的地址保存到 `.private/lan.json`。

LAN IP 改变后重新运行此脚本，再更新已经分发到别人电脑上的接入地址。访客 Wi-Fi、AP 隔离或不在允许子网的设备可能仍不可达；要用第二台设备进行实际登录和调用验收。

## 检查状态

```powershell
python .\scripts\monitor.py
```

结果写入 `.private/status.json`：网关是否连通、上游额度、最近 15 分钟真实调用的错误类型，以及是否应执行每周导出。监控发现本地网关不可达时尝试执行一次 `Start.ps1`；不会因为上游 503 重启整套服务。

只有 `/healthz=200`，不能说明模型调用正常。监控显示零调用时，也不能说明成功率为 100%。需要连同请求数、错误码、时间段与实际任务一起判断。

## 备份

`configure_access.py` 会将面板自动备份设为每日一次、保留 7 份。镜像内原有 `pg_dump` 版本与 PostgreSQL 18 不匹配时，通过两个只读包装脚本调用匹配的 PostgreSQL 18 镜像工具。

```powershell
python .\scripts\monitor.py --backup
```

导出目录为配置中的 `backup_directory`，默认在 D 盘；监控每周触发一次导出，保留最近 4 份。包括面板快照、运行环境、槽位凭据、个人接入文件及本机配置；校验 SHA-256 和 ZIP 完整性。**备份含凭据，不属于可发布项目文件。**

同一块 D 盘上的备份只能缓解误操作和 WSL 磁盘损坏，不能覆盖整盘故障；本案例未实现异机备份。

## 恢复和升级

恢复前停止新增调用，另存当前数据，确认需要恢复的时间点。先校验 ZIP，再通过上游管理台备份页面按其恢复流程导入面板快照；槽位凭据、`.env`、配置和项目名须与该次备份配套。不要把其他人的 `.env` 覆盖进自己的数据库。

原实践曾在无网络的临时 PostgreSQL 18 中做过数据库恢复演练；这不代表本仓库已经验证读者环境中的自动整机恢复。恢复后逐项检查授权、Key、配额、只读账号和 LAN 地址。

升级前先完整备份，对照 [补丁说明](06-patches.md) 验证上游差异。不要直接给含本地只读挂载的旧配置换一个新镜像 tag。
