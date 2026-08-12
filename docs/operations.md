# 运维与故障排查

## 常用检查

```bash
systemctl status server-monitor --no-pager
journalctl -u server-monitor -n 200 --no-pager
journalctl -u server-monitor -f
sudo nginx -t
sudo tail -n 100 /var/log/nginx/server-monitor.error.log
sudo ss -lntp | grep -E ':(80|443|8000|5173)\b'
curl -v http://127.0.0.1:8000/api/v1/health
```

## 指标核对

在 Ubuntu 上使用系统工具交叉核对：

```bash
top
free -h
df -hT
ip -s link show ens33
```

速率是两个采样点之间的平均值，与命令的瞬时刷新不必完全相同，但应处于同一量级。CPU 温度依赖宿主机是否暴露传感器；VMware 中显示“不支持”通常是正常降级。

## 常见问题

- **Nginx 返回 502**：确认 `server-monitor` 正在运行，环境文件端口与 Nginx upstream 一致。
- **API 返回 401**：除健康检查外所有接口都需要登录。会话过期后重新登录。
- **写请求返回 403**：检查会话 Cookie、CSRF Cookie、同源配置，以及 HTTPS 环境中的 `MONITOR_COOKIE_SECURE=true`。
- **WebSocket 断线**：检查 Nginx Upgrade 头、浏览器网络面板和服务日志；前端会按指数退避自动重连。
- **Errno 97 / Address family not supported**：确认 systemd unit 的 `RestrictAddressFamilies` 包含 `AF_NETLINK`，然后执行 `sudo systemctl daemon-reload && sudo systemctl restart server-monitor`。
- **没有温度数据**：硬件或虚拟化平台未暴露传感器，不应填充模拟值。
- **部分进程字段为空**：非 root 用户可能无权读取其他用户的完整进程信息，采集器会降级。
- **数据库只读**：确认 `/var/lib/server-monitor` 属于 `server-monitor:server-monitor` 且权限为 `0700`。
- **指标或告警重复**：检查是否启动了第二个后端进程。内置采集器只能使用一个 worker。
- **宿主机无法访问**：确认使用主网卡当前 IPv4，而不是 `docker0`；检查 VMware 网络模式、防火墙和 DHCP 租约。

## 管理员密码重置

```bash
sudo -u server-monitor bash -c \
  'set -a; . /etc/server-monitor/server-monitor.env; set +a; \
   cd /opt/server-monitor/backend && \
   /opt/server-monitor/.venv/bin/python \
   -m app create-admin --username admin --replace'
```

重置会撤销该用户现有会话，不会删除历史指标、告警规则或事件。

## 数据与时间

- SQLite 数据库、用户、会话、规则和历史记录位于配置的数据目录。
- 数据库存储 UTC；界面按 `Asia/Shanghai` 展示。
- 默认每 10 秒持久化一次，保留 7 天，过期数据由后台任务清理。
- 升级或迁移前停止服务并备份整个数据目录。
