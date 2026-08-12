# Ubuntu 部署指南

本文说明如何把项目部署到一台 Ubuntu 主机。监控后端必须直接运行在目标主机上，才能读取该主机的 `/proc`、`/sys`、网卡和进程信息。

生产拓扑：

```text
浏览器 -> Nginx :80/:443 -> Vue 静态文件
                         -> FastAPI 127.0.0.1:8000
                                      -> psutil
                                      -> SQLite
```

内置采集器随 FastAPI 生命周期启动，因此生产环境固定使用一个 Uvicorn worker。不要把核心采集器只运行在 Docker 容器中，也不要为同一数据库启动多个后端实例。

## 1. 环境要求

- Ubuntu 24.04，或安装了 Python 3.11+ 的 Ubuntu 22.04
- Python 3.11+
- Node.js `^20.19.0` 或 `>=22.12.0`
- npm、Git、Nginx

先确认版本：

```bash
python3 --version
node --version
npm --version
nginx -v
```

不要使用 `--force` 绕过 Node.js engines 约束。Node 18 无法构建当前前端依赖。

## 2. 创建运行用户并获取代码

```bash
getent group server-monitor >/dev/null \
  || sudo groupadd --system server-monitor
id server-monitor >/dev/null 2>&1 \
  || sudo useradd --system --gid server-monitor \
    --home-dir /var/lib/server-monitor \
    --shell /usr/sbin/nologin server-monitor

sudo install -d -o root -g root -m 0755 /etc/server-monitor
sudo install -d -o server-monitor -g server-monitor -m 0700 \
  /var/lib/server-monitor

sudo git clone https://github.com/ly-qust/servers-jiankong.git \
  /opt/server-monitor
```

若 `/opt/server-monitor` 已存在，不要重复克隆，按照“升级”章节操作。

## 3. 安装依赖并构建

```bash
sudo python3 -m venv /opt/server-monitor/.venv
sudo /opt/server-monitor/.venv/bin/python -m pip install --upgrade pip
sudo /opt/server-monitor/.venv/bin/python -m pip install \
  -r /opt/server-monitor/backend/requirements.txt

sudo npm --prefix /opt/server-monitor/frontend ci
sudo npm --prefix /opt/server-monitor/frontend run build

test -f /opt/server-monitor/frontend/dist/index.html \
  && echo "frontend build ready"
```

## 4. 安装配置

```bash
sudo install -o root -g server-monitor -m 0640 \
  /opt/server-monitor/deploy/server-monitor.env.example \
  /etc/server-monitor/server-monitor.env
sudoedit /etc/server-monitor/server-monitor.env
```

至少检查以下项目：

```dotenv
MONITOR_ENVIRONMENT=production
MONITOR_HOST=127.0.0.1
MONITOR_PORT=8000
MONITOR_DATABASE_URL=sqlite:////var/lib/server-monitor/monitor.db
MONITOR_CORS_ORIGINS=http://192.168.100.130
MONITOR_COLLECTOR_ENABLED=true
MONITOR_PRIMARY_INTERFACE=ens33
MONITOR_COOKIE_SECURE=false
```

将 IP 和主网卡改为目标主机的实际值。使用 HTTP 时 Cookie Secure 必须为 `false`；配置 HTTPS 后改为 `true`。

安装服务和站点配置：

```bash
sudo install -o root -g root -m 0644 \
  /opt/server-monitor/deploy/server-monitor.service \
  /etc/systemd/system/server-monitor.service
sudo install -o root -g root -m 0644 \
  /opt/server-monitor/deploy/nginx.conf \
  /etc/nginx/sites-available/server-monitor
sudo ln -s /etc/nginx/sites-available/server-monitor \
  /etc/nginx/sites-enabled/server-monitor
```

如果默认 Nginx 站点同样使用 `default_server`，确认它没有承载其他业务后再移除 `/etc/nginx/sites-enabled/default`。

## 5. 初始化管理员并启动

项目没有默认密码。管理员密码通过终端交互输入，不应写入仓库或 `.env`。

```bash
sudo -u server-monitor bash -c \
  'set -a; . /etc/server-monitor/server-monitor.env; set +a; \
   cd /opt/server-monitor/backend && \
   /opt/server-monitor/.venv/bin/python \
   -m app create-admin --username admin'

sudo nginx -t
sudo systemctl daemon-reload
sudo systemctl enable --now server-monitor
sudo systemctl enable --now nginx
sudo systemctl reload nginx
```

验证：

```bash
systemctl status server-monitor --no-pager
curl --fail http://127.0.0.1:8000/api/v1/health
curl --fail http://127.0.0.1/api/v1/health
sudo ss -lntp | grep -E ':(80|8000)\b'
```

FastAPI 应只监听 `127.0.0.1:8000`，外部用户只访问 Nginx 的 80/443。生产环境不运行 Vite，也不开放 5173。

## 6. 防火墙与 DHCP

操作 UFW 前先检查现有规则，确保 SSH 已放行：

```bash
sudo ufw status numbered
sudo ufw allow from 192.168.100.0/24 to any port 80 proto tcp
sudo ufw allow from 192.168.100.0/24 to any port 443 proto tcp
```

`192.168.100.130` 来自 DHCP，地址可能变化。优先在 VMware DHCP 服务中按网卡 MAC 做地址保留；也可使用 Netplan 配置静态地址，但应先运行 `sudo netplan try`。`docker0` 是容器网桥，不能作为面板访问地址。

## 7. 升级

先备份状态，再更新代码：

```bash
sudo systemctl stop server-monitor
sudo cp -a /var/lib/server-monitor \
  "/var/lib/server-monitor.backup-$(date +%Y%m%d-%H%M%S)"

cd /opt/server-monitor
sudo git pull --ff-only
sudo /opt/server-monitor/.venv/bin/python -m pip install \
  -r backend/requirements.txt
sudo npm --prefix frontend ci
sudo npm --prefix frontend run build
sudo install -o root -g root -m 0644 \
  deploy/server-monitor.service \
  /etc/systemd/system/server-monitor.service

sudo systemctl daemon-reload
sudo systemctl restart server-monitor
sudo nginx -t && sudo systemctl reload nginx
curl --fail http://127.0.0.1/api/v1/health
```

SQLite 使用 WAL。不要在服务运行时只复制 `monitor.db` 而忽略 `monitor.db-wal`。
