# SudoThink Blog

一个前后端分离的博客系统，包含公开站点和独立域名的管理后台。

- 内容管理：富文本文章、分类标签、精选文章、“关于我”、评论审核与打赏。
- 站点功能：深浅色主题、工具箱、音乐播放和待办邮件提醒。
- 运维支持：阿里云 OSS/CDN、请求日志与 Celery 异步任务。

## 技术栈

| 部分 | 技术 |
| --- | --- |
| 后端 | Python 3.15+、Sanic、Tortoise-ORM / Aerich、Pydantic、PyJWT |
| 前端 | Node.js 22+、Vue 3、TypeScript、Vite、Element Plus |
| 数据与任务 | MySQL 8、Redis 7、Celery、RabbitMQ |
| 部署 | Docker Compose、NGINX |

## Docker 部署

应用 Compose 仅管理 `backend`、`frontend`、`worker`、`beat`。MySQL、Redis、RabbitMQ 和 NGINX 需自行部署，并接入应用使用的外部网络。

1. 按[网络配置说明](./docs/deployment-reference.md#docker-外部网络)准备服务与网络。
2. 在项目根目录执行 `test -f .env || cp .env.example .env`，填写服务地址、凭据、管理员账号及网络名称，详见 [.env.example](./.env.example)。MySQL 账号和 RabbitMQ 用户需提前创建并授权。
3. 按[站点域名配置](./docs/deployment-reference.md#站点域名配置)在 `.env` 中填写公开站和管理站域名、CORS，准备 DNS 与 HTTPS 证书。
4. 构建并初始化应用：

```bash
docker compose config --quiet
docker compose build backend frontend

# 仅首次部署：创建数据库、表和管理员
docker compose run --rm backend python scripts/init_db.py

docker compose up -d backend frontend worker beat
docker compose ps
```

初始化不会创建 MySQL 账号或重置已有管理员密码。启用静态资源 CDN 时，须在启动前完成[资源上传与刷新](./docs/deployment-reference.md#前端静态资源通过-cdn-发布)。

应用启动后，从前端容器导出构建生成的 `/opt/sudothink/sudothink.conf` 并安装到外部 NGINX，检查并重载，详见 [HTTPS 配置](./docs/deployment-reference.md#https-与外部-nginx)。公开站点也可通过 `http://服务器IP:8100/` 访问，管理后台使用配置的独立域名。

```bash
curl --fail http://服务器IP:8100/api/health
docker compose logs --tail=100 backend worker beat
```

健康检查应返回 `code: 0`、`data.status: "ok"`，且 `data.checks` 中各依赖均为 `true`。

## 更新应用

拉取代码后执行；启用 CDN 时，先完成资源上传与刷新，再切换容器：

```bash
git pull --ff-only
docker compose config --quiet
docker compose build backend frontend
docker compose run --rm --no-deps backend python scripts/upgrade_site_content.py
docker compose up -d --force-recreate backend frontend worker beat
docker exec nginx-container nginx -t && docker exec nginx-container nginx -s reload
```

`nginx-container` 替换为实际容器名。`.env` 修改后需重新创建容器；站点域名或其他前端构建变量修改后需重新构建前端，域名变更后还需重新安装生成的 NGINX 配置。backend、worker、beat 应保持相同版本。

## 本地运行

准备 Python 3.15+、Node.js 22+ 及可访问的 MySQL、Redis、RabbitMQ。复制 `.env.example` 为 `.env`，填写凭据，将服务地址改为宿主机可访问的地址，并设置：

```dotenv
APP_ENV=development
APP_DEBUG=true
PUBLIC_SITE_URL=http://sudothink.test:8100
ADMIN_SITE_HOST=admin.sudothink.test
CORS_ORIGINS=http://localhost:8100,http://sudothink.test:8100,http://admin.sudothink.test:8100
VITE_API_BASE_URL=/api
```

后端（先激活 Python 环境）：

```bash
cd backend
pip install -r requirements.txt
python scripts/init_db.py  # 已有数据库改用 scripts/upgrade_site_content.py
python main.py
```

前端（另开终端）：

```bash
cd frontend
npm ci
npm run dev
```

前端默认访问 `http://localhost:8100/`，通过 Vite 将 `/api` 代理到 `http://localhost:8000`。本地管理后台需按[本地域名调试](./docs/deployment-reference.md#本地域名调试)配置。

在 `backend` 目录、同一 Python 环境中，分别启动任务进程：

```bash
celery -A app.celery_app:celery_app worker --loglevel=INFO

# 另开终端
mkdir -p data
celery -A app.celery_app:celery_app beat --loglevel=INFO --schedule=data/celerybeat-schedule
```

阅读数延迟写回依赖 worker；待办提醒还需 beat 和 [SMTP 配置](./docs/deployment-reference.md#待办邮件提醒)。

## 详细文档

- [部署配置参考](./docs/deployment-reference.md)：网络、域名、HTTPS、环境变量、OSS/CDN 与邮件配置。
- [功能使用说明](./docs/features.md)：内容管理、工具箱、音乐、打赏与评论。
- [开发机制与接口](./docs/development.md)：异步任务、阅读计数、请求记录与 API。
