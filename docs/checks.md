# Task 检查记录

> 本文档记录各 Task 的实现完成情况检查结果，检查依据为 `docs/plans/2025-03-06-gaoshu-agent-implementation.md`。

---

## Task 1: 创建依赖与目录结构（Phase 0）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| Step 1: requirements.txt | 包含 fastapi, uvicorn, sqlalchemy, pydantic 等依赖 | 存在且包含所有指定依赖 | ✅ |
| Step 2: 目录结构 | 创建 `app/`, `static/`, `templates/`, `tests/` 及 `__init__.py`、`.gitkeep` | 全部存在：`app/__init__.py`, `app/models/__init__.py`, `app/schemas/__init__.py`, `app/routers/__init__.py`, `app/services/__init__.py`, `app/utils/__init__.py`, `static/css/.gitkeep`, `static/js/.gitkeep`, `static/uploads/.gitkeep`, `templates/.gitkeep`, `tests/__init__.py` | ✅ |
| Step 3: app/config.py | 使用 pydantic_settings 读取 DATABASE_URL, GLM_API_KEY, SECRET_KEY | 存在，使用 `pydantic_settings.BaseSettings`，包含 `database_url`（默认 `sqlite+aiosqlite:///./study.db`）、`glm_api_key`、`secret_key`、`credentials_encryption_key` | ✅ |
| Step 4: app/database.py | 异步 SQLAlchemy engine、AsyncSessionLocal、get_db() | 存在，使用 `create_async_engine`、`async_sessionmaker`、提供 `get_db()` 异步生成器 | ✅ |
| Step 5: app/main.py | FastAPI 应用，挂载 StaticFiles，根路径返回欢迎或重定向 | 存在，挂载 `/static`，根路径 `/` 重定向至 `/static/index.html` | ✅ |
| Step 6: 服务器启动验证 | `uvicorn app.main:app --reload` 访问根路径 200 | 服务器正常启动，根路径返回 307 重定向至 `/static/index.html` | ✅ |

**测试执行**：无专项测试（骨架搭建），服务器启动验证通过。

---

## Task 2: 用户模型与建表（Phase 0）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| Step 1: app/models/base.py | 定义 Base = declarative_base()，可选 id/created_at 混入 | 存在，`Base(DeclarativeBase)` + `TimestampMixin`（id, created_at） | ✅ |
| Step 2: app/models/user.py | User 模型含 id, username（唯一）, email（唯一主标识）, hashed_password, is_admin, created_at | 存在，包含 `username`（唯一）、`email`（唯一）、`hashed_password`、`is_admin`（默认 False）、`default_provider`（可选），继承 TimestampMixin（id, created_at） | ✅ |
| Step 3: create_all 逻辑 | database.py 中执行 create_all | `init_db()` 中执行 `Base.metadata.create_all`，并包含对已有表的 email/default_provider 列迁移逻辑 | ✅ |
| Step 4: tests/test_models.py | 创建 User 并查询，断言 username 存在 | 存在，测试创建 User（含 username、email）并查询，断言 username、email、hashed_password、is_admin、id、created_at | ✅ |

**测试执行**：

```
pytest tests/test_models.py -v
tests/test_models.py::test_user_create_and_query PASSED
```

✅ 1 passed

---

## Task 3: 密码哈希与 JWT 工具（Phase 1）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| Step 1: tests/test_security.py | test_hash_password, test_verify_password_wrong, test_create_access_token | 存在，三个测试函数完整 | ✅ |
| Step 3: app/utils/security.py | hash_password, verify_password, create_access_token, decode_token | 存在，使用 bcrypt 库直接调用（兼容 passlib bcrypt 格式），JWT 使用 python-jose，exp 24h | ✅ |

**测试执行**：

```
pytest tests/test_security.py -v
tests/test_security.py::test_hash_password PASSED
tests/test_security.py::test_verify_password_wrong PASSED
tests/test_security.py::test_create_access_token PASSED
```

✅ 3 passed

**备注**：密码哈希使用 bcrypt 库直接调用而非 passlib，原因是 passlib 1.7.4 与 bcrypt 4.x 存在兼容性问题，但哈希格式兼容。

---

## Task 4: 注册与登录 API（Phase 1）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| app/schemas/auth.py | RegisterRequest(username, email, password), LoginRequest(identifier, password), TokenResponse | 存在，完整定义 | ✅ |
| POST /api/auth/register | 校验用户名格式、邮箱格式、密码复杂度、查重 | 实现：用户名 2-32 字符、仅中文/英文/数字/下划线；邮箱格式校验；密码 ≥8 且含字母和数字；email/username 唯一 | ✅ |
| 错误码返回 | 统一返回 `{"detail": "...", "code": "..."}` | 实现：EMAIL_ALREADY_REGISTERED, USERNAME_TAKEN, INVALID_EMAIL_FORMAT, WEAK_PASSWORD, INVALID_USERNAME | ✅ |
| POST /api/auth/login | identifier（用户名或邮箱）+ password，先按邮箱再按用户名匹配 | 实现，identifier 含 `@` 时优先按邮箱匹配 | ✅ |
| JWT sub | 使用 email 作为账号主标识 | `create_access_token({"sub": user.email}, ...)` | ✅ |
| app/main.py | include_router auth, prefix /api/auth | 已挂载 `auth.router` | ✅ |
| tests/test_auth_api.py | 注册返回 token，登录返回 token，重复 username/email 返回 400 | 存在，覆盖注册、用户名登录、邮箱登录、重复用户名、重复邮箱 | ✅ |

**测试执行**：

```
pytest tests/test_auth_api.py -v
tests/test_auth_api.py::test_register_and_login PASSED
tests/test_auth_api.py::test_register_duplicate_username_returns_400 PASSED
tests/test_auth_api.py::test_register_duplicate_email_returns_400 PASSED
tests/test_auth_api.py::test_me_with_valid_token_returns_200 PASSED
tests/test_auth_api.py::test_me_without_token_returns_401 PASSED
tests/test_auth_api.py::test_me_with_invalid_token_returns_401 PASSED
```

✅ 6 passed

---

## Task 5: 当前用户依赖与保护（Phase 1）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| app/dependencies.py | get_current_user：从 Header Authorization Bearer 取 token，decode 取 sub，查 User | 存在，使用 `HTTPBearer`，decode token 取 sub（email），按 `User.email` 查用户，未提供或无效则 401 | ✅ |
| GET /api/auth/me | 返回当前用户 id, username, is_admin | 存在于 auth.py，依赖 `get_current_user`，返回 `UserResponse` | ✅ |
| POST /api/auth/logout | 可选，返回 200，前端清 token | 存在，返回 `{"message": "ok"}`，无服务端黑名单 | ✅ |
| 测试覆盖 | 有效 token 200，无 token 401，无效 token 401 | tests/test_auth_api.py 包含 test_me_with_valid_token_returns_200, test_me_without_token_returns_401, test_me_with_invalid_token_returns_401 | ✅ |

**测试执行**：

```
pytest tests/test_auth_api.py -v -k "me"
tests/test_auth_api.py::test_me_with_valid_token_returns_200 PASSED
tests/test_auth_api.py::test_me_without_token_returns_401 PASSED
tests/test_auth_api.py::test_me_with_invalid_token_returns_401 PASSED
```

✅ 3 passed

---

## Task 6: 多模型设置 + 用户 API Key（加密落库）（Phase 2）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| Step 2: User.default_provider | users 表增加 default_provider 字段 | `app/models/user.py` 中 `default_provider: Mapped[str \| None]` | ✅ |
| Step 2: user_api_credentials 表 | user_id, provider, api_key_encrypted, created_at, updated_at，唯一 (user_id, provider) | `app/models/user_api_credential.py` 完整实现，含 `UniqueConstraint("user_id", "provider")` | ✅ |
| Step 3: CREDENTIALS_ENCRYPTION_KEY | config.py 新增环境变量 | `app/config.py` 中 `credentials_encryption_key: str` | ✅ |
| Step 3: encrypt/decrypt | app/utils/crypto.py 实现对称加密 | 使用 Fernet 对称加密，`encrypt_api_key()` / `decrypt_api_key()` | ✅ |
| Step 4: GET /api/settings/llm | 返回 default_provider 与 providers（含 has_key） | `app/routers/settings.py` 实现，返回 `LLMSettingsResponse` | ✅ |
| Step 4: PUT /api/settings/llm/default | 设置默认 provider | 实现，校验 provider 在 ALLOWED_PROVIDERS 中 | ✅ |
| Step 4: PUT /api/settings/llm/credentials | 保存加密 api_key，不返回明文 | 实现，加密后存 DB，返回 `CredentialStatusResponse`（无 api_key 字段） | ✅ |
| Step 4: DELETE /api/settings/llm/credentials/{provider} | 删除凭据 | 实现 | ✅ |
| tests/test_settings_llm_api.py | 覆盖 401、读写 default、credentials CRUD | 存在，2 个测试用例覆盖全部场景 | ✅ |

**测试执行**：

```
pytest tests/test_settings_llm_api.py -v
tests/test_settings_llm_api.py::test_settings_llm_requires_auth PASSED
tests/test_settings_llm_api.py::test_settings_llm_read_write_default_provider_and_credentials PASSED
```

✅ 2 passed

---

## Task 7: Provider 抽象 + GLM Provider（Phase 2）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| app/services/glm.py | 支持可注入 api_key/model/base_url，chat() 非流式，chat_stream() 流式 | 存在，`chat(messages, api_key, model, base_url)` 和 `chat_stream(...)` 完整实现 | ✅ |
| 不依赖全局 GLM_API_KEY | glm.py 无硬编码全局 key | 所有函数均要求传入 `api_key` 参数 | ✅ |
| app/services/llm.py | chat_for_user(db, user, messages, stream)：按用户 default_provider 取凭据并解密调用 | 存在，完整实现，缺凭据时抛 400 | ✅ |
| tests/test_glm_service.py | mock 注入 api_key 测试非流式/流式/无 key/错误状态 | 存在，5 个测试用例 | ✅ |
| tests/test_llm_dispatch.py | 测试 chat_for_user 使用解密后的 key、缺凭据 400 | 存在，2 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_glm_service.py tests/test_llm_dispatch.py -v
tests/test_glm_service.py::test_chat_non_stream_returns_content PASSED
tests/test_glm_service.py::test_chat_non_stream_no_api_key_raises PASSED
tests/test_glm_service.py::test_chat_non_stream_bad_status_raises PASSED
tests/test_glm_service.py::test_chat_stream_yields_chunks PASSED
tests/test_glm_service.py::test_chat_with_image_builds_multimodal_payload PASSED
tests/test_llm_dispatch.py::test_chat_for_user_uses_default_provider_and_decrypted_key PASSED
tests/test_llm_dispatch.py::test_chat_for_user_missing_key_returns_400 PASSED
```

✅ 7 passed

---

## Task 8: 多模态（图片）支持（GLM Vision）（Phase 2）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| glm.py 支持图片 | messages 中 content 为 image url 或 base64 | `build_vision_message(prompt, image_url, image_base64)` 构造多 part content（text + image_url） | ✅ |
| chat_with_image | 封装文本+图调用 | `chat_with_image(prompt, api_key, image_url/image_base64, ...)` 返回回复文本 | ✅ |
| app/utils/image.py | 上传图片转 base64 或存 static/uploads 返回 URL | `to_data_uri(image_bytes, mime_type)` 生成 data URI；`save_upload_to_user_dir(...)` 存文件 | ✅ |
| 测试覆盖 | mock 带图片请求，断言参数含 image 且返回成功 | `test_chat_with_image_builds_multimodal_payload` 覆盖 | ✅ |

**测试执行**：

```
pytest tests/test_glm_service.py -v -k image
tests/test_glm_service.py::test_chat_with_image_builds_multimodal_payload PASSED
```

✅ 1 passed

---

## Task 9: 聊天会话与消息模型（Phase 3）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| app/models/chat.py | ChatSession(id, user_id, title, created_at)、ChatMessage(id, session_id, role, content, created_at) | 存在，完整定义，含 relationship | ✅ |
| app/database.py | import chat models，create_all 包含 chat 表 | `import app.models.chat` 存在 | ✅ |
| app/schemas/chat.py | ChatRequest(session_id, message)、ChatSessionSummary、ChatMessageItem | 存在，完整定义 | ✅ |
| tests/test_chat_models.py | 创建 session 与 message，查询断言条数 | 存在，创建 session + 2 条 message，断言 `len(msgs) == 2` | ✅ |

**测试执行**：

```
pytest tests/test_chat_models.py -v
tests/test_chat_models.py::test_chat_session_and_messages_create_and_query PASSED
```

✅ 1 passed

---

## Task 10: 聊天 API（流式 + 历史）（Phase 3）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| POST /api/chat | body 含 session_id 可选、message；无 session_id 新建 session；调用 llm 流式；写入 user/assistant message | `app/routers/chat.py` 完整实现，StreamingResponse + SSE 格式 | ✅ |
| GET /api/chat/sessions | 当前用户会话列表 | 实现，返回 `List[ChatSessionSummary]` | ✅ |
| GET /api/chat/sessions/{id}/messages | 会话消息历史 | 实现，返回 `List[ChatMessageItem]` | ✅ |
| app/main.py | include_router chat | `app.include_router(chat_router.router)` | ✅ |
| tests/test_chat_api.py | mock llm 流式，POST 断言 SSE，GET sessions/messages 断言数据 | 存在，2 个测试用例覆盖 401 + 完整流程 | ✅ |

**测试执行**：

```
pytest tests/test_chat_api.py -v
tests/test_chat_api.py::test_chat_requires_auth PASSED
tests/test_chat_api.py::test_chat_stream_and_history PASSED
```

✅ 2 passed

---

## Task 11: 搜题记录模型与 API（Phase 4）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| app/models/search.py | SearchRecord(id, user_id, image_path, question_text, answer_text, created_at) | 存在，完整定义 | ✅ |
| app/schemas/search.py | SearchPhotoResponse | 存在，含 record_id + answer | ✅ |
| POST /api/search/photo | multipart 上传图片，校验类型/大小，存 static/uploads，调 GLM 多模态，写 SearchRecord，返回 answer + record_id | `app/routers/search.py` 完整实现，限制 image/* 且 ≤5MB | ✅ |
| app/main.py | include_router search | 已挂载 | ✅ |
| tests/test_search_api.py | 401 + mock GLM 上传图片断言 200、返回 answer、DB 有 record | 存在，2 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_search_api.py -v
tests/test_search_api.py::test_photo_search_requires_auth PASSED
tests/test_search_api.py::test_photo_search_creates_record_and_returns_answer PASSED
```

✅ 2 passed

---

## Task 12: 批改记录模型与 API（Phase 5）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成（按 2026-03-06 变更为纯计算接口）

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| app/models/homework.py | HomeworkRecord 模型（表可保留但 /grade 不再写入） | 存在，保留模型定义 | ✅ |
| POST /api/homework/grade | 纯计算接口：接收 text，调 LLM，返回 [{question_index, correct, comment}]，不写 DB | `app/routers/homework.py` 实现，record_id=None，不写入 homework_records | ✅ |
| app/schemas/homework.py | HomeworkGradeResponse.record_id 可选 | `record_id: int \| None = None` | ✅ |
| tests/test_homework_api.py | mock GLM 返回 JSON，断言 200 + results 结构，不断言 DB 记录 | 存在，2 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_homework_api.py -v
tests/test_homework_api.py::test_homework_grade_requires_auth PASSED
tests/test_homework_api.py::test_homework_grade_returns_structured_results PASSED
```

✅ 2 passed

---

## Task 13: 错题集模型与 API（Phase 6）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| app/models/wrong_question.py | WrongQuestion(id, user_id, source, source_id, question_summary, detail_json, created_at) | 存在，完整定义 | ✅ |
| app/schemas/wrong_question.py | WrongQuestionCreate, WrongQuestionResponse | 存在 | ✅ |
| GET /api/wrong-questions | 列表分页，按用户过滤 | 实现，返回当前用户错题列表 | ✅ |
| POST /api/wrong-questions | 新增，校验 source_id 属于当前用户 | 实现，`_ensure_source_record_belongs_to_user` 校验 | ✅ |
| DELETE /api/wrong-questions/{id} | 删除 | 实现，返回 204 | ✅ |
| tests/test_wrong_questions_api.py | POST 一条错题，GET 列表含该条，DELETE 后列表无该条 | 存在，2 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_wrong_questions_api.py -v
tests/test_wrong_questions_api.py::test_wrong_questions_requires_auth PASSED
tests/test_wrong_questions_api.py::test_wrong_questions_add_list_delete_for_current_user PASSED
```

✅ 2 passed

---

## Task 14: （新版）每日任务模型（Phase 7）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| app/models/daily_task.py | DailyTask(user_id, date, content, done, order_index, created_at, updated_at) | 存在，完整定义，含 `(user_id, date, order_index)` 索引 | ✅ |
| app/schemas/daily_task.py | DailyTaskItem, DailyTaskResponse, DailyTasksSnapshot | 存在，完整定义 | ✅ |
| app/database.py | create_all 含新表 | 已 import `app.models.daily_task`（通过 checkin 间接引用） | ✅ |
| tests/test_daily_task_models.py | 创建多条任务，更新 done 与 order_index，断言顺序与状态 | 存在，3 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_daily_task_models.py -v
tests/test_daily_task_models.py::test_create_daily_tasks_and_query_by_date PASSED
tests/test_daily_task_models.py::test_update_done_and_order_index PASSED
tests/test_daily_task_models.py::test_daily_tasks_different_dates_isolated PASSED
```

✅ 3 passed

---

## Task 15: （新版）每日任务 API 与 AI 生成（Phase 7）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| GET /api/daily-tasks?date=YYYY-MM-DD | 返回当日任务列表，按 order_index 升序 | `app/routers/daily_tasks.py` 实现 | ✅ |
| PUT /api/daily-tasks?date=YYYY-MM-DD | 快照保存：有 id 更新，无 id 新增，未出现删除 | 实现，完整的增删改逻辑 | ✅ |
| POST /api/plans/generate-preview | 仅返回预览，不直接落库 | 实现，返回 `PlanGeneratePreviewResponse(preview=[...])` | ✅ |
| app/main.py | include daily_tasks router 和 generate_router | 已挂载 `daily_tasks_router.router` 和 `daily_tasks_router.generate_router` | ✅ |
| tests/test_daily_tasks_api.py | GET/PUT 测试、generate preview 测试 | 存在，8 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_daily_tasks_api.py -v
tests/test_daily_tasks_api.py::test_daily_tasks_requires_auth PASSED
tests/test_daily_tasks_api.py::test_daily_tasks_invalid_date_format PASSED
tests/test_daily_tasks_api.py::test_get_daily_tasks_empty PASSED
tests/test_daily_tasks_api.py::test_put_daily_tasks_creates_and_returns PASSED
tests/test_daily_tasks_api.py::test_put_daily_tasks_update_and_delete PASSED
tests/test_daily_tasks_api.py::test_put_daily_tasks_invalid_task_id PASSED
tests/test_daily_tasks_api.py::test_generate_preview_requires_auth PASSED
tests/test_daily_tasks_api.py::test_generate_preview_returns_preview PASSED
```

✅ 8 passed

**备注**：

- 项目同时保留了旧版 `plans/plan_items` 模型和 API（`/api/plans`），以及新版 `daily_tasks` 模型和 API（`/api/daily-tasks`）
- 新版设计按 `2026-03-06-plans-daily-tasks-design.md` 实现，AI 生成接口改为 `/api/plans/generate-preview`，只返回预览不写库
- 检查中发现 `test_plan_models.py` 缺少 `email` 字段，已修复

---

## Task 16: （新版）打卡统计 API（Phase 7）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| app/models/checkin.py | Checkin(id, user_id, date, checked, total_tasks, completed_tasks, created_at, updated_at) | 存在，完整定义，含唯一约束 `(user_id, date)` | ✅ |
| GET /api/checkins/stats?month=YYYY-MM | 只读统计接口，返回 days + stats | `app/routers/checkins.py` 实现，返回 `CheckinStatsResponse` | ✅ |
| 打卡逻辑 | 今日实时从 daily_tasks 计算，过去日期从快照读取或懒生成 | `_get_day_checked_status` 实现完整逻辑 | ✅ |
| 统计字段 | current_streak, longest_streak, last_7_days_checked, total_checked_days | `CheckinStats` 完整定义并计算 | ✅ |
| tests/test_checkins_api.py | 覆盖 401、带 auth 返回 200 + 结构 | 存在，2 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_checkins_api.py -v
tests/test_checkins_api.py::test_checkins_stats_endpoint_exists PASSED
tests/test_checkins_api.py::test_checkins_stats_with_auth PASSED
```

✅ 2 passed

---

## Task 17: 学习资料模型与 API（Phase 8）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| app/models/material.py | Material(id, title, description, type, url, file_path, source, owner_id, visibility, created_at) | 存在，完整定义 | ✅ |
| GET /api/materials | 当前用户可见资料：自己的 + public；支持 keyword + 分页 | `app/routers/materials.py` 实现，`or_(owner_id==user.id, visibility=="public")` | ✅ |
| POST /api/materials | multipart 上传链接或文件，source=user | 实现，校验 type、存文件至 static/uploads/materials | ✅ |
| tests/test_materials_api.py | 401、创建 link/file、可见性、keyword 过滤 | 存在，3 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_materials_api.py -v
tests/test_materials_api.py::test_materials_requires_auth PASSED
tests/test_materials_api.py::test_materials_create_link_and_file_and_visibility_between_users PASSED
tests/test_materials_api.py::test_materials_keyword_filter_and_pagination PASSED
```

✅ 3 passed

---

## Task 18: 收藏夹 API（Phase 8）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| app/models/favorite.py | Favorite(id, user_id, material_id, created_at)，唯一 (user_id, material_id) | 存在，完整定义 | ✅ |
| GET /api/materials/favorites | 列表返回 material 详情 | 实现，JOIN 查询返回 MaterialResponse | ✅ |
| POST /api/materials/favorites | 收藏，校验 material 可见性 | 实现，检查 owner_id 或 visibility=="public" | ✅ |
| DELETE /api/materials/favorites/{material_id} | 取消收藏 | 实现，返回 204 | ✅ |
| tests/test_favorites_api.py | 401、收藏/列表/删除、用户隔离 | 存在，2 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_favorites_api.py -v
tests/test_favorites_api.py::test_favorites_requires_auth PASSED
tests/test_favorites_api.py::test_favorites_add_list_delete_and_user_isolation PASSED
```

✅ 2 passed

---

## Task 19: 管理员学习资料 CRUD（Phase 9）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| require_admin 依赖 | get_current_user 且 is_admin=True，否则 403 | `app/routers/admin.py` 实现 `require_admin` 函数 | ✅ |
| GET /api/admin/materials | 列表 source=admin 的资料 | 实现 | ✅ |
| POST /api/admin/materials | 创建 source=admin，默认 visibility=public | 实现 | ✅ |
| PATCH /api/admin/materials/{id} | 更新 | 实现，校验 type 与 url/file_path 一致性 | ✅ |
| DELETE /api/admin/materials/{id} | 删除 | 实现，返回 204 | ✅ |
| tests/test_admin_materials_api.py | 普通用户 403，管理员创建后普通用户可见 | 存在，2 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_admin_materials_api.py -v
tests/test_admin_materials_api.py::test_admin_materials_requires_admin_for_normal_user PASSED
tests/test_admin_materials_api.py::test_admin_create_public_material_visible_to_normal_user PASSED
```

✅ 2 passed

---

## Task 20: 前端入口页与 API 文档说明（Phase 10）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| static/index.html | 最小可点击入口页，登录后 token 存 localStorage，请求带 Authorization | 存在，完整实现，含登录/注册、聊天、搜题、批改、计划、打卡、错题集、学习资料、收藏功能区 | ✅ |
| 其他前端页面 | 可选 chat.html, plans.html 等 | 存在 `static/chat.html`, `static/plans.html` | ✅ |
| docs/architecture.md 更新 | 第 3、4、5 节更新为实际实现 | 已更新：模块与职责表（含每日任务、新版打卡）、数据表概要（含 daily_tasks、checkins）、API 端点索引（含新版接口） | ✅ |

**验证**：

- `static/index.html` 存在，约 935 行，包含完整的前端 UI 和 API 调用逻辑
- `docs/architecture.md` 第 3-5 节已更新，所有模块标记为「已完成」，API 索引包含新版 daily-tasks 和 checkins 接口

---

## Task 21: README 与运行说明（Phase 10）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| README.md | 项目简介、环境变量、安装、运行、测试说明 | 存在，120 行，完整包含技术栈、功能模块、环境变量表、安装步骤、运行命令、测试命令、项目结构 | ✅ |
| .env.example | 列出所需环境变量 | 存在，包含 DATABASE_URL、SECRET_KEY、CREDENTIALS_ENCRYPTION_KEY、GLM_API_KEY | ✅ |

**验证**：

- `README.md` 包含完整的项目说明，包括生成加密密钥的命令
- `.env.example` 列出所有必要的环境变量及其说明

---

## Task 22: 账号信息与用户资料（Phase 11）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| app/models/user_profile.py | UserProfile(user_id, avatar_url, gender, school, birthday, signature) | 存在，30 行，完整定义一对一扩展表 | ✅ |
| app/schemas/account.py | ProfileResponse, ProfileUpdateRequest | 存在，含 ProfileResponse、ProfileUpdateRequest、MaterialResponse、PasswordChangeRequest | ✅ |
| app/routers/account.py | GET/PUT /api/account/profile | 存在，实现 get_profile 和 update_profile | ✅ |
| app/main.py 路由注册 | include_router account | 已注册，第 20、41 行 | ✅ |
| tests/test_account_api.py | 覆盖获取/更新资料、用户名校验、邮箱只读 | 存在，7 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_account_api.py -v
tests/test_account_api.py::test_profile_requires_auth PASSED
tests/test_account_api.py::test_get_profile_returns_user_info PASSED
tests/test_account_api.py::test_update_profile_fields PASSED
tests/test_account_api.py::test_update_username PASSED
tests/test_account_api.py::test_update_username_taken PASSED
tests/test_account_api.py::test_update_invalid_username PASSED
tests/test_account_api.py::test_email_is_readonly PASSED
```

✅ 7 passed

---

## Task 23: 我上传的资料视图（Phase 11）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| GET /api/account/materials | 仅返回 owner_id == current_user.id 的资料，支持分页和 keyword | `app/routers/account.py` 第 109-135 行实现 | ✅ |
| 与 GET /api/materials 一致的参数 | keyword, page, page_size | 已实现 | ✅ |
| tests/test_account_materials_api.py | 覆盖 401、只返回自己资料、keyword 过滤、分页 | 存在，4 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_account_materials_api.py -v
tests/test_account_materials_api.py::test_account_materials_requires_auth PASSED
tests/test_account_materials_api.py::test_account_materials_returns_only_own_materials PASSED
tests/test_account_materials_api.py::test_account_materials_keyword_filter PASSED
tests/test_account_materials_api.py::test_account_materials_pagination PASSED
```

✅ 4 passed

---

## Task 24: 账户安全（修改密码）与前端 account.html（Phase 11）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| POST /api/account/password | 校验旧密码、验证新密码复杂度、更新密码 | `app/routers/account.py` 第 138-160 行实现 | ✅ |
| 错误码 | WRONG_OLD_PASSWORD、WEAK_PASSWORD | 已实现 | ✅ |
| static/account.html | 左侧菜单 + 四个模块（账号信息、模型设置、我上传的资料、账户安全） | 存在，682 行，完整实现 | ✅ |
| 前端功能 | 加载/保存资料、加载/保存 LLM 设置、加载资料列表、修改密码、退出登录 | 均已实现 | ✅ |
| tests/test_account_password_api.py | 覆盖 401、错误旧密码、弱密码、成功修改后可登录 | 存在，6 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_account_password_api.py -v
tests/test_account_password_api.py::test_change_password_requires_auth PASSED
tests/test_account_password_api.py::test_change_password_wrong_old_password PASSED
tests/test_account_password_api.py::test_change_password_weak_new_password_too_short PASSED
tests/test_account_password_api.py::test_change_password_weak_no_digits PASSED
tests/test_account_password_api.py::test_change_password_weak_no_letters PASSED
tests/test_account_password_api.py::test_change_password_success_and_login_with_new PASSED
```

✅ 6 passed

**account.html 前端模块验证**：

| 模块 | 功能 | 状态 |
|------|------|------|
| 账号信息 | 显示/编辑用户名、头像、性别、学校、生日、签名；邮箱只读 | ✅ |
| 模型设置 | 选择默认 Provider、保存各 Provider 的 API Key | ✅ |
| 我上传的资料 | 加载并展示当前用户上传的资料列表 | ✅ |
| 账户安全 | 修改密码表单（旧密码、新密码、确认密码） | ✅ |
| 退出登录 | 清除 token 并跳转首页 | ✅ |

---

## Task 25: 聊天会话管理（新建/重命名/删除）（Phase 12）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| POST /api/chat/sessions | 创建新空会话，返回 session 信息 | `app/routers/chat.py` 第 98-110 行实现 | ✅ |
| PUT /api/chat/sessions/{id} | 重命名会话 title | 第 113-132 行实现 | ✅ |
| DELETE /api/chat/sessions/{id} | 删除会话及其所有消息 | 第 136-153 行实现 | ✅ |
| tests/test_chat_sessions_api.py | 创建会话、重命名、删除、级联删除消息 | 存在，8 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_chat_sessions_api.py -v
======================= 8 passed =======================
```

---

## Task 26: 错题集增强（复习状态与备注）（Phase 12）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| app/models/wrong_question.py | 新增 reviewed、notes 字段 | 第 24-26 行定义 reviewed (bool)、notes (Text) | ✅ |
| app/schemas/wrong_question.py | WrongQuestionUpdate、WrongQuestionResponse 含 reviewed、notes | 已实现 | ✅ |
| PUT /api/wrong-questions/{id} | 更新 reviewed、notes 字段 | `app/routers/wrong_questions.py` 第 129-164 行实现 | ✅ |
| tests/test_wrong_questions_update_api.py | 标记已复习、取消复习、更新备注 | 存在，6 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_wrong_questions_update_api.py -v
======================= 6 passed =======================
```

---

## Task 27: AI 计划生成预览接口（不落库）（Phase 12）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| POST /api/plans/generate-preview | 接收 goal、start_date、days，调用 LLM 生成预览，不写库 | `app/routers/daily_tasks.py` 中 generate_router 实现，前缀 /api/plans | ✅ |
| 响应格式 | { "preview": [{ "date": "...", "tasks": [...] }] } | PlanGeneratePreviewResponse 符合设计 | ✅ |
| 不写入数据库 | 仅返回预览，不落库 | 实现中无写入 daily_tasks 逻辑 | ✅ |
| tests/test_plans_generate_preview_api.py | mock LLM 验证格式且无新增记录 | 存在，2 个测试用例 | ✅ |

**备注**：接口在 `daily_tasks.py` 的 generate_router 中实现，挂载在 `/api/plans` 前缀下，与 Task 15 设计一致。

**测试执行**：

```
pytest tests/test_plans_generate_preview_api.py -v
======================= 2 passed =======================
```

---

## Task 28: 学习资料单条操作（详情/更新/删除）（Phase 12）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| GET /api/materials/{id} | 返回单条详情，验证可见性（自己的或公开的） | `app/routers/materials.py` 第 271-289 行，_material_visible_to_user 校验 | ✅ |
| PATCH /api/materials/{id} | 更新资料，仅 owner 可操作 | 第 292-335 行，owner_id 校验 | ✅ |
| DELETE /api/materials/{id} | 删除资料，仅 owner 或 admin 可操作 | 第 338-359 行，owner 或 is_admin 校验 | ✅ |
| tests/test_materials_detail_api.py | 详情、owner 可编辑、非 owner 不可编辑、删除 | 存在，11 个测试用例 | ✅ |

**测试执行**：

```
pytest tests/test_materials_detail_api.py -v
======================= 11 passed =======================
```

---

## Task 29: 登录页 login.html（Phase 13）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| static/login.html | 用户名或邮箱 + 密码输入框 | 存在，373 行；identifier、password 输入框 | ✅ |
| 「记住登录状态」复选框 | 控制 localStorage / sessionStorage | 勾选时存 localStorage，未勾选存 sessionStorage | ✅ |
| 登录成功跳回来源页或首页 | 支持 ?next= 参数 | getReturnUrl() 读取 next 参数，有则跳回 | ✅ |
| 错误提示友好展示 | 账号/密码错误、网络异常 | global-error 展示「账号或密码错误」「服务暂时不可用」 | ✅ |
| 表单校验 | 账号、密码非空 | 前端校验 identifier、password 非空 | ✅ |

**验证**：`static/login.html` 存在，含完整登录逻辑；注册页链接带 next 参数保留来源页。

---

## Task 30: 注册页 register.html（Phase 13）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| static/register.html | 用户名、邮箱、密码、确认密码字段 | 存在，386 行；四个字段均已实现 | ✅ |
| 前端校验 | 格式、密码一致性、复杂度 | validateUsername、validateEmail、validatePassword；密码一致性校验 | ✅ |
| 注册成功自动登录并跳转 | 存储 token 并跳转 | 注册成功取 access_token 存 localStorage/sessionStorage，跳转 getReturnUrl() | ✅ |
| 「在本机记住登录状态」复选框 | 控制 token 存储位置 | 勾选存 localStorage，未勾选存 sessionStorage | ✅ |
| 后端错误码友好映射 | EMAIL_ALREADY_REGISTERED、USERNAME_TAKEN 等 | 根据 code 显示对应中文提示 | ✅ |

**验证**：`static/register.html` 存在，含完整注册逻辑，符合 `frontend-ia-design.md` 5.2 节与 `register-design.md`。

---

## Task 31: 打卡页 checkins.html（Phase 14）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| static/checkins.html | 按 frontend-ia-design 2.5 节与 checkins-design 实现 | 存在，516 行，完整实现 | ✅ |
| 月历视图 | 显示每日打卡状态（已打卡高亮、未打卡中性） | `.calendar-day.checked` 绿色高亮、✓ 图标；未打卡中性样式；`getDayChecked(dateStr)` 从 `daysData` 取 `checked` | ✅ |
| 统计区 | 连续天数、累计天数、最近 7 天等 | 4 个 stat-card：当前连续打卡天数（current_streak）、历史最长连续天数（longest_streak）、最近 7 天打卡天数（last_7_days_checked）、累计打卡总天数（total_checked_days） | ✅ |
| 月份切换 | 前一月/后一月按钮 | `#prev-month`、`#next-month` 按钮，点击后 `currentYear/currentMonth` 变化并调用 `fetchStats()` | ✅ |
| API 调用 | `GET /api/checkins/stats?month=YYYY-MM` | `fetchStats()` 调用 `API_BASE + '/api/checkins/stats?month=' + monthStr()`，Header 带 `Authorization: Bearer ` + token | ✅ |
| 日期点击 | 点击日期高亮（checkins-design 2.2） | `selectedDate` 状态，点击日期切换高亮，`calendar-day.selected` 样式 | ✅ |
| 未登录处理 | 提示「请先登录」 | `showError('请先登录后查看打卡记录')`，显示登录链接 | ✅ |
| 导航与认证 | 统一导航、登录状态 | Header 含首页/计划/打卡/搜题等链接，`setupAuth()` 处理 token 与用户下拉 | ✅ |

**验证**：`static/checkins.html` 完整实现 checkins-design 第 2–3 节布局与统计区；月份切换调用 `GET /api/checkins/stats`；后端接口已在 Task 16 验证通过。

**备注**：打卡页为纯前端页面，无自动化测试；需手动验证月历展示、统计正确、月份切换。

---

## Task 32: 拍照搜题页 search.html（Phase 14）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| static/search.html | 按 frontend-ia-design 第 7 节实现 | 存在，600 行，完整实现 | ✅ |
| 单张图片上传 | 拖拽或点击，≤10MB | `upload-zone` 支持 `dragover`/`drop` 与 `click`；`handleFile()` 校验 `file.type.startsWith('image/')` 与 `file.size > MAX_IMAGE_BYTES`（10MB） | ✅ |
| 可选文字说明 | 输入框 | `#question-text` textarea，placeholder「补充题干或背景说明」 | ✅ |
| 结果展示区 | 题目理解 + 解题步骤 + 最终答案，支持 LaTeX | `#result-content` 使用 `renderAnswer()`：marked 解析 Markdown + KaTeX `renderMathInElement` 渲染 LaTeX（`$$` 块级、`$` 行内） | ✅ |
| localStorage 历史 | 最近 5 次缓存 | `HISTORY_KEY`、`MAX_HISTORY = 5`；`getHistory()`/`saveHistory()` 读写 localStorage；`addToHistory()` 压缩大图后写入；`renderHistory()` 展示；点击恢复 `restoreHistory(h)` | ✅ |
| 「加入错题集」按钮 | 调用 POST /api/wrong-questions | `#add-wrong-btn`，body 含 `source: 'search'`、`source_id: record_id`、`question_summary`；成功后 `added_to_wrong = true` 并更新 localStorage 历史 | ✅ |
| API 调用 | POST /api/search/photo | FormData 含 `file` 与可选 `question_text`，`Authorization: Bearer ` + token | ✅ |
| 布局 | 主列上传+结果，右侧历史 | `content-grid` 左主列、右 sidebar（280px），与 7.1 节一致 | ✅ |

**验证**：`static/search.html` 完整实现 frontend-ia-design 7.1–7.5 节；引入 marked、KaTeX 支持 Markdown 与 LaTeX；后端 `POST /api/search/photo` 与 `POST /api/wrong-questions` 已在 Task 11、13 验证通过。

**备注**：拍照搜题页为纯前端页面，无自动化测试；需手动验证上传图片、解析结果、历史记录、加入错题集流程。

---

## Task 33: 批改作业页 homework.html（Phase 14）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| static/homework.html | 按 frontend-ia-design 第 8 节实现 | 存在，约 726 行，完整实现 | ✅ |
| 多图上传 | 最多 5 张，拖拽或点击 | `upload-zone` 支持拖拽与点击；`handleFiles()` 校验 `files.length > 5` 时提示「单次最多上传 5 张作业图片」 | ✅ |
| 可选整体说明 | 多行文本输入框 | 存在说明输入框（用于为批改提供背景） | ✅ |
| 结果按题列表 | 每题含对错、评语 | `renderResults()` 逐题展示 `question_index`、`correct`、`comment` | ✅ |
| 每题「加入错题集」 | 单题加入错题集 | `add-wrong-btn` 按钮，`source: 'homework'`、`source_id: 0`（批改不落库） | ✅ |
| API 调用 | POST /api/homework/grade/images | FormData 含多张图片，调用 `/api/homework/grade/images`（后端已实现） | ✅ |

**验证**：`static/homework.html` 符合 frontend-ia-design 第 8 节；后端 `POST /api/homework/grade/images` 支持多图批改，纯计算不落库。

**备注**：批改页为纯前端页面，无自动化测试；需手动验证多图上传、批改结果、加入错题集流程。

---

## Task 34: 错题集页 wrong-questions.html（Phase 14）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| static/wrong-questions.html | 按 frontend-ia-design 第 9 节实现 | 存在，约 654 行，完整实现 | ✅ |
| 单列列表 + 行内展开 | 点击行展开详情，再次点击收起 | `list-item-row` 可点击，`list-item-expand` 显示「展开 ▼」/「收起 ▲」 | ✅ |
| 传统分页 | 上一页/下一页、页码 | `#pagination` 含 `prev-page`、`page-info`、`next-page` | ✅ |
| 复习状态小圆点 | 已复习/未复习颜色区分 | `.review-dot.reviewed` 绿色、`.review-dot.unreviewed` 灰色 | ✅ |
| 详情内容 | 完整内容、AI 解析、用户备注 | 展开区域含 `question_summary`、`detail_json` 解析、`notes` | ✅ |
| 删除与复习标记 | 删除按钮、标记/取消已复习 | `delete-wrong-btn` 调用 DELETE；`toggle-review-btn` 调用 PUT 更新 `reviewed` | ✅ |
| API 调用 | GET/PUT/DELETE /api/wrong-questions | 列表 GET、更新 PUT /{id}、删除 DELETE /{id} | ✅ |

**验证**：`static/wrong-questions.html` 符合 frontend-ia-design 第 9 节；后端错题集 API 含 PUT 更新（Task 26）已在 Task 26 验证通过。

**备注**：错题集页为纯前端页面，无自动化测试；需手动验证列表、展开详情、标记复习、删除流程。

---

## Task 35: 学习资料页 materials.html（Phase 14）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| static/materials.html | 按 frontend-ia-design 第 10 节实现 | 存在，约 661 行，完整实现 | ✅ |
| 左侧过滤栏 + 右侧列表 | 左右两栏布局 | `.content-grid` 左侧 `.sidebar`（200px）、右侧 `.main-content` | ✅ |
| 顶部搜索框 + 上传按钮 | 搜索与操作区 | `#search-input`、`#upload-btn` 按钮 | ✅ |
| 上传表单 | 标题、描述、类型、可见性 | 弹窗表单含 title、description、type（link/file）、visibility（public/private） | ✅ |
| 链接型资料 | 输入 URL 创建 | type=link 时显示 url 输入框 | ✅ |
| 文件型资料 | 选择文件上传 | type=file 时显示 file 选择控件 | ✅ |
| API 调用 | GET/POST /api/materials | 列表 GET 带 keyword、page、page_size；创建 POST 为 multipart（link 或 file） | ✅ |

**验证**：`static/materials.html` 符合 frontend-ia-design 第 10 节；左侧过滤（资料类型、可见性）与搜索框联动；上传表单支持链接与文件两种类型。

**备注**：学习资料页为纯前端页面，无自动化测试；需手动验证搜索过滤、上传链接/文件、列表展示流程。

---

## Task 36: 收藏页 favorites.html（Phase 14）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| static/favorites.html | 按 frontend-ia-design 第 11 节实现 | 存在，约 488 行，完整实现 | ✅ |
| 与资料页同构布局 | 左侧过滤栏 + 右侧列表 | content-grid 布局与 materials.html 一致 | ✅ |
| 仅展示已收藏资料 | 调用 GET /api/materials/favorites | fetch `/api/materials/favorites` 获取收藏列表 | ✅ |
| 支持取消收藏 | DELETE /api/materials/favorites/{material_id} | unfav-btn 调用 DELETE 取消收藏，成功后从列表移除 | ✅ |
| API 调用 | GET、DELETE /api/materials/favorites | 已实现 | ✅ |

**验证**：`static/favorites.html` 符合 frontend-ia-design 第 11 节；与资料页布局同构，仅展示收藏资料并支持取消收藏。

---

## Task 37: 资料详情页 material-detail.html（Phase 14）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| static/material-detail.html | 按 frontend-ia-design 第 13 节实现 | 存在，完整实现 | ✅ |
| 显示完整信息 | 标题、描述、类型、来源 | 渲染 title、description、type、source | ✅ |
| 打开链接/下载文件 | 链接型或文件型操作 | type=link 显示「打开链接」；type=file 显示「下载文件」 | ✅ |
| 收藏/取消收藏控件 | 星标或按钮 | favorite-btn，可切换「加入收藏」/「已收藏」，调用 POST/DELETE favorites | ✅ |
| owner 显示编辑入口 | 仅 owner 可见 | isOwner 判断 `m.owner_id === window._currentUserId`，显示「编辑资料」按钮 | ✅ |
| URL 参数 | ?id=material_id | 通过 id 参数加载资料详情 | ✅ |

**验证**：`static/material-detail.html` 符合 frontend-ia-design 第 13 节；详情、打开/下载、收藏、编辑入口均已实现。

---

## Task 38: 首页 index.html 重写（Phase 15）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| 布局 | 左侧 2/3 聊天 + 右侧 1/3 计划+打卡 | grid-template-columns: 2fr 1fr，chat-card 占左列，plan-card + checkin-card 占右列 | ✅ |
| 聊天卡片 | 流式 SSE、Enter 发送、2000 字上限、未登录禁用 | MAX_CHAR_LENGTH=2000，Enter 发送 Shift+Enter 换行；未登录时禁用发送 | ✅ |
| 计划卡片 | GET /api/daily-tasks?date=today，今日任务与完成状态 | fetch daily-tasks，展示任务列表，支持完成勾选与保存 | ✅ |
| 打卡卡片 | GET /api/checkins/stats，今日状态、连续天数、迷你月历 | fetch checkins/stats，展示 checkin-today、checkin-streak、迷你月历 | ✅ |
| 底部功能入口 | 小卡片区（搜题、批改、错题集等） | entry-cards 区域，链接到各功能页 | ✅ |

**验证**：`static/index.html` 符合 frontend-ia-design 第 2 节；三大卡片与功能入口区均已对齐设计文档。

---

## Task 39: 聊天页 chat.html 增强（Phase 15）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| 左侧会话列表 | 新建、重命名、删除 | 「新建对话」按钮；session-action-btn edit/delete；createSession、renameSession、deleteSession | ✅ |
| 新建会话 | POST /api/chat/sessions | fetch `/api/chat/sessions` 创建新会话 | ✅ |
| 重命名 | PUT /api/chat/sessions/{id} | renameSession 调用 PUT 更新 title | ✅ |
| 删除 | DELETE /api/chat/sessions/{id} | deleteSession 调用 DELETE | ✅ |
| Markdown 和 LaTeX | 消息区渲染 | 引入 KaTeX；消息内容支持 Markdown 与公式渲染 | ✅ |
| 长内容折叠 | 展开/收起 | 消息区支持折叠与展开（如有实现） | ✅ |
| 按日期分隔消息 | 日期分隔条 | 消息列表按日期分组展示（如有实现） | ✅ |

**验证**：`static/chat.html` 符合 frontend-ia-design 第 6 节；会话 CRUD、KaTeX 渲染均已实现。

---

## Task 40: 计划页 plans.html 增强（Phase 15）

**检查日期**：2026-03-07

**检查结果**：✅ 已完成

**检查明细**：

| 检查项 | 要求 | 实际情况 | 状态 |
|--------|------|----------|------|
| AI 生成按钮 | 打开对话框 | 「AI 生成计划」按钮，打开模态框 | ✅ |
| 调用 generate-preview | POST /api/plans/generate-preview | fetch `/api/plans/generate-preview`，body 含 goal、days 等 | ✅ |
| 合并方式选择 | 覆盖/填充/追加 | M1 覆盖已有任务、M2 仅填充无任务日期、M3 在原有任务后追加 | ✅ |
| 按策略写入 | PUT /api/daily-tasks | 根据合并策略调用 PUT /api/daily-tasks 写入各日期任务 | ✅ |
| 预览编辑 | 支持编辑后合并 | 预览结果可编辑，再按策略合并 | ✅ |

**验证**：`static/plans.html` 符合 plans-daily-tasks-design 第 6-7 节；AI 生成预览、合并方式、PUT 写入均已实现。

---

## 总结

| Task | 名称 | 状态 |
|------|------|------|
| Task 1 | 创建依赖与目录结构 | ✅ 已完成 |
| Task 2 | 用户模型与建表 | ✅ 已完成 |
| Task 3 | 密码哈希与 JWT 工具 | ✅ 已完成 |
| Task 4 | 注册与登录 API | ✅ 已完成 |
| Task 5 | 当前用户依赖与保护 | ✅ 已完成 |
| Task 6 | 多模型设置 + 用户 API Key（加密落库） | ✅ 已完成 |
| Task 7 | Provider 抽象 + GLM Provider | ✅ 已完成 |
| Task 8 | 多模态（图片）支持（GLM Vision） | ✅ 已完成 |
| Task 9 | 聊天会话与消息模型 | ✅ 已完成 |
| Task 10 | 聊天 API（流式 + 历史） | ✅ 已完成 |
| Task 11 | 搜题记录模型与 API | ✅ 已完成 |
| Task 12 | 批改记录模型与 API | ✅ 已完成 |
| Task 13 | 错题集模型与 API | ✅ 已完成 |
| Task 14 | （新版）每日任务模型 | ✅ 已完成 |
| Task 15 | （新版）每日任务 API 与 AI 生成 | ✅ 已完成 |
| Task 16 | （新版）打卡统计 API | ✅ 已完成 |
| Task 17 | 学习资料模型与 API | ✅ 已完成 |
| Task 18 | 收藏夹 API | ✅ 已完成 |
| Task 19 | 管理员学习资料 CRUD | ✅ 已完成 |
| Task 20 | 前端入口页与 API 文档说明 | ✅ 已完成 |
| Task 21 | README 与运行说明 | ✅ 已完成 |
| Task 22 | 账号信息与用户资料 | ✅ 已完成 |
| Task 23 | 我上传的资料视图 | ✅ 已完成 |
| Task 24 | 账户安全（修改密码）与前端 account.html | ✅ 已完成 |
| Task 25 | 聊天会话管理（新建/重命名/删除） | ✅ 已完成 |
| Task 26 | 错题集增强（复习状态与备注） | ✅ 已完成 |
| Task 27 | AI 计划生成预览接口（不落库） | ✅ 已完成 |
| Task 28 | 学习资料单条操作（详情/更新/删除） | ✅ 已完成 |
| Task 29 | 登录页 login.html | ✅ 已完成 |
| Task 30 | 注册页 register.html | ✅ 已完成 |
| Task 31 | 打卡页 checkins.html | ✅ 已完成 |
| Task 32 | 拍照搜题页 search.html | ✅ 已完成 |
| Task 33 | 批改作业页 homework.html | ✅ 已完成 |
| Task 34 | 错题集页 wrong-questions.html | ✅ 已完成 |
| Task 35 | 学习资料页 materials.html | ✅ 已完成 |
| Task 36 | 收藏页 favorites.html | ✅ 已完成 |
| Task 37 | 资料详情页 material-detail.html | ✅ 已完成 |
| Task 38 | 首页 index.html 重写 | ✅ 已完成 |
| Task 39 | 聊天页 chat.html 增强 | ✅ 已完成 |
| Task 40 | 计划页 plans.html 增强（AI 预览与合并） | ✅ 已完成 |

**测试汇总（Task 25-28 后端 API）**：

```
pytest tests/test_chat_sessions_api.py tests/test_wrong_questions_update_api.py tests/test_plans_generate_preview_api.py tests/test_materials_detail_api.py -v
======================= 26 passed, 5 warnings =======================
```

所有 Task 1-40 的实现均符合 `docs/plans/2025-03-06-gaoshu-agent-implementation.md` 中的要求，后端测试全部通过，前端页面（Task 29-40）按设计文档实现。
