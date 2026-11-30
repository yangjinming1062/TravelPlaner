# 后端

后端使用 FastAPI 提供账户和旅行规划 API，通过 SQLAlchemy 和 Alembic 管理数据。四种规划模式都在运行时查询高德地图和 Serper，由支持函数调用的 OpenAI 兼容模型生成行程。

## 启动

从仓库根目录执行以下命令创建配置文件。首次部署时，用当前 Alembic 基线初始化空数据库。[配置模板](config.yaml.example)

```bash
cp backend/config.yaml.example backend/config.yaml
```

### Docker Compose

```bash
docker compose up -d --build backend
```

Compose 会启动后端及其 PostgreSQL 依赖，挂载配置文件。后端容器先执行数据库迁移，再启动 API。通过 `TRAVELPLANNER_DB_PASSWORD` 可设置 Compose 数据库密码，或用 `TRAVELPLANNER_DB_URI` 指定现有数据库连接。[Compose 配置](../docker-compose.yml)

### 本地开发

用与容器相同版本的 Python 创建虚拟环境，确保 `python3` 指向对应的解释器。数据库默认为 `backend/travelplanner.sqlite3`，也可配置 PostgreSQL。[Dockerfile](Dockerfile)

```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate
python -m pip install -r backend/requirements.txt
python -m alembic -c backend/migrations/alembic.ini upgrade head
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

两种方式的 API 都可通过 `http://localhost:8000` 访问。开启 `debug` 后，可查看 `/docs` 和 `/openapi.json`。`GET /health` 检查数据库能否查询规划任务表，并通过 `planning_configured` 报告必填的规划配置是否齐全。

## 配置

应用按 `TRAVELPLANNER_<配置名大写>` 环境变量、`backend/config.yaml`、默认值的顺序读取设置。用 `TRAVELPLANNER_CONFIG` 可指定其他 YAML 文件。

| 用途 | 配置项 |
| --- | --- |
| 高德地图 | `amap_key` 使用 Web 服务密钥，启用数字签名时同时填写 `amap_security_key` |
| 网页搜索 | `serper_api_key` |
| 规划模型 | 同时填写 `llm_api_key`、`llm_model`，使用其他兼容服务时设置 `llm_base_url`。模型需支持 Chat Completions 工具调用和 JSON 对象输出 |
| 数据库 | `db_uri` 支持 SQLite 和 PostgreSQL，后者使用 `postgresql+psycopg://` 连接串 |
| 登录会话 | `jwt_secret` 至少 32 字节。关闭 `debug` 时必须填写。可用 `python -c 'import secrets; print(secrets.token_urlsafe(48))'` 生成 |
| 跨域访问 | 用 `cors_origins` 指定前端来源，通过环境变量设置时用逗号分隔 |
| 邮件密码重置 | 同时填写 `smtp_host`、`smtp_sender`，如需认证则同时填写 `smtp_username`、`smtp_password`。账号需绑定邮箱 |

当 `/health` 的 `planning_configured` 为 `false` 时，创建任务返回 HTTP 503 和 `planning_not_configured`。

## 规划模式

| 模式 | 请求字段与处理方式 |
| --- | --- |
| 单一目的地 `single` | 用 `target` 指定目的地，查询往返交通、景点和住宿，生成逐日行程 |
| 沿途游玩 `route` | 用 `target` 指定终点，按路线查询经停候选。可通过 `max_stopovers`、`max_stopover_duration` 和 `max_detour_distance` 限制停留点数、单点停留小时数和去程总绕行公里数 |
| 多节点 `multi` | 用 `nodes_schedule` 按顺序提交各站的 `location`、`arrival_date` 和 `departure_date`，核对节点间交通与日期 |
| 智能推荐 `smart` | 根据 `max_travel_distance`（单程公里数）、`preferred_environment`、`avoid_regions` 和旅行偏好，从实时检索结果筛选、校验目的地 |

各模式均需填写 `source`、`departure_date` 和 `return_date`，并在本次请求或账户偏好中提供交通方式。本次请求显式设置的偏好优先生效。

模型可以查询地址、景点、住宿、餐饮、POI 详情、市内路线、天气和网页资料。后端校验行程日期、已查询地点、交通耗时和适用的规划约束。结果附地图链接和资料引用。费用依据可追溯的单价与用量计算。设置预算上限后，费用资料不足会使任务进入失败状态。[高德地图 SDK](../docs/amap_module_guide.md) · [模型工具指南](../docs/llm_tools_guide.md)

## API

账户接口位于 `/api/v1/user`。通过 `POST /register` 或 `POST /login` 获取 `token`，访问个人资料、偏好和规划接口时发送 `Authorization: Bearer <token>`。

- 个人资料使用 `GET /info`、`GET /profile` 和 `PUT /profile`。
- 旅行偏好使用 `GET /preferences` 和 `PUT /preferences`。
- 修改密码使用 `POST /password`。邮件重置使用 `GET /captcha?username=...` 和 `POST /reset-password`。

规划接口位于 `/api/v1/planning`。将下表中的 `{mode}` 替换为 `single`、`route`、`multi` 或 `smart`。

| 操作 | 接口 |
| --- | --- |
| 提交任务，返回整数任务 ID 和 HTTP 201 | `POST /{mode}-tasks` |
| 查询任务状态 | `GET /tasks/{mode}/{task_id}/status` |
| 读取已完成的行程 | `GET /{mode}-tasks/{task_id}/result` |
| 分页查询全部任务或指定模式任务 | `POST /tasks/list` 或 `POST /{mode}-tasks/list` |
| 设置收藏状态 | `PATCH /tasks/{mode}/{task_id}/favorite` |
| 删除任务 | `DELETE /{mode}-tasks?taskIds={task_id}` |
| 查询个人规划统计 | `GET /stats` |

提交后轮询任务状态。状态依次为 `pending`、`processing`，最终进入 `completed` 或 `failed`。任务失败时，状态响应中的 `error_code` 和 `error` 提供原因。规划配置齐全时，后台处理器随 API 启动，并可重新领取租约已过期的任务。

## 代码结构

| 路径 | 职责 |
| --- | --- |
| `main.py`、`config.py` | 应用入口、配置、健康检查和后台任务生命周期 |
| `api/v1/` | 用户与规划路由 |
| `modules/planning/` | 规划策略、地图和搜索结果校验、模型工具与任务处理 |
| `modules/amap/`、`modules/llm/` | 高德地图服务及 Chat Completions 客户端 |
| `modules/user/` | JWT、Argon2 密码哈希、用户偏好和邮件验证码 |
| `migrations/` | `users`、`password_resets` 和 `planning_tasks` 的 Alembic 迁移。四种模式共用任务表，统一保存输入、状态和结果 |

## 测试

在仓库根目录运行以下命令。测试默认使用临时 SQLite 数据库，地图、搜索和模型的 HTTP 响应由测试替身提供。设置 `TRAVELPLANNER_TEST_DB_URI` 可让同一套测试使用指定的 PostgreSQL 测试库。

```bash
python -m pip install pytest httpx2
python -m pytest -q backend/tests
```
