# 测试目录

测试按所属运行时就近维护，根目录用于给出统一入口：

- `backend/tests/`：pytest 单元测试和 FastAPI REST/WebSocket 集成测试。
- `frontend/tests/unit/`：Vitest 组件、格式化、API 与实时重连测试。
- `frontend/tests/e2e/`：Playwright 桌面和手机关键流程测试。

在仓库根目录运行完整验证：

```bash
.venv/bin/python -m pytest backend/tests
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend run test:e2e
```

真实后端验收需先启动两端服务，再通过环境变量提供临时测试账户：

```bash
E2E_USERNAME=admin E2E_PASSWORD='从安全渠道提供' \
  npm --prefix frontend run test:e2e:real
```
