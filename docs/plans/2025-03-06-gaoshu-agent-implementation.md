# 高等数学学习 AI Agent — 实现计划

> **For Claude:** 执行本计划时请按任务顺序逐项完成；每完成一个需求模块后，更新 `docs/architecture.md` 中对应实现状态与 API/数据表说明。

**Goal:** 按 `docs/plans/2025-03-06-gaoshu-ai-agent-design.md` 与 `docs/architecture.md`，从零实现 FastAPI 后端 + SQLite + 前端入口，完成认证、**多模型（用户级默认 provider + 用户自带 API Key 加密落库）**、AI 聊天、拍照搜题、批改作业、学习计划与打卡、错题集、学习资料与收藏、管理后台。

**Architecture:** 后端 FastAPI 单体，routers 按模块拆分；SQLAlchemy + SQLite；LLM 走 provider 适配与统一入口（按当前用户默认 provider + 解密后的 API Key 调用）；认证采用 JWT（Bearer）；前端先以静态页 + fetch 调用 API（用户在设置页配置默认 provider 与 API Key），后续可加轻量框架。

**Tech Stack:** FastAPI, SQLAlchemy 2.x, Pydantic v2, python-dotenv, httpx（调 LLM providers）, passlib+python-jose（密码与 JWT）；前端 HTML/CSS/JS。

**参考文档:** `docs/architecture.md`, `docs/plans/2025-03-06-gaoshu-ai-agent-design.md`

---

## Phase 0: 项目骨架与基础

### Task 1: 创建依赖与目录结构

**Files:**
- Create: `requirements.txt`
- Create: `app/__init__.py`, `app/main.py`, `app/config.py`, `app/database.py`
- Create: `app/models/__init__.py`, `app/schemas/__init__.py`, `app/routers/__init__.py`, `app/services/__init__.py`, `app/utils/__init__.py`
- Create: `static/css/.gitkeep`, `static/js/.gitkeep`, `static/uploads/.gitkeep`, `templates/.gitkeep`, `tests/__init__.py`

**Step 1:** 创建 `requirements.txt`，包含：
```
fastapi>=0.109.0
uvicorn[standard]>=0.27.0
sqlalchemy>=2.0.0
pydantic>=2.0
pydantic-settings>=2.0
python-dotenv>=1.0.0
httpx>=0.26.0
passlib[bcrypt]>=1.7.4
python-jose[cryptography]>=3.3.0
python-multipart>=0.0.6
aiosqlite>=0.19.0
pytest>=7.0.0
pytest-asyncio>=0.23.0
httpx>=0.26.0
```

**Step 2:** 创建上述空目录与 `__init__.py`、`.gitkeep`（无测试步骤，仅搭骨架）。

**Step 3:** 在 `app/config.py` 中从环境变量读取 `DATABASE_URL`（默认 `sqlite+aiosqlite:///./study.db`）、`GLM_API_KEY`、`SECRET_KEY`（用于 JWT/Session），使用 `pydantic_settings.BaseSettings`。

**Step 4:** 在 `app/database.py` 中创建异步 SQLAlchemy engine 与 `AsyncSessionLocal`、`async_session_maker`，提供 `get_db()` 异步生成器。

**Step 5:** 在 `app/main.py` 中创建 FastAPI 应用，挂载 `StaticFiles` 到 `/static`，根路径返回一行欢迎 HTML 或重定向到 `/static/index.html`。

**Step 6:** 运行 `uvicorn app.main:app --reload`，访问根路径确认 200。

**Step 7:** Commit  
`git add . && git commit -m "chore: project scaffold, config, database, main app"`

---

### Task 2: 用户模型与建表

**Files:**
- Create: `app/models/user.py`
- Modify: `app/database.py`（在模块内 import models，以便 create_all 时建表）
- Create: `app/models/base.py`（Base、常见列如 id, created_at）

**Step 1:** 在 `app/models/base.py` 定义 `Base = declarative_base()`，可选 `id`（Integer PK）、`created_at`（DateTime）混入类。

**Step 2:** 在 `app/models/user.py` 定义 `User`：至少包含 id, username（唯一）, **email（唯一主标识）**, hashed_password, is_admin（Boolean 默认 False）, created_at。继承 Base。  
> 变更说明（2026-03-06）：用户模型需符合 `2026-03-06-register-design.md` 中的约定，`email` 为登录与找回账号的主标识。

**Step 3:** 在 `app/database.py` 的启动/初始化逻辑中执行 `await conn.run_sync(Base.metadata.create_all)`（在 FastAPI lifespan 或首次 get_db 时执行一次）。

**Step 4:** 写 `tests/test_models.py`：用同步或异步方式创建内存 SQLite，创建 User 并查询，断言 username 存在。

**Step 5:** 运行 `pytest tests/test_models.py -v`，确认通过。

**Step 6:** Commit  
`git add app/models app/database.py tests/test_models.py && git commit -m "feat: user model and db init"`

---

## Phase 1: 认证

### Task 3: 密码哈希与 JWT 工具

**Files:**
- Create: `app/utils/security.py`
- Create: `tests/test_security.py`

**Step 1:** 写 `tests/test_security.py`：`test_hash_password`（hash 后与明文 verify 通过）、`test_verify_password_wrong`（错误密码失败）、`test_create_access_token`（decode 后含 sub）。

**Step 2:** 运行 `pytest tests/test_security.py -v`，预期失败（模块未实现）。

**Step 3:** 在 `app/utils/security.py` 中实现：`hash_password(password: str)`（passlib bcrypt）、`verify_password(plain, hashed)`、`create_access_token(data: dict, secret_key: str)`（jose JWT，exp 可 24h）、`decode_token(token: str)` 返回 payload 或 None。

**Step 4:** 再运行 `pytest tests/test_security.py -v`，通过。

**Step 5:** Commit  
`git add app/utils/security.py tests/test_security.py && git commit -m "feat: password hashing and JWT helpers"`

---

### Task 4: 注册与登录 API

**Files:**
- Create: `app/schemas/auth.py`（RegisterRequest: username, **email**, password; LoginRequest: identifier（用户名或邮箱）, password; TokenResponse: access_token, token_type）
- Create: `app/routers/auth.py`（POST /register, POST /login 返回 JWT）
- Modify: `app/main.py`（include_router auth，prefix /api/auth）
- Create: `tests/test_auth_api.py`

**Step 1:** 写 `tests/test_auth_api.py`：用 TestClient 调 POST /api/auth/register 用新用户注册（含 username + email + password），断言 200 及返回含 access_token；再 POST /api/auth/login 使用「用户名或邮箱 + 密码」登录，断言 200 及 token；重复注册同一 username 或 email 断言 400。

**Step 2:** 运行 `pytest tests/test_auth_api.py -v`，失败。

**Step 3:** 实现 `app/schemas/auth.py` 与 `app/routers/auth.py`：  
- register：校验用户名与邮箱格式、查重（username 与 email 均唯一）、校验密码复杂度（长度 ≥ 8 且同时包含字母和数字）、hash 密码、写 User、返回 `create_access_token(...)`；  
- login：先按邮箱匹配 identifier，再按用户名匹配；verify_password 通过后返回 token。  
统一异常返回格式 `{"detail": "...", "code": "..."}`，具体规则参见 `2026-03-06-register-design.md`。

**Step 4:** 在 main 中挂载 router，并确保 get_db 可用（可从 database 模块注入）。

**Step 5:** 运行 `pytest tests/test_auth_api.py -v`，通过。

**Step 6:** Commit  
`git add app/schemas/auth.py app/routers/auth.py app/main.py tests/test_auth_api.py && git commit -m "feat: auth register and login API"`

---

### Task 5: 当前用户依赖与保护

**Files:**
- Create: `app/dependencies.py`（get_current_user：从 Header Authorization Bearer 取 token，decode 取 sub，查 User，不存在则 HTTP 401）
- Modify: `app/routers/auth.py`（可选：POST /logout 仅前端清 token；或后续加 token 黑名单）
- Modify: `app/main.py`（无变更，仅确保依赖可被 router 使用）

**Step 1:** 在 `app/dependencies.py` 中实现 `async def get_current_user(db, token: str = Header(None) 或 Depends(oauth2_scheme))`，未提供或无效则 raise HTTPException(401)。在 main 或 router 中注入 `get_db` 与 `get_current_user`。

**Step 2:** 写测试：带有效 token 请求一个需登录的占位接口（若暂无，可先加 GET /api/auth/me 返回当前用户信息），断言 200；无 token 或错误 token 断言 401。

**Step 3:** 实现 GET /api/auth/me（在 auth router），返回当前用户 id、username、is_admin（不返回密码）。

**Step 4:** 运行相关测试，通过后 Commit  
`git add app/dependencies.py app/routers/auth.py tests/ && git commit -m "feat: get_current_user dependency and /api/auth/me"`

---

## Phase 2: GLM 服务封装

### Task 6: 多模型设置 + 用户 API Key（加密落库）

> 变更说明：设计已调整为「多模型 + 用户自带 API Key」。若你已经完成旧版 Task 6（`app/services/glm.py` 读取全局 `GLM_API_KEY`），把它视为本任务的“已完成一部分”，后续将其重构为“可注入 api_key / model / base_url”的 provider 实现即可。

**Files:**
- Modify: `app/models/user.py`（新增 `default_provider` 字段）
- Create: `app/models/user_api_credential.py`
- Modify: `app/models/__init__.py`
- Create: `app/utils/crypto.py`（对称加密：encrypt/decrypt）
- Modify: `app/config.py`（新增 `credentials_encryption_key`）
- Create: `app/schemas/settings.py`
- Create: `app/routers/settings.py`（`/api/settings/llm`、`/api/settings/llm/default`、`/api/settings/llm/credentials`、`DELETE /api/settings/llm/credentials/{provider}`）
- Modify: `app/main.py`（include settings router）
- Test: `tests/test_settings_llm_api.py`

**Step 1: 写失败测试（settings API）**

目标：完成以下行为：
- 未登录访问 settings → 401
- 登录后 `GET /api/settings/llm` 返回当前默认 provider（可为空）与 provider 列表（含 `has_key`）
- `PUT /api/settings/llm/default` 可设置默认 provider
- `PUT /api/settings/llm/credentials` 保存 provider + api_key（DB 中为密文；接口不返回明文）
- `DELETE /api/settings/llm/credentials/{provider}` 删除 key

运行：`pytest tests/test_settings_llm_api.py -v`  
预期：FAIL（路由/模型未实现）

**Step 2: 实现最小数据模型**

- `users` 增加 `default_provider: str | None`（初期允许为空）
- 新表 `user_api_credentials`：`user_id`, `provider`, `api_key_encrypted`, `created_at`, `updated_at`，唯一 `(user_id, provider)`

**Step 3: 实现加密工具与配置**

- 配置新增环境变量 `CREDENTIALS_ENCRYPTION_KEY`
- `encrypt_api_key()` / `decrypt_api_key()` 使用对称加密（实现时选定库与格式）

**Step 4: 实现 settings router**

按 Step 1 的行为实现；并确保不返回明文 key。

**Step 5: 跑测试**

运行：`pytest tests/test_settings_llm_api.py -v`  
预期：PASS

**Step 6: Commit**

```bash
git add app/models app/utils app/config.py app/schemas app/routers app/main.py tests/test_settings_llm_api.py
git commit -m "feat: user LLM settings and encrypted credentials"
```

---

### Task 7: Provider 抽象 + GLM Provider（替代旧 Task 6）

**Files:**
- Modify: `app/services/glm.py`（改为可注入 api_key / model；不再强依赖全局 `GLM_API_KEY`）
- Create: `app/services/llm.py`（统一入口：根据 user.default_provider 取凭据并调用 provider）
- Modify: `app/dependencies.py` 或新增依赖：`get_user_llm_config`（可选）
- Modify: `tests/test_glm_service.py`（mock 时注入 api_key）
- Create: `tests/test_llm_dispatch.py`

**Step 1:** 查智谱 GLM 文档：Chat 接口 URL、请求体（model, messages, stream）、响应格式（流式与非流式）。在 `app/services/glm.py` 中实现：`chat(messages: list[dict], stream: bool = False)`，使用 httpx.AsyncClient，API Key 从 config 读取；流式时 yield 每个 chunk。

**Step 2:** 调整为「按用户凭据调用」：

- `glm.chat(messages, api_key=..., model=...)`（非流式返回文本或抛异常）
- `glm.chat_stream(..., api_key=..., model=...)`（流式 yield content delta）
- `app/services/llm.py`：`chat_for_user(user, messages, stream)`：从 DB 取并解密该用户默认 provider 的 key；找不到则抛 400（提示去设置）

**Step 3:** 运行 `pytest tests/test_glm_service.py -v`，通过。

**Step 4:** 增加 `tests/test_llm_dispatch.py`：创建用户、写入默认 provider 与加密 key（可用测试 key），mock provider HTTP，断言 `chat_for_user` 使用了该 key。

**Step 5:** Commit  
`git add app/services/glm.py app/services/llm.py tests/test_glm_service.py tests/test_llm_dispatch.py && git commit -m "feat: LLM provider dispatch and GLM provider"`

---

### Task 8: 多模态（图片）支持（GLM Vision）

**Files:**
- Modify: `app/services/glm.py`（支持 messages 中 content 为 image url 或 base64，按 GLM 文档格式传图）
- Create: `app/utils/image.py`（上传图片转 base64 或存 static/uploads 返回 URL，二选一与 GLM 要求一致）

**Step 1:** 查 GLM 多模态接口：若为 URL，则上传后存到 `static/uploads/{user_id}/{uuid}.jpg`，消息中传可访问的 URL；若为 base64，则在 glm 里构造 content 数组。实现 `chat_with_image(messages, image_url_or_base64)` 或扩展现有 `chat` 支持 image 字段。

**Step 2:** 写一条测试：mock 带图片的请求，断言调用参数中含 image 且返回成功。

**Step 3:** 运行测试，Commit  
`git add app/services/glm.py app/utils/image.py tests/ && git commit -m "feat: GLM image input for photo search"`

---

## Phase 3: 聊天

### Task 9: 聊天会话与消息模型

**Files:**
- Create: `app/models/chat.py`（ChatSession: id, user_id, title 可选, created_at；ChatMessage: id, session_id, role user/assistant, content, created_at）
- Modify: `app/database.py`（确保 Base.metadata 包含新表）
- Create: `app/schemas/chat.py`（ChatRequest: message 或 content; ChatResponse 或流式说明）

**Step 1:** 实现 models 与 schemas。

**Step 2:** 在应用启动或 get_db 首次调用时执行 create_all，确认无报错。

**Step 3:** 写 `tests/test_chat_models.py`：创建 session 与两条 message，查询列表，断言条数。

**Step 4:** Commit  
`git add app/models/chat.py app/schemas/chat.py tests/test_chat_models.py && git commit -m "feat: chat session and message models"`

---

### Task 10: 聊天 API（流式 + 历史）

**Files:**
- Create: `app/routers/chat.py`（POST /api/chat：body 含 session_id 可选、message；若无 session_id 则新建 session；调用 glm.chat 流式，边收边写 ChatMessage；返回 SSE 或 StreamingResponse）
- Modify: `app/main.py`（include_router chat, prefix /api/chat）
- Create: `GET /api/chat/sessions` 与 `GET /api/chat/sessions/{id}/messages`（分页可选）

**Step 1:** 实现流式：StreamingResponse(generator, media_type="text/event-stream")，generator 中 yield "data: {json.dumps({...})}\n\n"；同时将 user message 与 assistant 完整回复写入 DB。

**Step 2:** 写测试：mock glm 返回固定流，TestClient 请求 POST /api/chat 带 token，断言响应为 stream 且最终能拼出预期文本；GET history 断言有该条消息。

**Step 3:** 运行测试，Commit  
`git add app/routers/chat.py app/main.py tests/ && git commit -m "feat: chat API with stream and history"`

---

## Phase 4: 拍照搜题

### Task 11: 搜题记录模型与 API

**Files:**
- Create: `app/models/search.py`（SearchRecord: id, user_id, image_path 或 url, question_text 可选, answer_text, created_at）
- Create: `app/schemas/search.py`
- Create: `app/routers/search.py`（POST /api/search/photo：multipart 上传图片，存 static/uploads，调 glm 多模态，写 SearchRecord，返回 answer + record_id）
- Modify: `app/main.py`（include_router search）

**Step 1:** 实现模型、上传逻辑、GLM 调用、写入 DB、返回。限制文件类型（image/*）、大小（如 5MB）。

**Step 2:** 测试：mock GLM，上传一张图，断言 200 且返回含 answer，DB 中有 record。

**Step 3:** Commit  
`git add app/models/search.py app/routers/search.py app/main.py tests/ && git commit -m "feat: photo search API and record"`

---

## Phase 5: 批改作业

### Task 12: 批改记录模型与 API

**Files:**
- Create: `app/models/homework.py`（HomeworkRecord: id, user_id, content_type image/text, content_path 或 body, result_json 存每题对错与评语, created_at —— **该持久化记录在 2026-03-06 设计中已被视为可选/废弃，见下方变更说明**）
- Create: `app/routers/homework.py`（POST /api/homework/grade：接收图或文本，调 GLM 批改，结果结构化后返回每题对错与评语；**最新约定为纯计算接口，不再强制写入 HomeworkRecord 表**）
- Modify: `app/main.py`（include_router homework）

**Step 1:** 设计 result_json 结构：如 `[{ "question_index": 1, "correct": true, "comment": "..." }]`。实现上传/文本解析与 GLM prompt（要求按题给出对错和评语）。在最新设计中，该结构**仅作为接口返回体的一部分使用**，不再要求长期持久化到数据库。

**Step 2:** 测试：mock GLM 返回固定 JSON，请求 grade，断言 200 且 result 结构正确。

**Step 3:** Commit  
`git add app/models/homework.py app/routers/homework.py app/main.py tests/ && git commit -m "feat: homework grading API"`

> **变更说明（2026-03-06）**  
> - 原始规划中，`homework_records` / `HomeworkRecord` 负责持久化每次批改的完整结果，并通过 `record_id` 与错题集等功能建立关联。  
> - 根据 2026-03-06 的前端 IA 与产品决策，`POST /api/homework/grade` 现行约定为**纯计算接口**：  
>   - 不再强制向数据库写入完整的批改记录；  
>   - 如需长期沉淀单题信息，统一通过「加入错题集」接口写入错题集，`source="homework"` 即可，不再依赖批改记录 ID。  
> - 若早期实现中已经存在 `homework_records` 表及相关写入逻辑，可视为内部实现细节或后续迁移对象；新的需求与前端行为应以「不依赖作业历史记录、仅展示本次批改结果」为准。

---

## Phase 6: 错题集

### Task 13: 错题集模型与 API

**Files:**
- Create: `app/models/wrong_question.py`（WrongQuestion: id, user_id, source 枚举 search/homework, source_id 关联 record id, question_summary, detail_json 可选, created_at）
- Create: `app/routers/wrong_questions.py`（GET 列表分页；POST 新增，body 含 source, source_id, question_summary；DELETE /api/wrong-questions/{id}）
- Modify: `app/main.py`（include_router）

**Step 1:** 实现 CRUD，POST 时校验 source_id 属于当前用户。

**Step 2:** 测试：登录后 POST 一条错题，GET 列表含该条，DELETE 后列表无该条。

**Step 3:** Commit  
`git add app/models/wrong_question.py app/routers/wrong_questions.py app/main.py tests/ && git commit -m "feat: wrong questions API"`

---

## Phase 7: 学习计划与打卡

> 变更说明（2026-03-06）：本 Phase 的详细设计已在 `2026-03-06-plans-daily-tasks-design.md` 与 `2026-03-06-checkins-design.md` 中更新。  
> - 不再对外暴露多个命名 Plan，而是使用按日期的每日任务 `daily_tasks` + `/api/daily-tasks`；  
> - 打卡状态来源于每日任务完成度，通过只读统计接口 `/api/checkins/stats` 提供。  
> 以下 Task 14–16 的原描述视为旧版方案，实际实现时应以上述两个设计文档为准，对已有代码做必要重构。

### Task 14: （新版）每日任务模型

**Files:**
- Create/Refactor: `app/models/daily_task.py` 或等效文件（`daily_tasks` 表：user_id, date, content, done, order_index, created_at, updated_at）；
- Create: `app/schemas/daily_tasks.py`（请求/响应 schema）；
- Modify: `app/database.py`（create_all 含新表）。

**Step 1:** 按 `2026-03-06-plans-daily-tasks-design.md` 中的数据模型实现 `daily_tasks` 表与对应 schema。  
**Step 2:** 测试：为某日创建多条任务，更新 done 与 order_index，断言查询顺序与状态一致。  
**Step 3:** Commit  
`git add app/models app/schemas app/database.py tests/ && git commit -m "feat: daily tasks model for plans"`

---

### Task 15: （新版）每日任务 API 与 AI 生成

**Files:**
- Create/Refactor: `app/routers/daily_tasks.py` 或在 `app/routers/plans.py` 中实现：
  - `GET /api/daily-tasks?date=...`
  - `PUT /api/daily-tasks?date=...`
  - `POST /api/plans/generate`（仅返回预览，不直接落库）；
- Modify: `app/main.py`（include_router daily_tasks/plans）。

**Step 1:** 按 `2026-03-06-plans-daily-tasks-design.md` 中 5–7 节的约定实现每日任务 API 与 AI 生成预览接口。  
**Step 2:** 测试：
- `GET/PUT /api/daily-tasks` 能正确返回/更新整日任务快照（含新增、删除、排序与完成状态）；  
- `POST /api/plans/generate` 在 mock LLM 时返回结构化预览，前端可据此合并写回每日任务。  
**Step 3:** Commit  
`git add app/routers app/main.py tests/ && git commit -m "feat: daily tasks API and plan generation preview"`

---

### Task 16: （新版）打卡统计 API

**Files:**
- Create/Refactor: `app/models/checkin.py`（Checkin: id, user_id, date, checked, total_tasks 可选, completed_tasks 可选, created_at, updated_at）；
- Create: `app/routers/checkins.py`：`GET /api/checkins/stats?month=YYYY-MM`；
- Modify: `app/main.py`（include_router checkins）。

**Step 1:** 按 `2026-03-06-checkins-design.md` 中 5–7 节的约定实现 `checkins` 历史快照模型与只读统计接口（包含 days + stats）。  
**Step 2:** 在实现中采用「定时任务 + 懒更新兜底」策略为过去日期写入/补齐快照，今天则始终从 `daily_tasks` 实时计算打卡状态。  
**Step 3:** 测试：
- 为若干日造 daily_tasks 数据，断言 `GET /api/checkins/stats` 返回的已打卡日期与统计字段符合设计规则；  
- 缺失历史快照时，第一次查询能够自动补齐并在后续查询中复用。  
**Step 4:** Commit  
`git add app/models/checkin.py app/routers/checkins.py app/main.py tests/ && git commit -m "feat: checkins stats API and snapshots"`

---

## Phase 8: 学习资料与收藏

### Task 17: 学习资料模型与 API

**Files:**
- Create: `app/models/material.py`（Material: id, title, description, type link/file, url 或 file_path, source 枚举 user/admin, owner_id 用户或 null 表管理员, visibility 枚举 private/public, created_at）
- Create: `app/routers/materials.py`（GET /api/materials：搜索 keyword、分页，仅列出当前用户可见：自己的 + visibility=public 的；POST /api/materials：用户上传或填链接，存 file 或 url，source=user）
- Modify: `app/main.py`（include_router materials）

**Step 1:** 实现列表过滤与创建；文件上传存 static/uploads/materials。

**Step 2:** 测试：创建一条 material，GET 列表含该条；另一用户仅能见 public。

**Step 3:** Commit  
`git add app/models/material.py app/routers/materials.py app/main.py tests/ && git commit -m "feat: materials API"`

---

### Task 18: 收藏夹 API

**Files:**
- Create: `app/models/favorite.py`（Favorite: id, user_id, material_id, created_at；唯一 (user_id, material_id)）
- Create: `app/routers/materials.py` 中或单独 router：GET /api/materials/favorites，POST /api/materials/favorites（body material_id），DELETE /api/materials/favorites/{material_id}
- Modify: `app/main.py`（若单独则 include）

**Step 1:** 实现收藏/取消/列表；列表返回 material 详情。

**Step 2:** 测试：收藏一条 material，GET favorites 含该条，DELETE 后不含。

**Step 3:** Commit  
`git add app/models/favorite.py app/routers/ tests/ && git commit -m "feat: favorites API"`

---

## Phase 9: 管理后台

### Task 19: 管理员学习资料 CRUD

**Files:**
- Create: `app/routers/admin.py`（依赖项 require_admin：get_current_user 且 is_admin 为 True；GET/POST/PATCH/DELETE /api/admin/materials，管理 source=admin 的资料，所有用户可见 visibility=public）
- Modify: `app/main.py`（include_router admin, prefix /api/admin）

**Step 1:** 实现 require_admin 与 materials 的增删改查；创建时 source=admin，owner_id 可为 null 或当前管理员 id。

**Step 2:** 测试：普通用户调 admin 接口 403；管理员创建 material，普通用户 GET /api/materials 可见（public）。

**Step 3:** Commit  
`git add app/routers/admin.py app/main.py tests/ && git commit -m "feat: admin materials API"`

---

## Phase 10: 前端入口与文档更新

### Task 20: 前端入口页与 API 文档说明

**Files:**
- Create: `static/index.html`（简单导航：登录/注册、聊天、拍照搜题、批改、计划、打卡、错题集、学习资料、收藏；未登录时跳转登录；各功能链到占位页或同一页用 tab）
- Optional: 各功能页 `static/chat.html` 等，或单页内 tab
- Modify: `docs/architecture.md`（将各模块实现状态改为「已完成」，补充数据表列表与 API 端点索引）

**Step 1:** 实现最小可点击的 index.html，登录后 token 存 localStorage，请求时 Header 带 Authorization。

**Step 2:** 根据实际路由与表结构，更新 `docs/architecture.md` 第 3、4、5 节。

**Step 3:** Commit  
`git add static/ docs/architecture.md && git commit -m "feat: frontend index and docs update"`

---

### Task 21: README 与运行说明

**Files:**
- Create: `README.md`（项目简介、环境变量 GLM_API_KEY/SECRET_KEY/DATABASE_URL、安装 pip install -r requirements.txt、运行 uvicorn app.main:app --reload、测试 pytest）
- Optional: `.env.example` 列出所需变量

**Step 1:** 编写 README 与 .env.example。

**Step 2:** Commit  
`git add README.md .env.example && git commit -m "docs: README and env example"`

---

## Phase 11: 个人中心与账号管理

> 详细交互与数据结构见 `2026-03-06-account-center-design.md`。

### Task 22: 账号信息与用户资料

**Files:**
- Create: `app/models/user_profile.py`（或在 `app/models` 中加入 `user_profiles` 表定义）；
- Create: `app/schemas/account.py`（Profile 请求/响应 schema）；
- Create: `app/routers/account.py`：`GET/PUT /api/account/profile`；
- Modify: `app/main.py`（include_router account）。

**Step 1:** 按 account-center 设计文档中 2–3 节，实现 `user_profiles` 表和 `/api/account/profile` 接口。  
**Step 2:** 测试：更新用户名、头像与资料字段，并验证返回结果与数据库一致，邮箱字段只读。  
**Step 3:** Commit  
`git add app/models app/schemas app/routers app/main.py tests/ && git commit -m "feat: account profile endpoint and user_profiles model"`

---

### Task 23: 我上传的资料视图

**Files:**
- Create: `app/routers/account_materials.py` 或在 `app/routers/account.py` 中增加：`GET /api/account/materials`；
- Modify: `app/main.py`（include_router 相关路由）。

**Step 1:** 实现 `GET /api/account/materials`，仅返回当前用户 `owner_id == current_user.id` 的资料，支持与 `GET /api/materials` 一致的分页与 keyword 查询参数。  
**Step 2:** 测试：为不同用户创建 materials，确认 `/api/account/materials` 只返回自己上传的记录。  
**Step 3:** Commit  
`git add app/routers app/main.py tests/ && git commit -m "feat: account materials endpoint"`

---

### Task 24: 账户安全（修改密码）与前端 account.html

**Files:**
- Create: `app/routers/account_security.py` 或在 `app/routers/account.py` 中增加：`POST /api/account/password`；
- Modify: `static/account.html`（实现左侧菜单 + 四个模块的前端结构与交互）；
- Modify: `app/main.py`（include_router 相关路由）。

**Step 1:** 按 account-center 设计文档中 6 节实现 `POST /api/account/password`，校验旧密码并按统一规则验证新密码复杂度。  
**Step 2:** 在 `static/account.html` 实现账号信息、模型设置、「我上传的资料」、账户安全与退出登录的前端界面与最小交互。  
**Step 3:** 测试：调用修改密码接口时，错误旧密码与弱密码有清晰错误码与文案，成功修改后可用新密码登录。  
**Step 4:** Commit  
`git add app/routers static/account.html app/main.py tests/ && git commit -m "feat: account security and account center UI"`

---

## Phase 12: 后端 API 补全（设计文档遗漏功能）

> 以下任务根据 `2026-03-06-frontend-ia-design.md` 等设计文档与当前实现对比，补全遗漏的后端接口。

### Task 25: 聊天会话管理（新建/重命名/删除） ✅

**Files:**
- Modify: `app/routers/chat.py`（新增 `POST /api/chat/sessions`、`PUT /api/chat/sessions/{id}`、`DELETE /api/chat/sessions/{id}`）
- Create: `tests/test_chat_sessions_api.py`

**Step 1:** 按 `frontend-ia-design.md` 6.2 节实现：
- `POST /api/chat/sessions`：创建新空会话，返回 session 信息；
- `PUT /api/chat/sessions/{id}`：重命名会话 title；
- `DELETE /api/chat/sessions/{id}`：删除会话及其所有消息。

**Step 2:** 测试：创建会话、重命名成功、删除后会话不存在。

**Step 3:** Commit  
`git add app/routers/chat.py tests/ && git commit -m "feat: chat session management API"`

---

### Task 26: 错题集增强（复习状态与备注） ✅

**Files:**
- Modify: `app/models/wrong_question.py`（新增 `reviewed`、`notes` 字段）
- Modify: `app/schemas/wrong_question.py`（更新请求/响应）
- Modify: `app/routers/wrong_questions.py`（新增 `PUT /api/wrong-questions/{id}`）
- Modify: `app/database.py`（确保字段迁移）
- Create: `tests/test_wrong_questions_update_api.py`

**Step 1:** 按 `frontend-ia-design.md` 9.3 节实现：
- 模型新增 `reviewed: bool`（是否已复习，默认 False）、`notes: str | None`（用户备注）；
- `PUT /api/wrong-questions/{id}`：更新 reviewed、notes 字段。

**Step 2:** 测试：标记已复习、取消复习、更新备注。

**Step 3:** Commit  
`git add app/models app/schemas app/routers tests/ && git commit -m "feat: wrong question review status and notes"`

---

### Task 27: AI 计划生成预览接口（不落库） ✅

**Files:**
- Modify: `app/routers/plans.py`（新增 `POST /api/plans/generate-preview`，仅返回预览不落库）
- Modify: `app/schemas/plan.py`（PlanPreviewResponse schema）
- Create: `tests/test_plans_generate_preview_api.py`

**Step 1:** 按 `plans-daily-tasks-design.md` 6 节实现：
- `POST /api/plans/generate-preview`：接收 goal, start_date, days 等参数，调用 LLM 生成多日计划预览，返回 `{ "preview": [{ "date": "...", "tasks": [...] }] }`，**不写入数据库**。

**Step 2:** 测试：mock LLM 返回固定结构，验证响应格式正确且数据库无新增记录。

**Step 3:** Commit  
`git add app/routers/plans.py app/schemas tests/ && git commit -m "feat: AI plan generate preview API (no persist)"`

---

### Task 28: 学习资料单条操作（详情/更新/删除） ✅

**Files:**
- Modify: `app/routers/materials.py`（新增 `GET /api/materials/{id}`、`PATCH /api/materials/{id}`、`DELETE /api/materials/{id}`）
- Create: `tests/test_materials_detail_api.py`

**Step 1:** 按 `frontend-ia-design.md` 13.4 节实现：
- `GET /api/materials/{id}`：返回单条资料详情（需验证可见性：自己的或公开的）；
- `PATCH /api/materials/{id}`：更新资料（仅 owner 可操作）；
- `DELETE /api/materials/{id}`：删除资料（仅 owner 或 admin 可操作）。

**Step 2:** 测试：获取详情、owner 可编辑、非 owner 不可编辑、删除后不存在。

**Step 3:** Commit  
`git add app/routers/materials.py tests/ && git commit -m "feat: material detail, update, delete API"`

---

## Phase 13: 前端页面实现（认证类）

> 按 `frontend-ia-design.md` 与 `register-design.md` 实现认证相关前端页面。

### Task 29: 登录页 login.html ✅

**Files:**
- Create: `static/login.html`

**Step 1:** 按 `frontend-ia-design.md` 5.1 节实现：
- 用户名或邮箱 + 密码输入框；
- 「记住登录状态」复选框（控制 localStorage / sessionStorage）；
- 登录成功跳回来源页或首页；
- 错误提示友好展示。

**Step 2:** 手动测试：登录成功/失败场景、记住状态生效。

**Step 3:** Commit  
`git add static/login.html && git commit -m "feat: login page"`

---

### Task 30: 注册页 register.html ✅

**Files:**
- Create: `static/register.html`

**Step 1:** 按 `frontend-ia-design.md` 5.2 节与 `register-design.md` 实现：
- 用户名、邮箱、密码、确认密码字段；
- 前端校验（格式、密码一致性、复杂度）；
- 注册成功自动登录并跳转。

**Step 2:** 手动测试：表单校验、注册成功跳转。

**Step 3:** Commit  
`git add static/register.html && git commit -m "feat: register page"`

---

## Phase 14: 前端页面实现（功能类）

### Task 31: 打卡页 checkins.html ✅

**Files:**
- Create: `static/checkins.html`

**Step 1:** 按 `frontend-ia-design.md` 第 2.5 节与 `checkins-design.md` 实现：
- 月历视图（显示每日打卡状态）；
- 统计区（连续天数、累计天数、最近 7 天等）；
- 月份切换功能；
- 调用 `GET /api/checkins/stats?month=YYYY-MM` 获取数据。

**Step 2:** 手动测试：月历展示、统计正确、月份切换。

**Step 3:** Commit  
`git add static/checkins.html && git commit -m "feat: checkins page"`

---

### Task 32: 拍照搜题页 search.html ✅

**Files:**
- Create: `static/search.html`

**Step 1:** 按 `frontend-ia-design.md` 第 7 节实现：
- 单张图片上传（拖拽或点击，≤10MB）；
- 可选文字说明输入框；
- 结果展示区（题目理解 + 解题步骤 + 最终答案，支持 LaTeX）；
- 本地 localStorage 缓存最近 5 次历史；
- 「加入错题集」按钮。

**Step 2:** 手动测试：上传图片、解析结果、历史记录、加入错题集。

**Step 3:** Commit  
`git add static/search.html && git commit -m "feat: photo search page"`

---

### Task 33: 批改作业页 homework.html ✅

**Files:**
- Create: `static/homework.html`

**Step 1:** 按 `frontend-ia-design.md` 第 8 节实现：
- 多图上传（最多 5 张，拖拽或点击）；
- 可选整体说明输入框；
- 结果按题列表展示（每题含对错、评语）；
- 每题可「加入错题集」。

**Step 2:** 手动测试：多图上传、批改结果展示、加入错题集。

**Step 3:** Commit  
`git add static/homework.html && git commit -m "feat: homework grading page"`

---

### Task 34: 错题集页 wrong-questions.html ✅

**Files:**
- Create: `static/wrong-questions.html`

**Step 1:** 按 `frontend-ia-design.md` 第 9 节实现：
- 单列列表 + 行内展开详情；
- 传统分页；
- 复习状态小圆点标记；
- 详情含完整内容、AI 解析、原图预览、用户备注；
- 删除和复习标记操作。

**Step 2:** 手动测试：列表展示、展开详情、标记复习、删除。

**Step 3:** Commit  
`git add static/wrong-questions.html && git commit -m "feat: wrong questions page"`

---

### Task 35: 学习资料页 materials.html ✓

**Files:**
- Create: `static/materials.html`

**Step 1:** 按 `frontend-ia-design.md` 第 10 节实现：
- 左侧过滤栏 + 右侧资料列表；
- 顶部搜索框 + 「上传资料」按钮；
- 上传表单（标题、描述、类型、可见性）；
- 支持链接型与文件型资料上传。

**Step 2:** 手动测试：搜索过滤、上传链接/文件、列表展示。

**Step 3:** Commit  
`git add static/materials.html && git commit -m "feat: materials page"`

---

### Task 36: 收藏页 favorites.html ✓

**Files:**
- Create: `static/favorites.html`

**Step 1:** 按 `frontend-ia-design.md` 第 11 节实现：
- 与资料页同构布局；
- 仅展示已收藏资料；
- 支持取消收藏。

**Step 2:** 手动测试：收藏列表展示、取消收藏。

**Step 3:** Commit  
`git add static/favorites.html && git commit -m "feat: favorites page"`

---

### Task 37: 资料详情页 material-detail.html ✓

**Files:**
- Create: `static/material-detail.html`

**Step 1:** 按 `frontend-ia-design.md` 第 13 节实现：
- 显示资料完整信息（标题、描述、类型、来源）；
- 「打开链接」或「下载文件」按钮；
- 收藏/取消收藏控件；
- 若为 owner 则显示「编辑资料」入口。

**Step 2:** 手动测试：详情展示、打开/下载、收藏操作。

**Step 3:** Commit  
`git add static/material-detail.html && git commit -m "feat: material detail page"`

---

## Phase 15: 首页与聊天页增强

### Task 38: 首页 index.html 重写（对齐设计文档） ✓

**Files:**
- Modify: `static/index.html`

**Step 1:** 按 `frontend-ia-design.md` 第 2 节全面对齐：
- 布局：左侧 2/3 聊天卡片 + 右侧 1/3 计划卡片和打卡卡片；
- 聊天卡片：直接支持流式 SSE 聊天、Enter 发送、2000 字符上限、未登录禁用；
- 计划卡片：调用 `GET /api/daily-tasks?date=today`，展示今日任务与完成状态；
- 打卡卡片：调用 `GET /api/checkins/stats`，展示今日状态、连续天数、迷你月历；
- 底部功能入口小卡片区。

**Step 2:** 手动测试：各卡片数据加载、聊天流式响应、导航链接。

**Step 3:** Commit  
`git add static/index.html && git commit -m "feat: index page rewrite per frontend-ia-design"`

---

### Task 39: 聊天页 chat.html 增强（会话管理） ✓

**Files:**
- Modify: `static/chat.html`

**Step 1:** 按 `frontend-ia-design.md` 第 6 节增强：
- 左侧会话列表（新建、重命名、删除）；
- 右侧消息区支持 Markdown 和 LaTeX 渲染；
- 长内容折叠与展开；
- 按日期分隔消息。

**Step 2:** 手动测试：会话 CRUD、消息渲染、折叠展开。

**Step 3:** Commit  
`git add static/chat.html && git commit -m "feat: chat page session management and message rendering"`

---

### Task 40: 计划页 plans.html 增强（AI 预览与合并） ✓

**Files:**
- Modify: `static/plans.html`

**Step 1:** 按 `plans-daily-tasks-design.md` 第 6-7 节增强：
- 「AI 生成」按钮打开对话框；
- 调用 `POST /api/plans/generate-preview` 获取预览；
- 支持预览编辑与合并方式选择（覆盖/填充/追加）；
- 按合并策略调用 `PUT /api/daily-tasks` 写入。

**Step 2:** 手动测试：AI 生成预览、编辑、合并写入。

**Step 3:** Commit  
`git add static/plans.html && git commit -m "feat: plans page AI generate preview and merge"`

---

## 执行说明

- 按 Task 1 → Task 24 → Task 25+ 顺序执行；每完成一个 Phase 或 Task 可运行全量测试 `pytest -v`。
- 每完成一个**需求模块**（如 Phase 1 认证、Phase 3 聊天等），更新 `docs/architecture.md` 中该模块的「实现状态」、第 4 节数据表、第 5 节 API 索引。
- 若某任务需调整（如 GLM 接口变更），可在本计划文件中注释或追加「变更说明」，再继续执行。

---

## 附录：新增任务优先级说明

| 优先级 | Phase | 任务范围 | 说明 |
|--------|-------|----------|------|
| P0（核心） | 13 | Task 29-30 | 认证页面（登录/注册）是用户使用的前提 |
| P1（基础功能） | 12 | Task 25-28 | 后端 API 补全，为前端提供完整接口支持 |
| P2（主要页面） | 14 | Task 31-37 | 功能页面实现 |
| P3（增强） | 15 | Task 38-40 | 现有页面对齐设计文档 |
