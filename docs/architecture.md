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
| 拍照搜题 (search) | 上传题目图、调用 GLM 看图解题 | 已完成（`app/models/search.py`, `app/schemas/search.py`, `app/routers/search.py`） |
| 批改作业 (homework) | 上传作业、AI 批改、结果展示与「加入错题集」 | 已完成（`app/models/homework.py`, `app/schemas/homework.py`, `app/routers/homework.py`） |
| 学习计划 (plans) | 计划 CRUD、计划项、AI 生成计划 | 已完成（`app/models/plan.py`, `app/schemas/plan.py`, `app/routers/plans.py`）（旧版，保留兼容） |
| 每日任务 (daily_tasks) | 按日期管理每日学习任务，替代原多计划概念 | 已完成（`app/models/daily_task.py`, `app/schemas/daily_task.py`, `app/routers/daily_tasks.py`） |
| 打卡 (checkins) | 基于每日任务完成度的只读打卡统计 | 已完成（`app/models/checkin.py`, `app/routers/checkins.py`）（新版：历史快照 + 实时计算） |
| 错题集 (wrong_questions) | 从搜题/批改加入、列表与删除 | 已完成（`app/models/wrong_question.py`, `app/schemas/wrong_question.py`, `app/routers/wrong_questions.py`） |
| 学习资料 (materials) | 搜索/浏览、用户上传、收藏 | 已完成（`app/models/material.py`, `app/routers/materials.py`） |
| 管理后台 (admin) | 管理员录入/维护公共学习资料 | 已完成（`app/routers/admin.py`） |
| 个人中心 (account) | 账号信息与用户资料管理 | 已完成（`app/models/user_profile.py`, `app/schemas/account.py`, `app/routers/account.py`） |
| 公共 (config, database) | 配置、数据库 | 已完成（`app/config.py`, `app/database.py`） |
| LLM Providers (services) | Provider 适配、统一调用入口（含流式/多模态） | 已完成（v2：按用户加密凭据调用；`app/services/llm.py` 统一入口；`app/services/glm.py` 支持注入 api_key/model/base_url + 流式） |

*每完成一个模块，将「实现状态」改为「已完成」并补充关键文件路径与简要说明。*

## 4. 数据表概要

（实现后按实际表结构在此列出，便于查阅。）

- **users** — 用户账号（id, username 唯一, **email 唯一主标识**, hashed_password, is_admin, default_provider, **default_provider_text, default_provider_vision, default_provider_general**（按能力类型的默认 provider）, created_at）
- **user_profiles** — 用户扩展资料（user_id 主键/唯一外键, avatar_url, gender, school, birthday, signature, created_at, updated_at；一对一关联 users）
- **user_api_credentials** — 用户 API 凭据（user_id + provider 唯一；api_key_encrypted；created_at, updated_at）
- **user_llm_config** — 每 (user, provider, capability_type) 的配置（id, user_id, provider, capability_type, base_url, model_name, created_at；唯一约束 (user_id, provider, capability_type)）
- **chat_sessions** — 聊天会话（user_id, title, created_at）
- **chat_messages** — 聊天消息（session_id, role, content, created_at）
- **search_records** — 拍照搜题记录（id, user_id, image_path, question_text, answer_text, created_at）
- **wrong_questions** — 错题集（id, user_id, source, source_id, question_summary, detail_json, reviewed, notes, created_at）
- **plans / plan_items** — 学习计划与计划项（plans: id, user_id, title, is_ai_generated, created_at, updated_at；plan_items: id, plan_id, content, done, completed_at, created_at）（旧版，保留兼容）
- **daily_tasks** — 每日任务（id, user_id, date, content, done, order_index, created_at, updated_at；索引 (user_id, date, order_index)）（新版，按 `2026-03-06-plans-daily-tasks-design.md` 设计）
- **checkins** — 打卡历史快照（id, user_id, date（按用户唯一）, checked, total_tasks, completed_tasks, created_at, updated_at）（新版：由系统根据 daily_tasks 生成，非用户手动创建）
- **materials** — 学习资料（id, title, description, type(link/file), url, file_path, source(user/admin), owner_id, visibility(private/public), created_at）
- **favorites** — 收藏夹（id, user_id, material_id, created_at；唯一约束 (user_id, material_id)）

*具体字段在实现数据库迁移或 ORM 后补充到本节。*

## 5. API 端点索引

（实现后按实际路由在此列出，便于对接前端与后续修改。）

- 认证：`POST /api/auth/register`（注册：body 含 username、email、password；校验格式与唯一性，错误返回 400 且 `detail`+`code`，参见 register-design）, `POST /api/auth/login`（登录：body 含 identifier（用户名或邮箱）、password；先邮箱后用户名匹配）, `GET /api/auth/me`（当前用户，需 Bearer token；JWT sub 为 email）, `POST /api/auth/logout`（登出：无服务端状态，前端收到 200 后清除 token）
- 模型设置：`GET /api/settings/llm`（返回 text/vision/general 三能力，每项含 default_provider 与 providers 列表：provider, has_key, base_url, model_name）, `PUT /api/settings/llm/default`（body: { text?, vision?, general? }）, `PUT /api/settings/llm/config`（body: capability_type, provider, base_url?, model_name）, `PUT /api/settings/llm/credentials`, `DELETE /api/settings/llm/credentials/{provider}`
- 聊天：`POST /api/chat`（流式 SSE，对话并写入 history）, `GET /api/chat/sessions`（当前用户会话列表）, `POST /api/chat/sessions`（创建新空会话）, `PUT /api/chat/sessions/{id}`（重命名会话 title）, `DELETE /api/chat/sessions/{id}`（删除会话及其所有消息）, `GET /api/chat/sessions/{id}/messages`（会话消息列表）
- 搜题：`POST /api/search/photo`（multipart 上传题目图片，调用 GLM Vision 解题并写入 search_records，返回解析与记录 id）
- 批改：`POST /api/homework/grade`（JSON：content_type=text、content，纯计算）、`POST /api/homework/grade/images`（multipart：files 最多 5 张图片 + 可选 instruction，视觉批改，纯计算；直接返回逐题结果，不落库；加入错题集用 source=homework、source_id=0）
- 计划（旧版）：`GET/POST /api/plans`, `GET/POST/PATCH /api/plans/{id}/items`, `POST /api/plans/generate`（写库版，保留兼容）
- 每日任务（新版）：`GET /api/daily-tasks?date=YYYY-MM-DD`（获取某日任务列表）, `PUT /api/daily-tasks?date=YYYY-MM-DD`（保存整日任务快照：新增/更新/删除）, `POST /api/plans/generate-preview`（AI 生成预览，不写库）
- 打卡（新版）：`GET /api/checkins/stats?month=YYYY-MM`（只读统计接口，返回当月每日打卡状态 + 统计数据：current_streak, longest_streak, last_7_days_checked, total_checked_days；今日实时从 daily_tasks 计算，过去日期从 checkins 快照读取或懒生成）
- 错题：`GET/POST/DELETE /api/wrong-questions`；`PUT /api/wrong-questions/{id}`（更新 reviewed、notes）
- 资料：`GET/POST /api/materials`（当前用户可见资料列表：自己的 + 其他用户公开资料；支持 keyword、type、visibility 过滤 + 分页；POST 以 multipart 方式创建链接或文件型资料，source=user）, `GET /api/materials/{id}`（单条详情，可见性：自己的或公开的）, `PATCH /api/materials/{id}`（更新资料，仅 owner 可操作）, `DELETE /api/materials/{id}`（删除资料，仅 owner 或 admin 可操作）, `GET/POST/DELETE /api/materials/favorites`（收藏/取消收藏学习资料，列表返回收藏对应的 material 详情，按 user_id 隔离）
- 管理：`GET/POST/PATCH/DELETE /api/admin/materials`（管理员管理 source=admin 的学习资料；创建 public 资料后对所有用户可见）
- 个人中心：`GET /api/account/profile`（获取当前用户账号信息与扩展资料）, `PUT /api/account/profile`（更新用户名与资料字段，email 只读；若 user_profiles 不存在则自动创建）, `GET /api/account/materials`（「我上传的资料」视图，仅返回 owner_id == current_user.id 的资料，支持 keyword + page + page_size）, `POST /api/account/password`（修改密码，校验旧密码与新密码复杂度）

*每实现一批接口，在本节补充方法、路径与简要说明。*

## 6. 配置与环境

- **环境变量**：
  - `DATABASE_URL`（默认 `sqlite+aiosqlite:///./study.db`）
  - `SECRET_KEY`（JWT 签名）
  - `CREDENTIALS_ENCRYPTION_KEY`（用户 API Key 加密密钥，**必填**；未配置时保存模型 API Key 会返回 500 并提示在 .env 中配置，可用 `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` 生成）
  - `GLM_API_KEY`（可选，仅用于本地开发/兼容；正式以“用户自带 key”为准）
- **开发/生产**：开发用 SQLite 文件；生产可换 PostgreSQL，配置通过环境变量切换

---

*文档更新约定：每完成一个需求/模块，更新对应「实现状态」、目录结构（若有变更）、数据表与 API 索引。*

## 7. 阶段性完成情况总结（截至 Task30）

- **Phase 0（Task 1：项目骨架与基础）**：已实现。`requirements.txt`、`app/__init__.py`、`app/main.py`、`app/config.py`、`app/database.py`，以及 `app/models/schemas/routers/services/utils` 的 `__init__.py`、`static/css|js|uploads/.gitkeep`、`templates/.gitkeep`、`tests/__init__.py` 均存在；config 使用 pydantic_settings 读取 `DATABASE_URL`、`GLM_API_KEY`、`SECRET_KEY`；database 提供异步 engine、AsyncSessionLocal、`get_db()`；main 挂载 `/static` 且根路径重定向至 `/static/index.html`。与 `docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 1 一致，无需修改。
- **Phase 0（Task 2：用户模型与建表）**：已实现。`app/models/base.py` 提供 Base 与 TimestampMixin（id、created_at）；`app/models/user.py` 定义 User（id, username 唯一, **email 唯一**, hashed_password, is_admin, default_provider, created_at），符合 `2026-03-06-register-design.md`；`app/database.py` 在 init_db 中执行 create_all 并对已有 users 表做 email 列迁移；`tests/test_models.py` 覆盖 User 创建与查询并断言 username、email，`pytest tests/test_models.py -v` 通过。
- **Phase 1（Task 3：密码哈希与 JWT 工具）**：已实现。`app/utils/security.py` 提供 `hash_password`（bcrypt）、`verify_password`、`create_access_token`（jose，exp 24h）、`decode_token`（返回 payload 或 None）；`tests/test_security.py` 含 test_hash_password、test_verify_password_wrong、test_create_access_token，`pytest tests/test_security.py -v` 通过。密码哈希因 passlib 与 bcrypt 4.x 兼容性问题采用 bcrypt 库直接调用（哈希格式兼容），JWT 使用 python-jose。
- **Phase 1（Task 4：注册与登录 API）**：已实现。`app/schemas/auth.py` 含 RegisterRequest（username, email, password）、LoginRequest（identifier, password）、TokenResponse、UserResponse。`app/routers/auth.py`：register 校验用户名 2–32 字、字符集、邮箱格式、密码 ≥8 且含字母与数字，查重 email/username，返回 400 且 `detail`+`code`（EMAIL_ALREADY_REGISTERED、USERNAME_TAKEN、INVALID_EMAIL_FORMAT、WEAK_PASSWORD 等）；login 先按邮箱再按用户名匹配，返回 JWT（sub=email）。`app/dependencies.py` 按 token 的 sub（email）解析当前用户。`tests/test_auth_api.py` 覆盖注册登录、重复用户名/邮箱 400、/me 鉴权，`pytest tests/test_auth_api.py -v` 通过。
- **Phase 1（Task 5：当前用户依赖与保护）**：已实现。`app/dependencies.py` 提供 `get_current_user`：从 Header Authorization Bearer 取 token，decode 取 sub（email），查 User，未提供或无效则 401。`app/routers/auth.py` 中 GET /api/auth/me 依赖 `get_current_user`，返回当前用户 id、username、is_admin；可选 POST /api/auth/logout 返回 200，供前端清除 token（无服务端黑名单）。tests/test_auth_api.py 已覆盖带有效 token 请求 /me 得 200、无 token 或无效 token 得 401。
- **Phase 2（Task 6：多模型设置 + 用户 API Key 加密落库）**：已实现。`app/models/user.py` 含 `default_provider`；`app/models/user_api_credential.py` 定义表 user_api_credentials（user_id, provider, api_key_encrypted, created_at, updated_at，唯一 (user_id, provider)）；`app/config.py` 含 `credentials_encryption_key`；`app/utils/crypto.py` 提供 `encrypt_api_key`/`decrypt_api_key`（Fernet 对称加密）；`app/schemas/settings.py` 与 `app/routers/settings.py` 实现 GET/PUT /api/settings/llm、PUT /api/settings/llm/default、PUT/DELETE /api/settings/llm/credentials；接口不返回明文 key。`pytest tests/test_settings_llm_api.py -v` 通过。
- **Phase 2（Task 7：Provider 抽象 + GLM Provider）**：已实现。`app/services/glm.py` 支持可注入 `api_key`/`model`/`base_url`，提供 `chat()`（非流式）、`chat_stream()`（流式 yield content delta），不再依赖全局 GLM_API_KEY；`app/services/llm.py` 提供统一入口 `chat_for_user(db, user, messages, stream)`，按 user.default_provider 从 DB 取并解密凭据后调用对应 provider，缺凭据或未配置时抛 400。`tests/test_glm_service.py` 使用 mock 注入 api_key 覆盖非流式/流式/无 key/错误状态；`tests/test_llm_dispatch.py` 覆盖「有默认 provider 与加密 key 时 chat_for_user 使用解密后的 key」与「无凭据时 400」。依赖项 `get_user_llm_config` 为计划内可选，当前未实现。2026-03-07 修正：`test_llm_dispatch` 中创建 User 时补全必填字段 `email`，与 Task 2 后 User 模型一致，`pytest tests/test_glm_service.py tests/test_llm_dispatch.py -v` 通过。
- **Phase 2（Task 8：多模态/图片支持 GLM Vision）**：已实现。`app/services/glm.py` 支持 messages 中 content 为多 part（text + image）：`build_vision_message(prompt, image_url=..., image_base64=...)` 构造 OpenAI 兼容的 content 数组（image 支持 URL 或 base64 data URI）；`chat_with_image(prompt, api_key, image_url|image_base64, ...)` 封装「文本+图」调用并返回回复文本。`app/utils/image.py` 提供「上传图片转 base64」与「存 static/uploads 返回路径」两种能力：`to_data_uri(image_bytes, mime_type)` 生成 data URI 供 GLM；`save_upload_to_user_dir(root, user_id, filename, fileobj)` 将上传存至 `static/uploads/{user_id}/`。拍照搜题路由 `POST /api/search/photo` 使用二者：存盘留 record，再以 data URI 调 GLM Vision。`tests/test_glm_service.py::test_chat_with_image_builds_multimodal_payload` 已覆盖 mock 带图请求、断言调用参数含 image 且返回成功。无需修改代码，仅核对并更新文档。
- **Phase 3（Task 9：聊天会话与消息模型）**：已实现。`app/models/chat.py` 定义 ChatSession（id, user_id, title 可选, created_at）与 ChatMessage（id, session_id, role, content, created_at）；`app/database.py` 已 import `app.models.chat`，init_db 时 create_all 包含 chat 表。`app/schemas/chat.py` 含 ChatRequest（session_id 可选、message）、ChatSessionSummary、ChatMessageItem。`tests/test_chat_models.py` 创建 session 与两条 message、查询列表并断言条数为 2。2026-03-07 修正：测试中创建 User 时补全必填字段 `email`，与 Task 2 后 User 模型一致，`pytest tests/test_chat_models.py -v` 通过。
- **Phase 3（Task 10：聊天 API 流式 + 历史）**：已实现。`app/routers/chat.py`：POST /api/chat（body 含 session_id 可选、message），无 session_id 则新建 session；调用 `llm.chat_for_user(..., stream=True)` 流式返回，generator 中 yield `data: {json.dumps({content: chunk})}\n\n`，同时将 user message 与 assistant 完整回复写入 DB；GET /api/chat/sessions、GET /api/chat/sessions/{id}/messages 提供会话列表与消息历史（分页为可选，当前未实现分页参数）。`app/main.py` 已 include_router chat。`tests/test_chat_api.py` 覆盖未登录 401、mock llm 返回固定流后 POST /api/chat 带 token 断言 200 且响应为 SSE 含预期 chunk、GET sessions 与 GET messages 断言有该条消息。无需修改代码，仅核对并更新文档。
- **Phase 4（Task 11：搜题记录模型与 API）**：已实现。`app/models/search.py` 定义 SearchRecord（id, user_id, image_path, question_text 可选, answer_text, created_at）；`app/schemas/search.py` 含 SearchPhotoResponse（record_id, answer）。`app/routers/search.py`：POST /api/search/photo 接收 multipart 上传图片、可选 question_text；校验 content_type 为 image/*、非空、大小 ≤5MB；存至 static/uploads/{user_id}/{uuid}.{ext}，转 data URI 后经 `llm.chat_for_user` 调 GLM 多模态，写入 SearchRecord，返回 answer + record_id。`app/main.py` 已 include_router search。`tests/test_search_api.py` 覆盖未登录 401、mock GLM 后上传图片断言 200 且返回含 answer 与 record_id、DB 中有对应 SearchRecord。无需修改代码，仅核对并更新文档。
- **Phase 5（Task 12：批改记录模型与 API）**：已实现并按 2026-03-06 变更调整为**纯计算接口**。`app/models/homework.py` 保留 HomeworkRecord（id, user_id, content_type, content_text, content_path, result_json, created_at），表可存在但不再被 /grade 写入。`app/routers/homework.py`：POST /api/homework/grade 接收 text 作业内容，调用 `llm.chat_for_user` 获取 JSON 结果，解析为 `[{question_index, correct, comment}]`，**不写入 DB**，直接返回 HomeworkGradeResponse（record_id=None，results）；app/schemas/homework 中 record_id 改为可选。`app/main.py` 已 include_router homework。`tests/test_homework_api.py` 覆盖 401、mock GLM 返回固定 JSON 后断言 200 且 results 结构正确，不再断言 DB 中有批改记录。

- **整体进度**：  
  - 按 `docs/plans/2025-03-06-gaoshu-agent-implementation.md` 规划，后端从 Task1 ~ Task20 的主体功能已实现完毕（认证、多模型设置与凭据、AI 聊天、拍照搜题、批改作业、学习计划与打卡、错题集、学习资料与收藏、管理员资料管理、前端入口页与文档同步）。  
  - 当前系统已具备一套完整的「高数学习助手」闭环：从提问、刷题、批改，到制定计划、打卡复盘、沉淀错题与资料，并通过前端入口页进行统一访问。

- **后端 API 与数据层**：  
  - **认证 / 用户**：完成用户模型、密码哈希、JWT 生成与解析、`/api/auth/register`、`/api/auth/login`、`/api/auth/me` 以及 `get_current_user` 依赖，所有需要登录的功能均统一依赖当前用户。  
  - **多模型与凭据管理**：完成 `default_provider` 字段与 `user_api_credentials` 表，加密存储用户 API Key；通过 `app/services/llm.py` 统一封装 `chat_for_user`，按用户设置调度底层 provider。  
  - **聊天 / 搜题 / 批改**：实现聊天会话与消息模型、流式聊天 API、拍照搜题记录模型与多模态调用、批改作业记录与结构化批改结果，三者均按文档要求写入对应表并提供查询能力。  
  - **计划 / 打卡 / 错题**：实现 `plans` / `plan_items` / `checkins` / `wrong_questions` 四张表及其路由，支持计划 CRUD、AI 生成计划、按日打卡与计划项关联，以及从搜题/批改加入错题并在错题集中维护。  
  - **学习资料 / 收藏 / 管理员资料**：实现 `materials` / `favorites` 表及 `/api/materials`、`/api/materials/favorites`、`/api/admin/materials` 路由，覆盖资料的搜索/上传/可见性控制、个人收藏与管理员公共资料管理。

- **前端入口与交互方式**：  
  - `static/index.html` 提供统一的入口页：在浏览器端完成登录/注册并将 JWT Token 存入 `localStorage`，后续通过 `Authorization: Bearer <token>` 调用后端 API。  
  - 入口页内置多个面板，用于快速调用/调试关键接口（搜题、批改、计划与打卡、错题集、资料与收藏），聊天接口当前仅做登录状态校验与调用提示，实际 SSE 对话可在后续专用前端中优化体验。

- **测试与验收情况（当前会话基线）**：  
  - 针对核心模块均编写了独立的 pytest 用例（如认证、安全工具、设置 API、LLM 分发、各业务模块的 models 与 routers、资料与收藏、管理员资料等），并在「验收会话」中分别通过 `.venv` 环境下的定向测试运行。  
  - 之后若继续演进功能或调整接口，建议在对应 tests 基础上采用「先改测试、再改实现、最后更新本文档」的流程，保持实现、测试与文档三者的一致性。

- **Phase 10（Task 21：README 与运行说明）**：已完成。新建 `README.md`（项目简介、技术栈、功能模块、环境变量说明、安装与运行命令、测试命令、项目结构、文档链接）与 `.env.example`（DATABASE_URL、SECRET_KEY、CREDENTIALS_ENCRYPTION_KEY、GLM_API_KEY 及注释说明）。

- **Phase 11（Task 22：账号信息与用户资料）**：已完成。新建 `app/models/user_profile.py`（user_profiles 表：user_id 主键/外键、avatar_url、gender、school、birthday、signature、created_at、updated_at）、`app/schemas/account.py`（ProfileResponse、ProfileUpdateRequest）、`app/routers/account.py`（GET/PUT /api/account/profile）；更新 `app/models/__init__.py`、`app/database.py`、`app/main.py`；新建 `tests/test_account_api.py`（7 个测试用例全部通过）。

- **Phase 11（Task 23：我上传的资料视图）**：已完成。在 `app/routers/account.py` 中新增 `GET /api/account/materials`（仅返回 owner_id == current_user.id 的资料，支持 keyword、page、page_size 查询参数，与 GET /api/materials 对齐）；更新 `app/schemas/account.py` 新增 MaterialResponse；新建 `tests/test_account_materials_api.py`（4 个测试用例：认证、用户隔离、keyword 过滤、分页）全部通过。

- **Phase 11（Task 24：账户安全与前端）**：已完成。在 `app/routers/account.py` 中新增 `POST /api/account/password`（校验旧密码与新密码复杂度，错误码 WRONG_OLD_PASSWORD / WEAK_PASSWORD）；更新 `app/schemas/account.py` 新增 PasswordChangeRequest；新建 `static/account.html`（左侧菜单：账号信息、模型设置、我上传的资料、账户安全、退出登录；四个模块交互完整）；新建 `tests/test_account_password_api.py`（6 个测试用例：认证、旧密码错误、弱密码、成功修改并用新密码登录）全部通过。

- **Phase 12（Task 25：聊天会话管理）**：已完成。在 `app/routers/chat.py` 中新增 `POST /api/chat/sessions`（创建新空会话，body 可选 title）、`PUT /api/chat/sessions/{id}`（重命名 title）、`DELETE /api/chat/sessions/{id}`（删除会话及所有消息）；更新 `app/schemas/chat.py` 新增 ChatSessionCreateRequest、ChatSessionRenameRequest；新建 `tests/test_chat_sessions_api.py`（8 个测试用例：创建/重命名/删除成功、未登录 401、会话不存在 404、删除级联消息）全部通过。

- **Phase 12（Task 26：错题集增强）**：已完成。在 `app/models/wrong_question.py` 中新增 `reviewed`（bool，默认 False）、`notes`（str | None）；更新 `app/schemas/wrong_question.py` 新增 WrongQuestionUpdate、WrongQuestionResponse 补充 reviewed 与 notes；在 `app/routers/wrong_questions.py` 中新增 `PUT /api/wrong-questions/{id}`（更新 reviewed、notes）；`app/database.py` 增加 wrong_questions 表 reviewed、notes 列迁移；新建 `tests/test_wrong_questions_update_api.py`（6 个测试用例：标记已复习、取消复习、更新备注、未登录 401、404）全部通过。

- **Phase 12（Task 27：AI 计划生成预览接口）**：已完成。`POST /api/plans/generate-preview` 已在 `app/routers/daily_tasks.py`（generate_router）中实现（按 plans-daily-tasks-design 6 节），接收 goal、start_date、days、include_review 等参数，调用 LLM 生成多日计划预览，返回 `{ "preview": [{ "date": "...", "tasks": [...] }] }`，**不写入数据库**；schema 使用 `app/schemas/daily_task.py` 的 PlanGeneratePreviewResponse；`app/schemas/plan.py` 新增 PlanPreviewResponse 别名；新建 `tests/test_plans_generate_preview_api.py`（2 个测试：未登录 401、mock LLM 后验证响应格式且数据库无新增记录）全部通过。

- **Phase 12（Task 28：学习资料单条操作）**：已完成。在 `app/routers/materials.py` 中新增 `GET /api/materials/{id}`（返回单条详情，可见性校验：自己的或公开的，否则 404）、`PATCH /api/materials/{id}`（更新 title、description、visibility、url，仅 owner 可操作，非 owner 返回 403）、`DELETE /api/materials/{id}`（删除资料，仅 owner 或 admin 可操作，非 owner 且非 admin 返回 403）；新增 MaterialPatch schema；新建 `tests/test_materials_detail_api.py`（10 个测试：获取详情、owner 可编辑、非 owner 不可编辑、owner/admin 可删除、删除后不存在）全部通过。

- **Phase 13（Task 29：登录页）**：已完成。新建 `static/login.html`（按 frontend-ia-design 5.1 节）：用户名或邮箱 + 密码输入框；「在本机记住登录状态」复选框（选中时 JWT 存 localStorage，未选中存 sessionStorage）；登录成功按 `?next=` 参数跳回来源页或首页；错误提示（账号或密码错误、服务不可用）；表单校验（账号、密码非空）；「没有账号？去注册」链接保留 next 参数。

- **Phase 13（Task 30：注册页）**：已完成。新建 `static/register.html`（按 frontend-ia-design 5.2 节与 register-design）：用户名、邮箱、密码、确认密码字段；前端校验（用户名 2–32 字符、仅中文/英文/数字/下划线；邮箱格式；密码 ≥8 且同时含字母和数字；确认密码一致）；「在本机记住登录状态」复选框；注册成功自动登录（API 返回 token，存 localStorage 或 sessionStorage），按 `?next=` 跳回来源页或首页；后端错误映射（EMAIL_ALREADY_REGISTERED、USERNAME_TAKEN 等）；「已有账号？去登录」链接保留 next 参数。

- **Phase 14（Task 31：打卡页）**：已完成。新建 `static/checkins.html`（按 frontend-ia-design 2.5 节与 checkins-design）：月历视图（显示每日打卡状态：已打卡高亮、未打卡中性）；统计区（当前连续天数、历史最长连续天数、最近 7 天打卡天数、累计打卡总天数）；月份切换（上月/下月按钮）；调用 `GET /api/checkins/stats?month=YYYY-MM` 获取数据；点击日期高亮；未登录时提示「请先登录」。

- **Phase 14（Task 32：拍照搜题页）**：已完成。新建 `static/search.html`（按 frontend-ia-design 7 节）：单张图片上传（拖拽或点击，≤10MB）；可选文字说明；「开始解析」调用 `POST /api/search/photo`；结果区上图下解答，支持 Markdown 与 LaTeX（marked + KaTeX）；右侧最近 5 次历史（localStorage，含图片压缩）；「加入错题集」调用 `POST /api/wrong-questions`。

- **Phase 14（Task 33：批改作业页）**：已完成。新建 `static/homework.html`（按 frontend-ia-design 8 节）：最多 5 张图片上传（拖拽或点击，单张≤10MB）；可选整体说明（≤1000 字）；「开始批改」调用 `POST /api/homework/grade/images`；结果区含概要（题目数、批改时间、提示）与按题列表（对错、评语、每题「加入错题集」）。后端新增 `POST /api/homework/grade/images`（multipart：files + instruction），错题集允许 `source=homework` 且 `source_id=0`。

- **Phase 14（Task 34：错题集页）**：已完成。新建 `static/wrong-questions.html`（按 frontend-ia-design 9 节）：单列列表 + 行内展开详情；传统分页（20 条/页）；复习状态小圆点（灰色未复习、绿色已复习）；列表行展示题目摘要 + 创建时间；详情含题目内容、AI 解析/评语、原图预览（source=search 时）、用户备注、删除与复习标记操作。后端扩展：`GET /api/wrong-questions` 返回 created_at、image_path、answer_text（search 来源时）。

- **2026-03-07 修复（登录态与打卡 API）**：  
  - 前端 Token 存储 key 统一为 `gaoshu_token`（localStorage）与 `gaoshu_session_token`（sessionStorage）：`login.html`、`register.html` 写入上述 key；`account.html` 的 `getToken()` 同时读取两者，退出时清除两者。修复登录/注册后跳转首页仍显示未登录的问题。  
  - `app/database.py` 的 `init_db()` 增加对已有 `checkins` 表的列迁移：若表存在且缺少 `checked`、`total_tasks`、`completed_tasks`、`updated_at`，则执行 `ALTER TABLE` 补列，避免 `GET /api/checkins/stats` 报错 `no such column: checkins.checked`。

- **Phase 14（Task 35：学习资料页）**：已完成。新建 `static/materials.html`（按 frontend-ia-design 第 10 节）：左侧过滤栏（类型 link/file、可见性 private/public）+ 右侧主内容；顶部搜索框（Enter 或点击搜索）与「上传资料」按钮；资料列表展示标题、描述摘要、类型与可见性标签；上传表单弹窗（标题、描述、类型、可见性、链接 URL 或文件选择），支持链接型与文件型（pdf/docx/pptx/txt/jpg/jpeg/png，≤20MB）。后端扩展：`GET /api/materials` 新增可选 `type`、`visibility` 查询参数用于筛选。

- **Phase 14（Task 36：收藏页）**：已完成。新建 `static/favorites.html`（按 frontend-ia-design 第 11 节）：与资料页同构布局（左侧过滤栏 + 右侧搜索与列表）；数据源为 `GET /api/materials/favorites`；前端按关键字、类型、可见性筛选；每条记录可「打开链接」或「下载」，并提供「取消收藏」按钮（调用 `DELETE /api/materials/favorites/{material_id}`）；无收藏时提示去资料页添加。

- **Phase 14（Task 37：资料详情页）**：已完成。新建 `static/material-detail.html`（按 frontend-ia-design 第 13 节）：通过 `?id=<material_id>` 展示单条资料详情；顶部「返回」按钮；核心信息区（标题、描述、类型、可见性、来源）；「打开链接」或「下载文件」按钮；收藏/取消收藏控件（星标切换）；若为 owner 则显示「编辑资料」入口（弹窗可编辑标题、描述、链接 URL、可见性，PATCH 保存）。`materials.html`、`favorites.html`、`account.html` 中资料列表均提供「查看详情」或点击跳转至详情页。

- **Phase 15（Task 38：首页重写）**：已完成。按 frontend-ia-design 第 2 节对齐 `static/index.html`：布局左侧 2/3 聊天卡片 + 右侧 1/3 计划卡片与打卡卡片；聊天卡片支持流式 SSE、Enter 发送、2000 字上限、未登录禁用；计划卡片调用 `GET /api/daily-tasks?date=today` 展示今日任务与完成状态；打卡卡片调用 `GET /api/checkins/stats` 展示今日状态、连续天数、迷你月历；各卡片独立加载并有 loading 状态；底部功能入口小卡片区（拍照搜题、批改作业、错题集、学习资料、收藏夹、聊天页面）。修复：SSE 流式内容累积逻辑；登录链接带 `next` 参数；后端聊天接口首条 SSE 事件含 `session_id` 便于前端关联会话。

- **Phase 15（Task 39：聊天页增强）**：已完成。按 frontend-ia-design 第 6 节增强 `static/chat.html`：左侧会话列表（新建、重命名、删除）；右侧消息区支持 Markdown（marked）与 LaTeX（KaTeX auto-render）；长内容折叠与展开（超过 500 字显示「展开全部」/「收起」）；按日期分隔消息（今天、昨天、具体日期）；AI 消息复制按钮。修复 SSE 流式内容累积逻辑。

- **Phase 15（Task 40：计划页 AI 生成增强）**：已完成。按 plans-daily-tasks-design 第 6–7 节增强 `static/plans.html`：「AI 生成」按钮打开对话框；调用 `POST /api/plans/generate-preview` 获取预览；预览支持行级编辑（编辑内容、删除任务、添加任务）；合并方式选择（M1 覆盖 / M2 仅填充空白日期 / M3 追加）；按合并策略调用 `PUT /api/daily-tasks` 逐日写入；应用时校验 PUT 响应并显示错误。

- **2026-03-07 模型设置修复与简化**：  
  - CREDENTIALS_ENCRYPTION_KEY 未配置时，保存 API Key 返回 500；已改为中文提示并在 .env.example 中说明必填与生成方式。  
  - 个人中心「模型设置」前端简化为三 Tab（文本/视觉/通用），每 Tab 仅三个输入框（Base URL、API Key、模型名称）+ 保存，无 provider 与默认选项；固定使用 provider glm，保存时自动设当前能力默认 provider 为 glm。  
  - 保存失败时前端统一解析后端 detail（含 422 校验信息）并展示具体原因；保存流程分步校验，任一步失败即中止并提示。

- **2026-03-07 拍照搜题视觉请求超时修复**：  
  - 视觉/多模态请求（智谱 API）耗时长，原 60 秒读超时易导致 `httpx.ReadTimeout`、接口 500。  
  - `app/services/glm.py` 新增 `HTTP_READ_TIMEOUT = 300.0`，`chat()` 与 `chat_stream()` 均使用该超时（5 分钟）。  
  - `app/routers/search.py` 对 `llm.chat_for_user` 调用捕获 `httpx.ReadTimeout`，返回 504 及 detail「请求视觉模型超时，请稍后重试或换用更小图片」。

- **后续可选工作方向（暂不在本阶段内）**：  
  - 为聊天、计划、错题等模块设计更友好的专用前端页面（如聊天窗口、学习看板等）；  
  - 根据真实使用反馈，对模型配置（provider / prompt）、性能（索引与分页）、以及权限控制（管理员功能、资料可见性）做进一步优化。
