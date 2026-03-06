# 项目架构文档

> 本文档随需求实现进度更新：每完成一个功能模块，会更新对应章节与实现状态。

## 1. 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| 后端 | FastAPI | 异步、流式响应、OpenAPI |
| 前端 | HTML / CSS / JavaScript | 可选 Alpine.js 或 Vue |
| 数据库 | SQLite | 初期；表结构兼容后续迁移 PostgreSQL |
| AI | 多模型（Providers） | 用户级默认 provider；聊天、搜题、批改、计划生成统一调用 |
| 认证 | JWT（Bearer） | 已实现（passlib/bcrypt + python-jose） |

## 2. 目录结构（规划）

```
studyPlatV2/
├── app/                    # 后端应用
│   ├── main.py             # FastAPI 入口
│   ├── config.py           # 配置（含 GLM API 等）
│   ├── database.py         # 数据库连接与会话
│   ├── models/             # ORM / 数据模型
│   ├── schemas/            # Pydantic 请求/响应模型
│   ├── routers/            # 路由（auth, chat, search, homework, plans, checkins, wrong_questions, materials, admin）
│   ├── services/           # 业务逻辑（含 GLM 调用封装）
│   └── utils/              # 通用工具
├── static/                 # 前端静态资源
│   ├── css/
│   ├── js/
│   └── uploads/            # 用户上传文件（图片、资料等）
├── templates/              # HTML 模板（若用服务端渲染部分页面）
├── tests/                  # 测试
├── docs/                   # 文档（本目录）
│   ├── README.md
│   ├── architecture.md     # 本文档
│   └── plans/
├── requirements.txt
└── README.md
```

*实际目录以当前代码为准，完成各模块后会在此同步。*

## 3. 模块与职责

| 模块 | 职责 | 实现状态 |
|------|------|----------|
| 认证 (auth) | 注册、登录、当前用户、JWT 鉴权 | 已完成（`app/routers/auth.py`, `app/dependencies.py`, `app/utils/security.py`） |
| 模型设置 (settings) | 用户默认 provider；用户 API Key 管理（加密落库） | 已完成（`app/routers/settings.py`, `app/schemas/settings.py`, `app/utils/crypto.py`, `app/models/user_api_credential.py`） |
| 聊天 (chat) | 与 AI 对话、流式输出、历史记录 | 已完成（数据层：`app/models/chat.py`；schema：`app/schemas/chat.py`） |
| 拍照搜题 (search) | 上传题目图、调用 GLM 看图解题 | 未开始 |
| 批改作业 (homework) | 上传作业、AI 批改、结果展示与「加入错题集」 | 未开始 |
| 学习计划 (plans) | 计划 CRUD、计划项、AI 生成计划 | 未开始 |
| 打卡 (checkins) | 按日打卡、关联计划项 | 未开始 |
| 错题集 (wrong_questions) | 从搜题/批改加入、列表与删除 | 未开始 |
| 学习资料 (materials) | 搜索/浏览、用户上传、收藏 | 未开始 |
| 管理后台 (admin) | 管理员录入/维护公共学习资料 | 未开始 |
| 公共 (config, database) | 配置、数据库 | 已完成（`app/config.py`, `app/database.py`） |
| LLM Providers (services) | Provider 适配、统一调用入口（含流式/多模态） | 已完成（v2：按用户加密凭据调用；`app/services/llm.py` 统一入口；`app/services/glm.py` 支持注入 api_key/model/base_url + 流式） |

*每完成一个模块，将「实现状态」改为「已完成」并补充关键文件路径与简要说明。*

## 4. 数据表概要

（实现后按实际表结构在此列出，便于查阅。）

- **users** — 用户账号（id, username 唯一, hashed_password, is_admin, default_provider, created_at）
- **user_api_credentials** — 用户 API 凭据（user_id + provider 唯一；api_key_encrypted；created_at, updated_at）
- **chat_sessions** — 聊天会话（user_id, title, created_at）
- **chat_messages** — 聊天消息（session_id, role, content, created_at）
- **search_records** — 拍照搜题记录
- **homework_records** — 批改作业记录
- **wrong_questions** — 错题集
- **plans / plan_items** — 学习计划与计划项
- **checkins** — 打卡记录
- **materials** — 学习资料
- **favorites** — 收藏夹（用户 + 资料 id）

*具体字段在实现数据库迁移或 ORM 后补充到本节。*

## 5. API 端点索引

（实现后按实际路由在此列出，便于对接前端与后续修改。）

- 认证：`POST /api/auth/register`（注册）, `POST /api/auth/login`（登录）, `GET /api/auth/me`（当前用户，需 Bearer token）
- 模型设置：`GET /api/settings/llm`, `PUT /api/settings/llm/default`, `PUT /api/settings/llm/credentials`, `DELETE /api/settings/llm/credentials/{provider}`
- 聊天：`POST /api/chat`（流式 SSE，对话并写入 history）, `GET /api/chat/sessions`（当前用户会话列表）, `GET /api/chat/sessions/{id}/messages`（会话消息列表）
- 搜题：`POST /api/search/photo`
- 批改：`POST /api/homework/grade`
- 计划：`/api/plans`, `/api/plans/{id}/items`, `POST /api/plans/generate`
- 打卡：`GET/POST /api/checkins`
- 错题：`GET/POST/DELETE /api/wrong-questions`
- 资料：`GET/POST /api/materials`, `GET/POST/DELETE /api/materials/favorites`
- 管理：`/api/admin/materials` 等

*每实现一批接口，在本节补充方法、路径与简要说明。*

## 6. 配置与环境

- **环境变量**：\n+  - `DATABASE_URL`（默认 `sqlite+aiosqlite:///./study.db`）\n+  - `SECRET_KEY`（JWT 签名）\n+  - `CREDENTIALS_ENCRYPTION_KEY`（用户 API Key 的加密密钥）\n+  - `GLM_API_KEY`（可选，仅用于本地开发/兼容；正式以“用户自带 key”为准）
- **开发/生产**：开发用 SQLite 文件；生产可换 PostgreSQL，配置通过环境变量切换

---

*文档更新约定：每完成一个需求/模块，更新对应「实现状态」、目录结构（若有变更）、数据表与 API 索引。*
