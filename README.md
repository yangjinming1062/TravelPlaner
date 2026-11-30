## TravelPlanner 旅行规划系统

一个全栈旅行规划应用。支持单一目的地、沿途游玩、多节点与智能推荐四种规划模式，并提供用户注册登录、个人资料与旅行偏好管理、规划收藏与统计等功能。

### 功能特性
- **多种规划模式**: 单一目的地规划、沿途游玩规划、多节点规划、智能推荐规划
- **用户系统**: 注册/登录、资料与密码修改、旅行偏好管理
- **结果收藏与统计**: 规划结果收藏、个人规划统计数据
- **前后端分离**: 前端 Vite + React + Tailwind（shadcn/ui），后端 FastAPI
- **可选 Docker 部署**: 一条命令启动前后端

### 界面预览（来自 `resources/`）
> 以下截图位于仓库 `resources/` 目录，可直接在 GitHub 上查看大图。

![首页](resources/screenshot-index.png)

![偏好设置向导](resources/screenshot-perferences-setup.png)

![单一目的地规划](resources/screenshot-planning-single.png)

![沿途游玩规划](resources/screenshot-planning-route.png)

![多节点规划](resources/screenshot-planning-multi.png)

![智能推荐规划](resources/screenshot-planning-smart.png)

![用户中心](resources/screenshot-user-center.png)

## 技术栈

- 前端使用 React、Vite 和 Tailwind CSS。
- 后端使用 Python 3.13、FastAPI、SQLAlchemy 2 和 Alembic。
- Docker Compose 使用 PostgreSQL。本地默认使用 SQLite，也可配置 PostgreSQL。
- 规划使用高德地图 Web 服务、Serper 搜索和支持函数调用的 OpenAI 兼容模型。

## 快速开始

在仓库根目录复制配置，填写 `amap_key`、`serper_api_key`、`llm_api_key` 和 `llm_model`。模型需要支持 Chat Completions 的 `tools` 和 JSON 对象输出。若使用兼容服务，设置 `llm_base_url`。建议同时设置固定的 `jwt_secret`，可用 `python -c 'import secrets; print(secrets.token_urlsafe(48))'` 生成。

```bash
cp backend/config.yaml.example backend/config.yaml
```

### Docker

```bash
docker compose up -d --build
```

前端入口为 `http://localhost`，后端入口为 `http://localhost:8000`。后端容器启动前会执行 Alembic 迁移。可通过 `TRAVELPLANNER_DB_PASSWORD` 设置 Compose 数据库密码，通过 `TRAVELPLANNER_DB_URI` 指向已有 PostgreSQL 实例。

### 本地开发

在仓库根目录执行以下命令。当前版本使用新的 Alembic 基线，首次启动请连接空库。

```bash
python3.13 -m venv backend/.venv
source backend/.venv/bin/activate
python -m pip install -r backend/requirements.txt
python -m alembic -c backend/migrations/alembic.ini upgrade head
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

前端使用 Node.js 22 或更高版本。在另一个终端执行以下命令。

```bash
cd frontend
npm ci
npm run dev
```

### 后端配置

环境变量 `TRAVELPLANNER_<大写配置名>` 的优先级高于 `backend/config.yaml`。用 `TRAVELPLANNER_CONFIG` 可以指定其他配置文件。开启 `debug` 后，可在 `http://localhost:8000/docs` 查看接口文档。`GET /health` 会返回数据库状态和 `planning_configured`。

密码重置通过配置文件中的 `smtp_*` 项启用，需要账号绑定邮箱。生产环境请设置独立的 `jwt_secret` 并关闭 `debug`。

## 规划模式

| 模式 | 输入与结果 |
| --- | --- |
| 单一目的地 | 查询指定目的地的景点和住宿，安排往返交通、逐日游览和行程亮点 |
| 沿途游玩 | 按路线采样查询附近兴趣点，核算实际绕行和停留上限，再安排目的地游览 |
| 多节点 | 按指定顺序和到离日期核算节点间交通，生成各节点日程 |
| 智能推荐 | 从实时搜索资料中筛选目的地，用地图确认地点和单程距离，再核对回避条件、日期与预算 |

用户偏好作为默认值，本次任务的显式设置优先。规划提交返回任务 ID，后端持久化处理状态，客户端可以轮询状态并在完成后读取结果。结果附地图链接和引用资料，费用由可追溯的参考单价和用量计算。缺少价格时费用显示为待估算。设置预算上限后，费用资料不足会在任务状态中说明原因。日期和时段按当地日历计算。

高德提供驾车、铁路或长途客车线路时使用查询结果。飞机及缺少高德线路的公共交通使用可核对的公开交通资料。沿途游玩可为地面交通查找经停点，飞机行程按查询到的起终点航线安排。交通时刻是规划建议，具体班次、门票、营业和天气以出行时的查询结果为准。

地图与模型工具见 [高德地图 SDK](docs/amap_module_guide.md) 和 [模型工具指南](docs/llm_tools_guide.md)。

## API 概览（Base: `/api/v1`）

> 后端启动后访问 `http://localhost:8000/docs`可以直接查看接口文档，以下接口仅供参考。

### 用户相关（`/api/v1/user`）
- `POST /register` 注册
- `POST /login` 登录（返回 `token`）
- `GET /captcha` 通过已绑定的邮箱发送重置验证码
- `POST /reset-password` 使用邮件验证码重置密码
- `GET /profile` 获取完整档案（需 `Authorization: Bearer <token>`）
- `GET /info` 获取基本信息
- `PUT /profile` 更新基本信息
- `POST /password` 修改密码
- `GET/PUT /preferences` 获取/更新旅行偏好

### 规划相关（`/api/v1/planning`）
- 单一目的地：`POST /single-tasks`、`POST /single-tasks/list`、`GET /single-tasks/{task_id}/result`
- 沿途游玩：`POST /route-tasks`、`POST /route-tasks/list`、`GET /route-tasks/{task_id}/result`
- 多节点：`POST /multi-tasks`、`POST /multi-tasks/list`、`GET /multi-tasks/{task_id}/result`
- 智能推荐：`POST /smart-tasks`、`POST /smart-tasks/list`、`GET /smart-tasks/{task_id}/result`
- 通用：`GET /tasks/{task_type}/{task_id}/status`（任务状态）、`PATCH /tasks/{task_type}/{task_id}/favorite`（收藏）
- 统计：`GET /stats` 用户规划统计

前端在开发模式下默认读取 `VITE_API_BASE_URL`（若未设置则回退 `http://localhost:8000/api/v1`）。
- `POST /tasks/list` 查询所有模式，可按状态、类型及标题筛选。各模式支持 `DELETE /{mode}-tasks?taskIds=编号`。
- 轮询状态响应中的 `error_code` 和 `error` 提供失败原因。

## 测试

```bash
python -m pip install pytest httpx2
python -m pytest -q backend/tests
```

测试运行时隔离地图、搜索和模型的 HTTP 响应。可设置 `TRAVELPLANNER_TEST_DB_URI` 并指向专用测试数据库，在 PostgreSQL 上执行同一套业务测试。
