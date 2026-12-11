# 2. 本人授权、API 接入与只读网页

## 管理台与授权

1. 打开 `http://127.0.0.1:8787/console/`，使用 `admin` 和 `.private/runtime.env` 中的随机管理密码。
2. 根据上游管理台的 OpenAI / Codex 槽位创建向导配置自己的代理和槽位。
3. 在官方网页登录自己有权使用的账号并完成授权。若浏览器默认登录了其他账号，使用独立的浏览器配置或隐私窗口核对账号；不把邮箱密码写进本项目脚本。
4. 将实际槽位 ID 写入 `.private/config.json` 的 `slot_id`。
5. 先在管理台确认凭据存在、槽位可调度，再创建客户端 Key。

上游界面或授权流程发生变化时，按对应版本的上游文档操作。此实践不分发 Pro 账号，也不保证某订阅能用于某种共享场景；由使用者确认账号授权范围和平台规则。

## 案例参数

| 层级 | 配置 | 案例值 |
| --- | --- | ---: |
| 每 Key | `max_concurrency` | 4 |
| 每 Key | `rpm` | 60 |
| 槽位总量 | `max_concurrency` | 12 |
| 槽位总量 | `max_rpm` | 120 |
| Key 金额窗口 | 总额 / 5h / 1d / 7d | 不设本地上限 |

Key 和槽位限制同时生效；六把 Key 各 4 路不等于总共可以运行 24 路。“不设本地金额上限”不取消上游自己的用量、容量和频率限制。

管理员可在界面逐项配置，也可在 Windows 运行：

```powershell
python .\scripts\configure_access.py
```

脚本只管理 `.private/config.json` 中列出的示例用户名和指定槽位，保留现有 Key 值；同名但不是本脚本创建的 Key 会停止要求核对。生成的个人接入文件放在 `.private/clients/`，分别交给本人。

## 兼容客户端

CC Switch 或其他支持 Responses 的客户端可填写：

```text
类型：Codex / 自定义供应商
协议：responses
Base URL：http://服务器局域网地址:8787/v1
API Key：本人接入文件中的 OPENAI_API_KEY
模型：从该 Key 的 /v1/models 返回列表中选择
```

同机可用 `http://127.0.0.1:8787/v1`。案例默认模型写在配置中，但模型名称和可用性会变化；以当前账号的模型目录为准。实际消费与性能取决于上游；Fast 别名可选中不等于已实际获得更快的服务档位。

## 可选：只读总览账号

本实践补丁新增 `viewer` 角色：只允许读取总览所需的汇总接口，不能读取密钥、详细请求日志、修改配置、调度账号或用面板令牌调用模型。API Key 与网页登录密码是两套凭据。

```powershell
python .\scripts\configure_access.py --viewers
```

使用与 `client_names` 相同的用户名，分别生成随机网页密码，写入 `.private/viewers/`。需要先应用本仓库补丁；原版的 `user` 和 `super` 不能替代本实践的只读角色。已有同名账号若不是本脚本创建，不会自动重置密码或改角色。

其他人用局域网地址登录总览：`http://服务器地址:8787/console/#/overview`。需要按 [运维说明](03-operations.md) 显式开放 LAN。这里没有安排公网暴露管理台。
