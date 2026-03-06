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

**Step 2:** 在 `app/models/user.py` 定义 `User`：id, username（唯一）, hashed_password, is_admin（Boolean 默认 False）, created_at。继承 Base。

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
- Create: `app/schemas/auth.py`（RegisterRequest: username, password; LoginRequest: username, password; TokenResponse: access_token, token_type）
- Create: `app/routers/auth.py`（POST /register, POST /login 返回 JWT）
- Modify: `app/main.py`（include_router auth，prefix /api/auth）
- Create: `tests/test_auth_api.py`

**Step 1:** 写 `tests/test_auth_api.py`：用 TestClient 调 POST /api/auth/register 用新用户注册，断言 200 及返回含 access_token；再 POST /api/auth/login 同用户，断言 200 及 token；重复注册同一 username 断言 400。

**Step 2:** 运行 `pytest tests/test_auth_api.py -v`，失败。

**Step 3:** 实现 `app/schemas/auth.py` 与 `app/routers/auth.py`：register 校验用户名长度、查重、hash 密码、写 User、返回 create_access_token({"sub": username}）；login 查用户、verify_password、返回 token。统一异常返回格式 `{"detail": "...", "code": "..."}`。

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
- Create: `app/models/homework.py`（HomeworkRecord: id, user_id, content_type image/text, content_path 或 body, result_json 存每题对错与评语, created_at）
- Create: `app/routers/homework.py`（POST /api/homework/grade：接收图或文本，调 GLM 批改，结果结构化后存 result_json，返回每题对错与评语）
- Modify: `app/main.py`（include_router homework）

**Step 1:** 设计 result_json 结构：如 `[{ "question_index": 1, "correct": true, "comment": "..." }]`。实现上传/文本解析与 GLM prompt（要求按题给出对错和评语）。

**Step 2:** 测试：mock GLM 返回固定 JSON，请求 grade，断言 200 且 result 结构正确。

**Step 3:** Commit  
`git add app/models/homework.py app/routers/homework.py app/main.py tests/ && git commit -m "feat: homework grading API"`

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

### Task 14: 计划与计划项模型

**Files:**
- Create: `app/models/plan.py`（Plan: id, user_id, title, is_ai_generated, created_at, updated_at；PlanItem: id, plan_id, content, done, completed_at 可选）
- Create: `app/schemas/plan.py`
- Modify: `app/database.py`（create_all 含新表）

**Step 1:** 实现模型与 schema。

**Step 2:** 测试：创建 Plan 与若干 PlanItem，更新 done，断言查询一致。

**Step 3:** Commit  
`git add app/models/plan.py app/schemas/plan.py tests/ && git commit -m "feat: plan and plan_item models"`

---

### Task 15: 计划 API 与 AI 生成

**Files:**
- Create: `app/routers/plans.py`（GET/POST /api/plans；GET/POST/PATCH /api/plans/{id}/items；POST /api/plans/generate：body 含目标描述，调 GLM 生成计划标题+条目，创建 Plan 与 PlanItems，返回）
- Modify: `app/main.py`（include_router plans）

**Step 1:** 实现 CRUD；generate 的 prompt 要求返回结构化列表（如 JSON），解析后写入 Plan + PlanItems。

**Step 2:** 测试：mock GLM 返回固定计划 JSON，POST generate，断言 Plan 与 items 创建成功。

**Step 3:** Commit  
`git add app/routers/plans.py app/main.py tests/ && git commit -m "feat: plans API and AI generate"`

---

### Task 16: 打卡 API

**Files:**
- Create: `app/models/checkin.py`（Checkin: id, user_id, date 日期唯一 per user, plan_item_id 可选, note 可选, created_at）
- Create: `app/routers/checkins.py`（GET /api/checkins?date=、from=、to=；POST /api/checkins：body date, plan_item_id 可选, note）
- Modify: `app/main.py`（include_router checkins）

**Step 1:** 实现按日查询与创建；同一用户同一天可允许多条（若设计为多计划项打卡）或唯一。

**Step 2:** 测试：POST 打卡，GET 该日断言存在。

**Step 3:** Commit  
`git add app/models/checkin.py app/routers/checkins.py app/main.py tests/ && git commit -m "feat: checkins API"`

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

## 执行说明

- 按 Task 1 → Task 20 顺序执行；每完成一个 Phase 或 Task 可运行全量测试 `pytest -v`。
- 每完成一个**需求模块**（如 Phase 1 认证、Phase 3 聊天等），更新 `docs/architecture.md` 中该模块的「实现状态」、第 4 节数据表、第 5 节 API 索引。
- 若某任务需调整（如 GLM 接口变更），可在本计划文件中注释或追加「变更说明」，再继续执行。
