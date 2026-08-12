# Linux 服务器监控面板

面向单台 Linux 主机的可部署监控控制台。后端直接运行在 Ubuntu 主机上，通过 `psutil` 读取真实 CPU、内存、磁盘、网络和进程数据；前端通过 REST API 与 WebSocket 展示实时状态及历史数据。项目不包含远程 Shell、任意命令执行、进程终止或模拟指标。

目标环境：

- 主机名：`liyu-VMware-Virtual-Platform`
- 外部访问网卡：`ens33`，当前 DHCP 地址 `192.168.100.130/24`
- 网卡 MAC：`00:0c:29:02:88:11`
- `docker0` 是容器内部网桥，当前为 DOWN，不能作为面板访问地址
- 数据库存储 UTC 时间，浏览器按 `Asia/Shanghai` 展示

## 架构与目录

```text
backend/                FastAPI、采集器、业务服务、SQLAlchemy 与 CLI
frontend/               Vue 3、TypeScript、Pinia、Element Plus 与 ECharts
deploy/                 systemd、Nginx 和生产环境模板
tests/                  测试入口索引；具体测试就近放在后端和前端目录
.env.example            开发环境变量总览
```

生产流量路径为：浏览器 -> Nginx `80/443` -> 静态前端或回环地址上的 FastAPI。内置采集器随后端进程启动，因此生产配置固定为一个 Uvicorn worker；启动多个 worker 会重复采集、重复持久化和重复产生告警。核心采集器不应只放在 Docker 容器中，否则读取的是容器视角。

## 环境要求

- Ubuntu 24.04，或另行安装 Python 3.11+ 的 Ubuntu 22.04
- Python 3.11+
- Node.js `^20.19.0` 或 `>=22.12.0`
- npm（使用仓库锁文件执行 `npm ci`）
- 生产部署需要 Nginx

普通采集不需要 root。温度传感器不可用、个别进程权限不足或文件系统信息不可读时，接口会返回“不支持”或缺失字段，不会伪造数据。

## 本地开发

以下命令在仓库根目录执行。配置文件不包含默认管理员密码。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt

cp backend/.env.example backend/.env
cd backend
../.venv/bin/python -m app create-admin --username admin
../.venv/bin/python -m app serve
```

`create-admin` 会在终端中安全地交互读取并确认密码；项目没有明文默认密码，也不接受明文密码命令行参数。自动化初始化可将密码通过标准输入传给 `--password-stdin`，不要把密码写进脚本、Git、Shell 参数或环境模板。

另开终端启动前端：

```bash
cd frontend
npm ci
cp .env.example .env
npm run dev
```

开发服务明确监听所有接口：

- 前端：`http://192.168.100.130:5173`
- 后端：`http://192.168.100.130:8000`
- 健康检查：`http://192.168.100.130:8000/api/v1/health`

前端开发服务器把 `/api`（包括 WebSocket）代理到 `127.0.0.1:8000`。如果端口被修改，可用 `npm run dev -- --port 5174` 覆盖前端端口，并同步修改 `MONITOR_CORS_ORIGINS` 与代理目标。开发端口只能在可信局域网中临时开放。

## 初始化管理员

推荐始终使用交互模式：

```bash
cd backend
../.venv/bin/python -m app create-admin --username admin
```

用于受控自动化时：

```bash
printf '%s\n' "$ADMIN_PASSWORD" | ../.venv/bin/python -m app create-admin \
  --username admin --password-stdin
unset ADMIN_PASSWORD
```

请由密钥管理系统或交互输入提供 `ADMIN_PASSWORD`，不要将它保存到 `.env`。重复用户名会被拒绝，不会静默覆盖现有管理员。

## 配置

后端设置使用 `MONITOR_` 前缀。开发时读取 `backend/.env`；systemd 从 `/etc/server-monitor/server-monitor.env` 注入环境变量。关键配置如下：

| 变量 | 默认/生产示例 | 说明 |
| --- | --- | --- |
| `MONITOR_ENVIRONMENT` | `production` | 运行模式 |
| `MONITOR_HOST` | `127.0.0.1` | 开发用 `0.0.0.0`；生产仅回环监听 |
| `MONITOR_PORT` | `8000` | 后端端口；修改时同步修改 Nginx upstream |
| `MONITOR_DATABASE_URL` | `sqlite:////var/lib/server-monitor/monitor.db` | SQLite 持久化路径 |
| `MONITOR_CORS_ORIGINS` | `http://192.168.100.130` | 逗号分隔的精确来源，禁止使用 `*` |
| `MONITOR_COLLECTOR_ENABLED` | `true` | 启用主机采集器；启用时必须单 worker |
| `MONITOR_SAMPLE_INTERVAL_SECONDS` | `2` | 实时采样/推送间隔 |
| `MONITOR_PERSIST_INTERVAL_SECONDS` | `10` | 历史数据持久化间隔 |
| `MONITOR_RETENTION_DAYS` | `7` | 历史保留天数 |
| `MONITOR_CLEANUP_INTERVAL_SECONDS` | `3600` | 过期数据清理周期 |
| `MONITOR_PRIMARY_INTERFACE` | `ens33` | 重点展示的外部网卡 |
| `MONITOR_MAX_RATE_BYTES_PER_SECOND` | `107374182400` | 计数器异常速率保护上限 |
| `MONITOR_SESSION_TTL_SECONDS` | `28800` | 登录会话有效期 |
| `MONITOR_COOKIE_SECURE` | HTTP 为 `false` | 启用 HTTPS 后必须设为 `true` |
| `MONITOR_REQUEST_TIMEOUT_SECONDS` | `30` | 后端请求超时 |
| `MONITOR_LOGIN_RATE_LIMIT` | `5` | 登录窗口内最大尝试次数 |
| `MONITOR_LOGIN_RATE_WINDOW_SECONDS` | `60` | 登录限流窗口 |

前端 `VITE_API_BASE`、`VITE_WS_PATH`、`VITE_REQUEST_TIMEOUT_MS` 和 `VITE_CSRF_COOKIE_NAME` 是构建时变量。`VITE_DEV_HOST`、`VITE_DEV_PORT` 与 `VITE_PROXY_TARGET` 控制开发监听地址、端口和后端代理目标。生产默认使用同源相对路径，无需写入服务器 IP；`VITE_CSRF_COOKIE_NAME` 必须与 `MONITOR_CSRF_COOKIE_NAME` 一致。完整模板见 [`.env.example`](.env.example) 和 [`deploy/server-monitor.env.example`](deploy/server-monitor.env.example)。

速率由累计计数器差值除以单调时钟间隔计算。首次采样、计数器重置、系统重启和超过保护上限的异常值不会被当作真实速率。SQLite 使用 WAL；数据文件、用户、会话、告警规则和历史记录在服务重启后保留。

## API

除健康检查外，接口均要求已认证会话：

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `GET` | `/api/v1/health` | 存活检查 |
| `POST` | `/api/v1/auth/login` | 管理员登录 |
| `GET` | `/api/v1/auth/me` | 当前登录用户与会话状态 |
| `POST` | `/api/v1/auth/logout` | 退出登录 |
| `GET` | `/api/v1/system/summary` | 系统摘要 |
| `GET` | `/api/v1/metrics/current` | 当前指标 |
| `GET` | `/api/v1/metrics/history` | 1h/6h/24h/7d 历史 |
| `GET` | `/api/v1/network/interfaces` | 网卡与流量 |
| `GET` | `/api/v1/processes` | 进程搜索、排序与分页 |
| `GET/PUT` | `/api/v1/alerts/rules` | 告警阈值 |
| `GET` | `/api/v1/alerts/events` | 触发与恢复事件 |
| `GET/PUT` | `/api/v1/settings` | 运行时设置 |
| `WS` | `/api/v1/ws/metrics` | 每 2 秒实时指标 |

## 生产部署

下面的命令会创建系统用户并写入 `/opt`、`/etc`，需要你审核后自行使用 `sudo` 执行；本项目不会自动修改主机。示例假定代码安装在 `/opt/server-monitor`。

先检查版本并安装 Ubuntu 基础包：

```bash
python3 --version
node --version
npm --version
nginx -v

sudo apt update
sudo apt install python3 python3-venv python3-pip nginx
```

Ubuntu 仓库自带的 Node.js 版本可能低于前端要求。若 `node --version` 不满足 `^20.19.0` 或 `>=22.12.0`，请从 Node.js 官方发行渠道安装受支持版本后再继续，不要用 `--force` 绕过 `package.json` 的 engines 约束。

同样必须确认 `python3 --version` 不低于 3.11。Ubuntu 22.04 默认 Python 通常不满足要求，应并行安装受支持解释器及其 `venv` 包，并在下文用该解释器（例如 `python3.11`）替换 `python3`；不要修改 Ubuntu 的系统 `python3` 链接。

### 1. 安装代码和依赖

```bash
getent group server-monitor >/dev/null \
  || sudo groupadd --system server-monitor
id server-monitor >/dev/null 2>&1 \
  || sudo useradd --system --gid server-monitor \
    --home-dir /var/lib/server-monitor --shell /usr/sbin/nologin server-monitor
sudo install -d -o root -g root -m 0755 /opt/server-monitor
sudo install -d -o root -g root -m 0755 /etc/server-monitor
sudo install -d -o server-monitor -g server-monitor -m 0700 /var/lib/server-monitor

# 从仓库根目录复制；排除开发密钥、构建产物和依赖目录。
tar --exclude='backend/.env' --exclude='backend/.venv' --exclude='frontend/.env' \
  --exclude='backend/data' --exclude='*/__pycache__' --exclude='*.py[co]' \
  --exclude='frontend/node_modules' --exclude='frontend/dist' \
  --exclude='frontend/playwright-report' --exclude='frontend/test-results' \
  -cf - backend frontend deploy README.md \
  | sudo tar -xf - -C /opt/server-monitor
sudo chown -R root:root /opt/server-monitor

sudo python3 -m venv /opt/server-monitor/.venv
sudo /opt/server-monitor/.venv/bin/python -m pip install --upgrade pip
sudo /opt/server-monitor/.venv/bin/python -m pip install \
  -r /opt/server-monitor/backend/requirements.txt

sudo npm --prefix /opt/server-monitor/frontend ci
sudo npm --prefix /opt/server-monitor/frontend run build
```

代码和虚拟环境由 root 只读持有；运行用户仅能写 `/var/lib/server-monitor`。这能降低 API 进程被利用后篡改应用代码的风险。

### 2. 安装环境、systemd 与 Nginx

```bash
sudo install -o root -g server-monitor -m 0640 \
  /opt/server-monitor/deploy/server-monitor.env.example \
  /etc/server-monitor/server-monitor.env
sudoedit /etc/server-monitor/server-monitor.env

sudo install -o root -g root -m 0644 \
  /opt/server-monitor/deploy/server-monitor.service \
  /etc/systemd/system/server-monitor.service
sudo install -o root -g root -m 0644 \
  /opt/server-monitor/deploy/nginx.conf \
  /etc/nginx/sites-available/server-monitor
sudo ln -s /etc/nginx/sites-available/server-monitor \
  /etc/nginx/sites-enabled/server-monitor
```

若 `/etc/nginx/sites-enabled/default` 也使用 `default_server`，先确认没有承载其他站点，再移除该链接或取消其中一个配置的 `default_server`，否则 `nginx -t` 会报重复监听。改变 `MONITOR_PORT` 后，必须同步修改 Nginx 的 `server 127.0.0.1:8000`。

### 3. 初始化管理员并启动

先初始化数据库和管理员，再启用服务：

```bash
sudo -u server-monitor bash -c \
  'set -a; . /etc/server-monitor/server-monitor.env; set +a; \
   cd /opt/server-monitor/backend && \
   /opt/server-monitor/.venv/bin/python -m app create-admin --username admin'

sudo nginx -t
sudo systemctl daemon-reload
sudo systemctl enable --now server-monitor
sudo systemctl reload nginx

systemctl status server-monitor --no-pager
curl --fail http://127.0.0.1:8000/api/v1/health
curl --fail http://192.168.100.130/api/v1/health
```

生产访问地址为 `http://192.168.100.130`。Nginx 对局域网开放 80（以及配置 TLS 后的 443）；FastAPI 只绑定 `127.0.0.1:8000`，Vite 开发服务器不在生产运行。防火墙只允许可信局域网访问 80/443，不要对外开放 5173/8000。操作 UFW 前先运行 `sudo ufw status numbered` 核对现有规则，避免误删 SSH 或其他业务规则。

在确认管理连接不受影响后，可按实际局域网网段添加规则：

```bash
sudo ufw allow from 192.168.100.0/24 to any port 80 proto tcp
sudo ufw allow from 192.168.100.0/24 to any port 443 proto tcp
sudo ufw status numbered
```

若 5173/8000 已有放行规则，应依据 `ufw status numbered` 的实际编号逐条审核后删除，不能盲目复制固定编号。

### 4. HTTPS 与 Cookie

建议为主机配置局域网 DNS 名称，并通过内部 CA 或可信证书在 Nginx 启用 443。TLS 生效后：

1. 将 `MONITOR_COOKIE_SECURE=true`。
2. 把 `MONITOR_CORS_ORIGINS` 改为确切的 `https://主机名`。
3. 在 Nginx 添加证书和 `listen 443 ssl`，并将 HTTP 重定向到 HTTPS。
4. 执行 `sudo nginx -t` 后 reload Nginx，再重启 `server-monitor`。

直接使用私有 IPv4 地址通常无法签发公有 CA 证书。没有 HTTPS 时不能将 Cookie 标记为 Secure，否则浏览器不会发送登录会话；仍应把服务限制在可信局域网。

## DHCP 地址与 VMware 网络

`ens33` 的 `192.168.100.130` 来自 DHCP，租约更新后可能变化。地址变化时应使用 `ip -4 addr show dev ens33` 获取新地址，并同步更新浏览器书签、`MONITOR_CORS_ORIGINS` 和任何反向代理/DNS 配置。`docker0` 的 `172.17.0.1` 是 Docker 内部网桥，即使状态变为 UP 也不是外部访问地址。

优先方案是在 VMware 的 DHCP 服务中按 MAC `00:0c:29:02:88:11` 保留 `192.168.100.130`。不同 VMware Workstation/Fusion/ESXi 版本的入口不同；修改前确认该地址在正确的 VMnet、位于子网内且不会分配给其他设备。

若改用 Ubuntu Netplan 静态地址，先用以下命令确认默认网关、DNS、Netplan renderer 和实际 YAML 文件：

```bash
ip -4 addr show dev ens33
ip route show default
resolvectl status ens33
ls -l /etc/netplan
```

示例（网关和 DNS 仅为占位，必须替换为现场值）：

```yaml
network:
  version: 2
  ethernets:
    ens33:
      dhcp4: false
      addresses:
        - 192.168.100.130/24
      routes:
        - to: default
          via: 192.168.100.2 # 替换为 ip route 显示的实际网关
      nameservers:
        addresses:
          - 192.168.100.2   # 替换为实际 DNS
          - 1.1.1.1
```

选择 DHCP 池外且未被占用的地址，保留虚拟机控制台连接。写入 `/etc/netplan/*.yaml` 后应先运行 `sudo netplan try`，确认网络仍可达再 `sudo netplan apply`；不要在只有 SSH 的情况下盲目应用未经验证的配置。

## 测试与验收

后端：

```bash
source .venv/bin/activate
cd backend
python -m pytest
```

前端：

```bash
cd frontend
npm ci
npm run typecheck
npm test
npm run build
```

关键浏览器流程：

```bash
cd frontend
npx playwright install chromium
npm run test:e2e
```

在 Ubuntu 上可用以下命令交叉核对真实指标：`top`/`uptime`（CPU 与负载）、`free -h`（内存与 Swap）、`df -hT`（真实文件系统）以及 `ip -s link show ens33`（累计流量）。速率是两个采样点之间的平均值，不会与命令瞬时刷新完全相同，但应处于同一量级。

## 升级与备份

升级前备份数据库和环境文件。为了获得一致的 SQLite 备份，可短暂停止服务后复制数据库及可能存在的 WAL 文件：

```bash
sudo systemctl stop server-monitor
sudo cp -a /var/lib/server-monitor /var/lib/server-monitor.backup-YYYYMMDD-HHMMSS
sudo cp -a /etc/server-monitor/server-monitor.env \
  /etc/server-monitor/server-monitor.env.backup-YYYYMMDD-HHMMSS
```

替换 `/opt/server-monitor` 中的代码后重新安装锁定依赖并构建前端：

```bash
sudo /opt/server-monitor/.venv/bin/python -m pip install \
  -r /opt/server-monitor/backend/requirements.txt
sudo npm --prefix /opt/server-monitor/frontend ci
sudo npm --prefix /opt/server-monitor/frontend run build
sudo systemctl start server-monitor
sudo nginx -t && sudo systemctl reload nginx
```

确认健康检查、登录、WebSocket 和历史数据后，再按保留策略移除旧备份。不要在服务运行时只复制 `monitor.db` 而忽略 `-wal` 文件。

## 日志与故障排查

```bash
systemctl status server-monitor --no-pager
journalctl -u server-monitor -n 200 --no-pager
journalctl -u server-monitor -f
sudo tail -f /var/log/nginx/server-monitor.error.log
sudo ss -lntp | grep -E ':(80|443|8000|5173)\\b'
curl -v http://127.0.0.1:8000/api/v1/health
```

- Nginx 返回 502：确认 systemd 服务运行、`MONITOR_PORT` 与 Nginx upstream 一致、回环健康检查成功。
- 页面能打开但 API 401：除健康检查外均需登录；会话过期后前端会返回登录页。
- 登录后写请求 403：检查 Cookie 名、浏览器是否发送 Cookie、同源/CORS 设置，以及 HTTPS 下 `MONITOR_COOKIE_SECURE=true`。
- WebSocket 断线：前端会自动重连；持续失败时检查 Nginx Upgrade 头、浏览器网络面板和 `journalctl`。
- 没有温度：虚拟机或内核未暴露传感器时属于正常降级，不应填充模拟值。
- 部分进程字段为空：非 root 服务用户可能无权读取其他用户的完整进程信息，采集器会降级。
- 数据库只读或启动失败：检查 `/var/lib/server-monitor` 是否由 `server-monitor:server-monitor` 持有且权限为 0700。
- 指标或告警重复：检查是否绕过 unit 启动了第二个后端进程；启用内置采集器时只能有一个 worker。
- 宿主机无法访问：确认访问的是 `ens33` 当前 IPv4，而不是 `docker0`；检查 VMware 网络模式、防火墙和 DHCP 租约。

系统时区可用 `timedatectl status` 检查。数据库始终保存 UTC；将主机设置为 `Asia/Shanghai` 只影响系统显示，不应手工改写数据库时间。
