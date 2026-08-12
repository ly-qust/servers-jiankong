# Linux Server Monitor

一套直接运行在 Linux 主机上的轻量监控面板，用于查看 CPU、内存、磁盘、网络和进程状态，并保留短期历史趋势和告警事件。

项目由 FastAPI 采集服务和 Vue 管理界面组成。指标来自主机真实系统接口，不使用随机数或演示数据；核心采集器默认不放进 Docker，以避免容器命名空间影响 CPU、磁盘、网络和进程视角。

![系统总览](docs/screenshots/overview.png)

## 适用场景

- 在家庭实验室、开发机或局域网服务器上部署一个自托管状态面板
- 排查单台 Linux 主机的资源占用和短期波动
- 观察 VMware、物理机或云主机中的真实进程与网卡流量
- 通过 systemd 和 Nginx 以非 root 服务运行

当前版本监控 **后端所在的单台 Linux 主机**，不是多节点集中监控平台。若需要统一管理多台服务器，应在此基础上拆分独立 Agent 和中心服务，而不是让中心端长期保存 SSH 密码。

## 功能

| 模块 | 能力 |
| --- | --- |
| 系统 | 主机名、操作系统、内核、架构、启动时间、运行时长、在线状态 |
| CPU | 总使用率、每核心使用率、负载、频率；无传感器时明确显示不支持 |
| 内存 | 总量、已用、可用、缓存、Swap 和使用率 |
| 磁盘 | 真实文件系统容量、全机 I/O 速率及累计读写量；过滤伪文件系统和重复 bind mount |
| 网络 | 主网卡与其他接口的地址、MAC、状态、实时速率和累计流量 |
| 进程 | 状态分布、CPU/内存排行、搜索、排序和分页；只读，不执行命令或结束进程 |
| 历史 | 每 2 秒实时推送、每 10 秒持久化，支持 1 小时至 7 天时间范围 |
| 告警 | CPU、内存、磁盘和每核心负载阈值；连续 3 次超限触发，恢复时生成恢复事件 |
| 状态处理 | 加载、空数据、无权限、采集失败、WebSocket 断线和指数退避重连 |

<table>
  <tr>
    <td><img src="docs/screenshots/realtime.png" alt="实时监控" /></td>
    <td><img src="docs/screenshots/alerts.png" alt="告警规则与事件" /></td>
  </tr>
</table>

## 架构

```text
Browser
  | HTTP / WebSocket
  v
Nginx :80/:443
  |-- Vue static files
  `-- /api/* -> FastAPI 127.0.0.1:8000
                    |-- psutil -> Linux host metrics
                    |-- SQLite WAL -> users, history, alert state
                    `-- WebSocket -> live samples
```

后端使用 FastAPI lifespan 管理采集任务。启用内置采集器时必须保持一个 Uvicorn worker，否则会产生重复采样、重复持久化和重复告警。

## 技术栈

- 后端：Python 3.11+、FastAPI、Uvicorn、psutil、SQLAlchemy 2、Pydantic Settings、SQLite
- 前端：Vue 3、TypeScript、Vite、Pinia、Vue Router、Element Plus、ECharts、Lucide
- 测试：pytest、FastAPI TestClient、Vitest、Playwright
- 部署：systemd、Nginx

Python 和 npm 依赖均有锁定文件。前端要求 Node.js `^20.19.0` 或 `>=22.12.0`。

## 快速开始

### 后端

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt

cp backend/.env.example backend/.env
cd backend
../.venv/bin/python -m app create-admin --username admin
../.venv/bin/python -m app serve
```

项目没有默认管理员密码。`create-admin` 会在终端中交互读取密码，密码不会写进代码或环境模板。

### 前端

```bash
cd frontend
npm ci
cp .env.example .env
npm run dev
```

开发环境默认监听所有接口：前端 `0.0.0.0:5173`，后端 `0.0.0.0:8000`。浏览器访问 `http://<服务器地址>:5173`。

## 生产部署

推荐在目标 Ubuntu 主机上直接运行采集服务：

1. 安装 Python 3.11+、Node.js 22、npm、Git 和 Nginx。
2. 克隆到 `/opt/server-monitor`，创建 `server-monitor` 系统用户。
3. 安装后端依赖并执行 `npm ci && npm run build`。
4. 按模板配置 `/etc/server-monitor/server-monitor.env`。
5. 安装项目提供的 systemd unit 和 Nginx 站点配置。
6. 交互创建管理员，运行 `nginx -t` 后启动服务。

完整命令和升级流程见 [Ubuntu 部署指南](docs/deployment.md)。生产环境只向局域网开放 Nginx 的 80/443；FastAPI 仅监听 `127.0.0.1:8000`，不运行 Vite 开发服务器。

## 配置

后端使用 `MONITOR_` 前缀的环境变量，主要配置包括：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `MONITOR_HOST` | `0.0.0.0` | 生产模板使用 `127.0.0.1` |
| `MONITOR_PORT` | `8000` | API 端口 |
| `MONITOR_DATABASE_URL` | `sqlite:///./data/monitor.db` | SQLite 路径 |
| `MONITOR_CORS_ORIGINS` | 精确来源列表 | 不允许使用通配符 |
| `MONITOR_SAMPLE_INTERVAL_SECONDS` | `2` | 采样和实时推送间隔 |
| `MONITOR_PERSIST_INTERVAL_SECONDS` | `10` | 历史持久化间隔 |
| `MONITOR_RETENTION_DAYS` | `7` | 历史保留天数 |
| `MONITOR_PRIMARY_INTERFACE` | `ens33` | 主网卡名称 |
| `MONITOR_SESSION_TTL_SECONDS` | `28800` | 登录会话有效期 |
| `MONITOR_COOKIE_SECURE` | `false` | 仅在 HTTPS 生效后设为 `true` |

完整变量见 [开发环境模板](.env.example) 和 [生产环境模板](deploy/server-monitor.env.example)。数据库保存 UTC 时间，界面按 `Asia/Shanghai` 展示。

## API

除健康检查外，所有接口都要求管理员会话。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `GET` | `/api/v1/health` | 健康检查 |
| `POST` | `/api/v1/auth/login` | 登录 |
| `POST` | `/api/v1/auth/logout` | 退出 |
| `GET` | `/api/v1/system/summary` | 系统摘要 |
| `GET` | `/api/v1/metrics/current` | 当前指标 |
| `GET` | `/api/v1/metrics/history` | 历史指标 |
| `GET` | `/api/v1/network/interfaces` | 网络接口 |
| `GET` | `/api/v1/processes` | 进程列表 |
| `GET/PUT` | `/api/v1/alerts/rules` | 告警规则 |
| `GET` | `/api/v1/alerts/events` | 告警事件 |
| `GET/PUT` | `/api/v1/settings` | 运行设置 |
| `WS` | `/api/v1/ws/metrics` | 实时指标 |

## 测试

```bash
# backend
.venv/bin/python -m pytest backend/tests -q

# frontend
cd frontend
npm ci
npm run typecheck
npm test
npm run build
npm run test:e2e
```

真实后端 Playwright 测试需要通过 `E2E_USERNAME` 和 `E2E_PASSWORD` 临时提供验收账号；不要将凭据写进仓库。

## 安全边界

- 管理员密码使用 Argon2 哈希，数据库不保存明文密码
- 登录限流、HttpOnly 会话 Cookie、CSRF 校验和会话过期处理
- 精确 CORS 来源、请求超时和输入校验
- 进程页面只读，不提供 Shell、命令执行、进程终止或任意文件读取
- systemd 使用非 root 用户，并限制能力、写入目录和地址族
- HTTPS 应在 Nginx 层配置；启用后同步设置 Secure Cookie

更多日志、指标核对、密码重置和故障处理见 [运维手册](docs/operations.md)。

## 项目结构

```text
backend/        API、采集器、业务服务、数据库和 CLI
frontend/       Vue 控制台与前端测试
deploy/         systemd、Nginx 和生产环境模板
docs/           部署、运维说明和真实界面截图
tests/          跨模块测试入口说明
```

## 限制

- 当前为单主机架构，不包含多节点 Agent 管理
- SQLite 适合单机部署，不用于多实例并发写入
- 温度、部分进程字段和某些硬件信息取决于内核、虚拟化平台与运行用户权限
- 使用私有 IP 的纯 HTTP 部署只适合可信局域网；跨公网访问必须配置域名、TLS 和严格防火墙
