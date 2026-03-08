# 实现计划执行变更记录

> 记录按 `docs/plans/2025-03-06-gaoshu-agent-implementation.md` 逐 Task 执行时的检查结论与变更（设计文档曾大幅更新，存在已完成、部分完成或需调整等情况）。

---

## Task 1：创建依赖与目录结构（Phase 0）

- **执行日期**：2026-03-07
- **结论**：**已完成，无需修改**
- **检查项**：
  - `requirements.txt` 存在且包含计划所列依赖（fastapi、uvicorn、sqlalchemy、pydantic、pydantic-settings、python-dotenv、httpx、passlib、python-jose、python-multipart、aiosqlite、pytest、pytest-asyncio）。
  - `app/__init__.py`、`app/main.py`、`app/config.py`、`app/database.py` 存在。
  - `app/models/`、`app/schemas/`、`app/routers/`、`app/services/`、`app/utils/` 均有 `__init__.py`。
  - `static/css/.gitkeep`、`static/js/.gitkeep`、`static/uploads/.gitkeep`、`templates/.gitkeep`、`tests/__init__.py` 存在。
  - `app/config.py` 使用 `pydantic_settings.BaseSettings` 读取 `DATABASE_URL`（默认 `sqlite+aiosqlite:///./study.db`）、`GLM_API_KEY`、`SECRET_KEY`。
  - `app/database.py` 提供异步 engine、`AsyncSessionLocal`、`get_db()` 异步生成器。
  - `app/main.py` 创建 FastAPI 应用，挂载 StaticFiles 到 `/static`，根路径重定向到 `/static/index.html`（若存在）。
- **改动**：无代码改动。已更新 `docs/architecture.md` 第 7 节，补充 Phase 0 / Task 1 的实现状态说明。

---

## Task 2：用户模型与建表（Phase 0）

- **执行日期**：2026-03-07
- **结论**：**部分已完成，按设计文档补全并修改**
- **检查项**：
  - `app/models/base.py` 已存在（DeclarativeBase + TimestampMixin，id/created_at），与 Step 1 一致，未修改。
  - `app/models/user.py` 原缺 **email** 字段；按 `2026-03-06-register-design.md` 要求，email 为必填且唯一、账号主标识。
  - `app/database.py` 已有 create_all 与 models 导入，已满足 Step 3；补充 init_db 内对已有 `users` 表的 `email` 列迁移（若不存在则 ADD COLUMN）。
  - `tests/test_models.py` 已有 User 创建与 username 断言；补充创建时传入 `email`，并断言 `email` 存在。
- **改动**：
  - **app/models/user.py**：新增 `email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)`。
  - **tests/test_models.py**：User 构造增加 `email="testuser@example.com"`，断言 `found.email == "testuser@example.com"`。
  - **app/database.py**：init_db 中在 default_provider 迁移前增加对 `email` 列的检查与 `ALTER TABLE users ADD COLUMN email VARCHAR(255)`。
- **测试**：`pytest tests/test_models.py -v` 通过。
- **说明**：注册/登录 API（`app/routers/auth.py`、`app/schemas/auth.py`）尚未接收或写入 email，将在 Task 4 中按 register-design 调整；当前仅完成用户模型与建表。

---

## Task 3：密码哈希与 JWT 工具（Phase 1）

- **执行日期**：2026-03-07
- **结论**：**已完成，小幅调整以通过测试**
- **检查项**：
  - `app/utils/security.py` 与 `tests/test_security.py` 已存在。
  - 测试已包含 `test_hash_password`、`test_verify_password_wrong`、`test_create_access_token`（decode 后含 sub），符合 Step 1。
  - 实现已有 `hash_password`、`verify_password`、`create_access_token`（jose JWT，exp 24h）、`decode_token` 返回 payload 或 None。
- **改动**：
  - 计划要求「passlib bcrypt」；当前环境 passlib 1.7.4 与 bcrypt 4.x 在 backend 检测时存在兼容性问题（72 字节限制导致初始化报错），故 **保留使用 bcrypt 库直接调用**（哈希格式与 passlib 的 bcrypt 兼容），并在 `app/utils/security.py` 顶部注释说明原因。
  - JWT 部分未改：`create_access_token(data, secret_key)`、`decode_token(token, secret_key)` 使用 python-jose，exp 24h。
- **测试**：`pytest tests/test_security.py -v` 三例全部通过。

---

## Task 4：注册与登录 API（Phase 1）

- **执行日期**：2026-03-07
- **结论**：**按设计文档实现并替换旧版（仅用户名注册/登录）**
- **依据**：`docs/plans/2026-03-06-register-design.md` 与实现计划 Task 4。
- **改动**：
  - **app/schemas/auth.py**：RegisterRequest 增加 **email** 字段；LoginRequest 改为 **identifier**（用户名或邮箱）+ password；TokenResponse、UserResponse 不变。
  - **app/routers/auth.py**：register 校验用户名（2–32 字符、仅中文/英文/数字/下划线）、邮箱格式、密码（≥8 且同时含字母与数字）；查重 email、username；错误统一返回 400 且 `{"detail": "...", "code": "..."}`（EMAIL_ALREADY_REGISTERED、USERNAME_TAKEN、INVALID_EMAIL_FORMAT、WEAK_PASSWORD、INVALID_USERNAME 等）。login 先按邮箱再按用户名匹配 identifier，失败返回 401 且 detail+code。创建用户时写入 email；JWT 的 sub 改为 **user.email**（账号主标识）。
  - **app/dependencies.py**：get_current_user 由 token 的 sub 按 **User.email** 查用户（原为 User.username）。
  - **tests/test_auth_api.py**：注册请求改为含 username+email+password；登录改为 identifier+password，并增加「用邮箱登录」断言；增加 test_register_duplicate_email_returns_400；重复用户名/邮箱断言 400 及 body.code。
  - **其他测试**：凡调用 `POST /api/auth/register` 的用例（test_checkins_api、test_chat_api、test_search_api、test_homework_api、test_plans_api、test_settings_llm_api、test_wrong_questions_api、test_materials_api、test_favorites_api、test_admin_materials_api）均改为传入 email（如 `f"{username}@example.com"`）及符合复杂度的密码（如 `pass12345`），以保证与新注册接口一致。
- **测试**：`pytest tests/test_auth_api.py -v` 及上述相关测试均通过。

---

## Task 5：当前用户依赖与保护（Phase 1）

- **执行日期**：2026-03-07
- **结论**：**已完成，仅补充可选 POST /logout**
- **检查项**：
  - `app/dependencies.py` 已存在且实现 `get_current_user`：从 Header Authorization Bearer 取 token，decode 取 sub（email），按 User.email 查用户，未提供或无效则 raise HTTPException(401)。
  - GET /api/auth/me 已在 auth router 中实现，依赖 `get_current_user`，返回 id、username、is_admin（不返回密码）。
  - tests/test_auth_api.py 已包含：带有效 token 请求 /me 得 200、无 token 得 401、无效 token 得 401。
- **改动**：
  - **app/routers/auth.py**：新增可选 **POST /api/auth/logout**，返回 200 及 `{"message": "ok"}`，无服务端状态，前端收到后清除 token（未实现 token 黑名单）。
- **测试**：`pytest tests/test_auth_api.py -v` 通过。

---

## Task 6：多模型设置 + 用户 API Key（加密落库）（Phase 2）

- **执行日期**：2026-03-07
- **结论**：**已完成，无需修改**
- **检查项**：
  - **Step 1（测试）**：未登录访问 settings → 401；登录后 GET /api/settings/llm 返回 default_provider 与 providers（含 has_key）；PUT /api/settings/llm/default、PUT /api/settings/llm/credentials（密文落库、接口不返回明文）、DELETE /api/settings/llm/credentials/{provider} 均已覆盖于 `tests/test_settings_llm_api.py`。
  - **Step 2（模型）**：`app/models/user.py` 已有 `default_provider`；`app/models/user_api_credential.py` 已有 user_api_credentials 表及唯一约束 (user_id, provider)；`app/models/__init__.py` 与 `app/database.py` 已导入该模型。
  - **Step 3（加密与配置）**：`app/config.py` 已有 `credentials_encryption_key`；`app/utils/crypto.py` 已实现 `encrypt_api_key()` / `decrypt_api_key()`（Fernet 对称加密）。
  - **Step 4（settings router）**：`app/routers/settings.py` 已实现上述四个端点且不返回明文 key；`app/main.py` 已 include settings router。
- **改动**：无。与实现计划 Task 6 一致，仅做核对并更新文档。
- **测试**：`pytest tests/test_settings_llm_api.py -v` 通过。

---

## Task 7：Provider 抽象 + GLM Provider（Phase 2）

- **执行日期**：2026-03-07
- **结论**：**业务实现已完成，仅修正测试以符合当前 User 模型**
- **检查项**：
  - **app/services/glm.py**：已支持可注入 `api_key`、`model`、`base_url`；`chat()` 非流式返回文本，`chat_stream()` 流式 yield content delta；无全局 GLM_API_KEY 依赖。符合计划 Step 1–2。
  - **app/services/llm.py**：已实现 `chat_for_user(db, user, messages, stream)`，从 DB 取 user.default_provider 对应凭据并解密后调用 provider；缺凭据或未配置时抛 400（提示去设置）。符合计划 Step 2。
  - **app/dependencies.py**：计划要求「get_user_llm_config（可选）」；当前未实现，按可选处理，无改动。
  - **tests/test_glm_service.py**：已存在，mock 时注入 api_key，覆盖非流式/流式/无 key/错误状态及 chat_with_image。符合计划 Step 3。
  - **tests/test_llm_dispatch.py**：已存在，覆盖 chat_for_user 使用解密 key 与缺凭据 400；但创建 User 时未传 `email`，User 模型在 Task 2 后要求 email 必填，导致两例 NOT NULL constraint failed: users.email。
- **改动**：
  - **tests/test_llm_dispatch.py**：两处 `User(...)` 构造增加必填字段 `email`（`u@test.example`、`u2@test.example`），与当前 User 模型一致，未改业务代码。
- **测试**：`pytest tests/test_glm_service.py tests/test_llm_dispatch.py -v` 全部通过（7 passed）。

---

## Task 8：多模态（图片）支持（GLM Vision）（Phase 2）

- **执行日期**：2026-03-07
- **结论**：**已完成，无需修改**
- **检查项**：
  - **app/services/glm.py**：已支持 messages 中 content 为 image url 或 base64。`build_vision_message(prompt, image_url=..., image_base64=..., mime_type=...)` 构造多 part content（text + image_url，image 可为 URL 或 data URI）；`chat_with_image(prompt, api_key, image_url|image_base64, model, base_url)` 封装「文本+图」非流式调用。符合计划 Step 1。
  - **app/utils/image.py**：已存在。`to_data_uri(image_bytes, mime_type)` 将图片转为 base64 data URI；`save_upload_to_user_dir(root, user_id, filename, fileobj)` 将上传存至 `static/uploads/{user_id}/` 并返回 Path。与 GLM 要求一致（可传 URL 或 base64）。符合计划「上传图片转 base64 或存 static/uploads 返回 URL」。
  - **Step 2（测试）**：`tests/test_glm_service.py::test_chat_with_image_builds_multimodal_payload` 已覆盖：mock 带图片请求（image_url），断言 payload 中 messages 含 text + image_url part 且返回成功。
- **改动**：无。实现与计划一致，仅做核对并更新文档。
- **测试**：`pytest tests/test_glm_service.py -v -k image` 通过。

---

## Task 9：聊天会话与消息模型（Phase 3）

- **执行日期**：2026-03-07
- **结论**：**业务实现已完成，仅修正测试以符合当前 User 模型**
- **检查项**：
  - **app/models/chat.py**：已存在。ChatSession（id, user_id, title 可选, created_at）、ChatMessage（id, session_id, role user/assistant, content, created_at），符合计划 Step 1。
  - **app/database.py**：已 import `app.models.chat`，create_all 包含 chat_sessions / chat_messages 表，符合 Step 2。
  - **app/schemas/chat.py**：已存在。ChatRequest（session_id 可选、message）、ChatSessionSummary、ChatMessageItem；计划要求的「ChatResponse 或流式说明」由 Task 10 流式 API 承担，本 Task 仅模型与基础 schema。
  - **tests/test_chat_models.py**：已存在，创建 session 与两条 message、查询列表并断言条数（len(msgs) == 2）；但创建 User 时未传 `email`，导致 NOT NULL constraint failed: users.email。
- **改动**：
  - **tests/test_chat_models.py**：User 构造增加必填字段 `email="chatuser@test.example"`，与当前 User 模型一致，未改业务代码。
- **测试**：`pytest tests/test_chat_models.py -v` 通过。

---

## Task 10：聊天 API（流式 + 历史）（Phase 3）

- **执行日期**：2026-03-07
- **结论**：**已完成，无需修改**
- **检查项**：
  - **app/routers/chat.py**：已实现。POST /api/chat（ChatRequest：session_id 可选、message）；无 session_id 则新建 ChatSession；先写入 user ChatMessage，再调用 `llm.chat_for_user(db, user, messages, stream=True)` 流式获取；StreamingResponse(generator, media_type="text/event-stream")，generator 中 yield `data: {json.dumps({"content": chunk})}\n\n`，流结束后将 assistant 完整回复写入 ChatMessage 并 commit。GET /api/chat/sessions、GET /api/chat/sessions/{session_id}/messages 返回当前用户会话列表与指定会话消息列表（分页可选，当前未加参数）。符合计划 Step 1。
  - **app/main.py**：已 include_router chat_router，无额外 prefix（router 自带 prefix /api/chat）。
  - **tests/test_chat_api.py**：已实现。test_chat_requires_auth 无 token 请求 POST /api/chat 得 401；test_chat_stream_and_history 注册取 token，mock `llm.chat_for_user` 返回固定流（「你」「好」），POST /api/chat 带 token 断言 200、响应含 data: 及预期内容，GET /api/chat/sessions 断言有一条 session，GET /api/chat/sessions/{id}/messages 断言两条消息（user + assistant）。符合计划 Step 2。
- **改动**：无。实现与计划一致，仅做核对并更新文档。
- **测试**：`pytest tests/test_chat_api.py -v` 通过。

---

## Task 11：搜题记录模型与 API（Phase 4）

- **执行日期**：2026-03-07
- **结论**：**已完成，无需修改**
- **检查项**：
  - **app/models/search.py**：已存在。SearchRecord（id, user_id, image_path, question_text 可选, answer_text, created_at），符合计划「image_path 或 url」— 当前用 image_path 存相对路径。
  - **app/schemas/search.py**：已存在。SearchPhotoResponse（record_id, answer）。
  - **app/routers/search.py**：已实现。POST /api/search/photo：multipart 上传图片、可选 Form question_text；校验 content_type 为 image/*、非空、大小 ≤5MB；存 static/uploads/{user_id}/{uuid}.{ext}，to_data_uri 后经 `llm.chat_for_user` 调多模态，写 SearchRecord，返回 record_id + answer。符合计划 Step 1。
  - **app/main.py**：已 include_router search_router。
  - **tests/test_search_api.py**：已实现。test_photo_search_requires_auth 无 token 得 401；test_photo_search_creates_record_and_returns_answer mock `llm.chat_for_user`、上传图片、断言 200、body 含 answer 与 record_id、DB 中有一条 SearchRecord 且 answer_text 与 image_path 正确。符合计划 Step 2。
- **改动**：无。实现与计划一致，仅做核对并更新文档。
- **测试**：`pytest tests/test_search_api.py -v` 通过。

---

## 拍照搜题 prompt 模板：分块输出（思路/步骤/答案）

- **执行日期**：2026-03-07
- **结论**：**按需求修改 prompt 结构约束，不涉及接口或前端**
- **需求**：拍照搜题调用视觉模型时，要求模型按固定小标题分段输出，便于用户区分「思路」「步骤」「答案」。
- **涉及**：
  - **后端**：`app/routers/search.py` 中构造传给 `llm.chat_for_user` 的 prompt 字符串（`prompt_parts`）。
  - **接口**：`POST /api/search/photo` 请求/响应不变；仅 prompt 文案变更。
  - **前端**：无变更；若后端返回的 `answer` 已含 `**思路**`、`**步骤**`、`**答案**` 等 Markdown，现有 search.html 的 Markdown 渲染即可正确展示分段。
- **约定 prompt 模板**：
  - 主句：`你是一名高等数学助教，请根据题目图片分析解题思路并给出详细步骤，最后明确写出答案。请按以下三个小标题分段输出：**思路**、**步骤**、**答案**。`
  - 若用户上传时填写了补充说明（Form 字段 `question_text`），则追加一行：`补充说明：{question_text}`。
- **验收**：修改后再次调用拍照搜题，返回的 `answer` 中应出现上述三个小标题及对应内容（由模型按指令生成，不强制解析校验）。

---

## Task 12：批改记录模型与 API（Phase 5）

- **执行日期**：2026-03-07
- **结论**：**按 2026-03-06 变更说明改为纯计算接口，并更新响应与测试**
- **依据**：实现计划 Task 12 及变更说明（POST /api/homework/grade 为纯计算接口，不再强制写入 HomeworkRecord；长期沉淀通过错题集 source=homework）。
- **检查项**：
  - **app/models/homework.py**：已存在，HomeworkRecord 保留（表可作可选/迁移用），/grade 不再写入。
  - **app/routers/homework.py**：原实现会写入 HomeworkRecord 并返回 record_id；计划要求不再强制写入。
  - **app/schemas/homework.py**：原 HomeworkGradeResponse 含 record_id: int；纯计算下无 record_id，改为可选。
  - **tests/test_homework_api.py**：原测试断言 DB 中有一条 HomeworkRecord；纯计算下应只断言 200 与 results 结构。
- **改动**：
  - **app/routers/homework.py**：移除对 HomeworkRecord 的写入与 import；仅调用 LLM、解析 JSON、返回 HomeworkGradeResponse(record_id=None, results=results)。
  - **app/schemas/homework.py**：HomeworkGradeResponse.record_id 改为 `int | None = None`。
  - **tests/test_homework_api.py**：移除 HomeworkRecord 与 select；test 重命名为 test_homework_grade_returns_structured_results，只断言 200、resp["results"] 与 mock 结果一致、record_id 为 None 或 int。
- **测试**：`pytest tests/test_homework_api.py -v` 通过。

---

## Task 13：错题集模型与 API（Phase 6）

- **执行日期**：2026-03-07
- **结论**：**已完成，无需修改**
- **检查项**：
  - **app/models/wrong_question.py**：已存在。WrongQuestion（id via Base, user_id FK, source 枚举 "search"/"homework", source_id 关联 record id, question_summary, detail_json 可选 Text, created_at via TimestampMixin），符合计划字段要求。
  - **app/schemas/wrong_question.py**：已存在。WrongQuestionBase（source Literal, source_id int, question_summary str, detail_json dict|None）、WrongQuestionCreate、WrongQuestionResponse（含 id）。
  - **app/routers/wrong_questions.py**：已实现。GET /api/wrong-questions 列表（按当前用户过滤）；POST /api/wrong-questions 新增（body 含 source, source_id, question_summary, detail_json 可选）并通过 `_ensure_source_record_belongs_to_user` 校验 source_id 属于当前用户；DELETE /api/wrong-questions/{wrong_id} 删除并校验归属。符合计划 Step 1。
  - **app/main.py**：已 import `wrong_questions` 并 include_router。
  - **tests/test_wrong_questions_api.py**：已实现。test_wrong_questions_requires_auth 无 token 得 401；test_wrong_questions_add_list_delete_for_current_user 注册取 token、创建 SearchRecord 作为 source、POST 错题、GET 列表断言含该条、DELETE 后 GET 列表为空。符合计划 Step 2。
- **改动**：无。实现与计划一致，仅做核对并更新文档。
- **测试**：`pytest tests/test_wrong_questions_api.py -v` 通过（2 passed）。

---

## Task 14：（新版）每日任务模型（Phase 7）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-plans-daily-tasks-design.md` 第 4 节数据模型设计。
- **背景**：
  - 原设计使用 `plans` / `plan_items` 两级结构（多命名计划 + 计划项）；
  - 新设计按 `2026-03-06-plans-daily-tasks-design.md` 改为「按日期的每日任务 `daily_tasks`」，对外不再暴露多计划概念；
  - 旧 `plans` / `plan_items` 保留兼容，新功能基于 `daily_tasks` 实现。
- **改动**：
  - **新建 `app/models/daily_task.py`**：DailyTask 模型，字段包含：
    - `id`（主键，via Base）
    - `user_id`（FK 到 users）
    - `date`（DATE 类型，任务所属日期）
    - `content`（String(500)，任务文本）
    - `done`（Boolean，是否完成）
    - `order_index`（Integer，排序索引，从 1 开始）
    - `created_at`（via TimestampMixin）
    - `updated_at`（DateTime，最近更新时间）
    - 复合索引 `(user_id, date, order_index)`
  - **新建 `app/schemas/daily_task.py`**：
    - `DailyTaskItem`（请求中单条任务：id 可选、content、done、order）
    - `DailyTaskResponse`（响应中单条任务）
    - `DailyTasksSnapshot`（PUT 请求体：tasks 数组）
    - `DailyTasksListResponse`（GET 响应）
  - **修改 `app/database.py`**：新增 `import app.models.daily_task`，确保 create_all 包含 daily_tasks 表。
  - **修改 `app/models/__init__.py`**：导出 DailyTask。
  - **新建 `tests/test_daily_task_models.py`**：
    - `test_create_daily_tasks_and_query_by_date`：为某日创建多条任务，按 order_index 查询并断言顺序正确；
    - `test_update_done_and_order_index`：更新 done 与 order_index，断言状态与顺序一致；
    - `test_daily_tasks_different_dates_isolated`：不同日期任务互相隔离。
- **测试**：`pytest tests/test_daily_task_models.py -v` 通过（3 passed）。
- **文档更新**：
  - `docs/architecture.md` 第 3 节新增「每日任务 (daily_tasks)」模块，标注数据层已完成、API 待 Task 15 实现；
  - `docs/architecture.md` 第 4 节新增 `daily_tasks` 表说明。

---

## Task 15：（新版）每日任务 API 与 AI 生成（Phase 7）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-plans-daily-tasks-design.md` 第 5-7 节 API 设计。
- **改动**：
  - **更新 `app/schemas/daily_task.py`**：新增 AI 生成相关 schema：
    - `PlanGenerateRequest`（goal, start_date, days, include_review, daily_hours, overflow_strategy）
    - `GeneratedTaskItem`（content, suggested_order）
    - `GeneratedDayPlan`（date, tasks）
    - `PlanGeneratePreviewResponse`（preview 数组）
  - **新建 `app/routers/daily_tasks.py`**：
    - `GET /api/daily-tasks?date=YYYY-MM-DD`：获取某日任务列表，按 order_index 升序；无任务返回空数组；日期格式错误返回 400 + INVALID_DATE。
    - `PUT /api/daily-tasks?date=YYYY-MM-DD`：保存整日任务快照：
      - 有 id 的任务：校验归属后更新 content/done/order_index；
      - 无 id 的任务：新建；
      - 不在快照中的原有任务：删除；
      - 返回保存后的完整任务列表。
    - `POST /api/plans/generate-preview`：AI 生成多日计划预览，**不写库**；
      - 调用 LLM 并解析返回的 JSON，构造 `preview` 数组；
      - 前端可据此通过 PUT 接口逐日合并写入。
  - **修改 `app/main.py`**：新增 import 并 include 两个 router（`daily_tasks_router.router` 和 `daily_tasks_router.generate_router`）。
  - **新建 `tests/test_daily_tasks_api.py`**：8 个测试用例：
    - `test_daily_tasks_requires_auth`：无 token 得 401；
    - `test_daily_tasks_invalid_date_format`：非法日期格式得 400；
    - `test_get_daily_tasks_empty`：无任务日期返回空数组；
    - `test_put_daily_tasks_creates_and_returns`：创建新任务并返回；
    - `test_put_daily_tasks_update_and_delete`：更新已有任务、删除缺失任务；
    - `test_put_daily_tasks_invalid_task_id`：不存在的 id 返回 400；
    - `test_generate_preview_requires_auth`：无 token 得 401；
    - `test_generate_preview_returns_preview`：mock LLM 返回预览结构。
- **测试**：`pytest tests/test_daily_tasks_api.py -v` 通过（8 passed）。
- **文档更新**：
  - `docs/architecture.md` 第 3 节「每日任务」模块标注已完成；
  - `docs/architecture.md` 第 5 节新增 `/api/daily-tasks` 与 `/api/plans/generate-preview` 端点说明。

---

## Task 16：（新版）打卡统计 API（Phase 7）

- **执行日期**：2026-03-07
- **结论**：**重构实现**
- **依据**：`docs/plans/2026-03-06-checkins-design.md` 第 5-7 节。
- **背景**：
  - 原设计：用户手动打卡（POST /api/checkins），系统记录 plan_item_id 与 note；
  - 新设计：打卡状态完全由 `daily_tasks` 完成度推导，`checkins` 表作为历史快照，不允许用户手动创建/修改。
- **改动**：
  - **重写 `app/models/checkin.py`**：
    - 移除 `plan_item_id`、`note` 字段；
    - 新增 `checked`（bool）、`total_tasks`（int 可选）、`completed_tasks`（int 可选）、`updated_at`；
    - 语义变更：由「用户手动打卡记录」变为「系统生成的历史快照」。
  - **重写 `app/routers/checkins.py`**：
    - 移除 POST /api/checkins 与 GET /api/checkins（旧版手动打卡接口）；
    - 新增 `GET /api/checkins/stats?month=YYYY-MM`：
      - 返回 `days`：当月每日打卡状态；
      - 返回 `stats`：current_streak, longest_streak, last_7_days_checked, total_checked_days；
      - 今日实时从 `daily_tasks` 计算（任务全完成则 checked=true）；
      - 过去日期从 `checkins` 表读取，缺失则懒计算并持久化（lazy update）；
      - 未来日期始终 checked=false。
  - **更新 `tests/test_checkins_api.py`**：替换为新 API 的基础测试；
  - **新建 `tests/test_checkins_stats_api.py`**：7 个测试用例：
    - `test_checkin_stats_requires_auth`：无 token 得 401；
    - `test_checkin_stats_invalid_month_format`：非法月份格式得 400；
    - `test_checkin_stats_empty_month`：无任务月份全部 unchecked；
    - `test_checkin_stats_with_completed_tasks`：部分日期任务全完成则 checked=true；
    - `test_checkin_stats_lazy_creates_past_snapshots`：过去缺失快照时自动生成并持久化；
    - `test_checkin_stats_current_streak`：连续打卡天数计算；
    - `test_checkin_stats_last_7_days`：最近 7 天打卡天数计算。
- **测试**：`pytest tests/test_checkins_api.py tests/test_checkins_stats_api.py -v` 通过（9 passed）。
- **文档更新**：
  - `docs/architecture.md` 第 3 节「打卡」模块更新为新版描述；
  - `docs/architecture.md` 第 4 节 `checkins` 表字段更新；
  - `docs/architecture.md` 第 5 节打卡接口更新为 `/api/checkins/stats`。

---

## Task 17：学习资料模型与 API（Phase 8）

- **执行日期**：2026-03-07
- **结论**：**已完成，无需修改**
- **检查项**：
  - **app/models/material.py**：已存在。Material 表包含：
    - id（via Base）
    - title（String(255)）
    - description（Text 可选）
    - type（"link" 或 "file"）
    - url（Text 可选，type=link 时使用）
    - file_path（Text 可选，type=file 时使用）
    - source（"user" 或 "admin"）
    - owner_id（FK users.id，可空表示管理员）
    - visibility（"private" 或 "public"，默认 private）
    - created_at（via TimestampMixin）
    符合计划字段要求。
  - **app/routers/materials.py**：已实现。
    - `GET /api/materials`：按 keyword 搜索、分页，仅列出当前用户可见资料（自己的 + visibility=public 的）；
    - `POST /api/materials`：用户创建链接或文件型资料，文件存 `static/uploads/materials/{user_id}/`，source=user。
    符合计划 Step 1。
  - **app/main.py**：已 import `materials_router` 并 include_router。
  - **tests/test_materials_api.py**：已实现 3 个测试用例：
    - `test_materials_requires_auth`：无 token 得 401；
    - `test_materials_create_link_and_file_and_visibility_between_users`：用户 A 创建私有/公开资料，用户 B 只能见 A 的公开资料，B 的私有资料 A 不可见；
    - `test_materials_keyword_filter_and_pagination`：keyword 过滤与分页。
    符合计划 Step 2。
- **改动**：无。实现与计划一致，仅做核对并更新文档。
- **测试**：`pytest tests/test_materials_api.py -v` 通过（3 passed）。

---

## Task 18：收藏夹 API（Phase 8）

- **执行日期**：2026-03-07
- **结论**：**已完成，无需修改**
- **检查项**：
  - **app/models/favorite.py**：已存在。Favorite 表包含：
    - id（via Base）
    - user_id（FK users.id）
    - material_id（FK materials.id）
    - created_at（via TimestampMixin）
    - 唯一约束 `(user_id, material_id)`
    符合计划字段要求。
  - **app/routers/materials.py**：已实现收藏相关端点：
    - `POST /api/materials/favorites`（body: material_id）：将资料加入当前用户收藏，校验资料可见性，返回 material 详情；
    - `GET /api/materials/favorites`：列出当前用户收藏的资料详情；
    - `DELETE /api/materials/favorites/{material_id}`：取消收藏，不存在返回 404。
    符合计划 Step 1。
  - **tests/test_favorites_api.py**：已实现 2 个测试用例：
    - `test_favorites_requires_auth`：无 token 得 401；
    - `test_favorites_add_list_delete_and_user_isolation`：
      - 用户不能收藏不可见的资料（404）；
      - 收藏公开资料成功并返回 material 详情；
      - 收藏列表按用户隔离；
      - 删除收藏后列表不含该条；
      - DB 中 Favorite 记录正确。
    符合计划 Step 2。
- **改动**：无。实现与计划一致，仅做核对并更新文档。
- **测试**：`pytest tests/test_favorites_api.py -v` 通过（2 passed）。

---

## Task 19：管理员学习资料 CRUD（Phase 9）

- **执行日期**：2026-03-07
- **结论**：**已完成，无需修改**
- **检查项**：
  - **app/routers/admin.py**：已存在。实现内容包含：
    - `require_admin` 依赖项：检查 `current_user.is_admin`，非管理员返回 403；
    - `GET /api/admin/materials`：列出 source=admin 的所有资料；
    - `POST /api/admin/materials`：创建管理员资料，source=admin，owner_id=当前管理员 id，visibility 默认 public；
    - `PATCH /api/admin/materials/{material_id}`：更新管理员资料字段；
    - `DELETE /api/admin/materials/{material_id}`：删除管理员资料。
    符合计划 Step 1。
  - **app/main.py**：已 import `admin_router` 并 include_router。
  - **tests/test_admin_materials_api.py**：已实现 2 个测试用例：
    - `test_admin_materials_requires_admin_for_normal_user`：普通用户调 admin 接口得 403；
    - `test_admin_create_public_material_visible_to_normal_user`：管理员创建 public 资料后，普通用户通过 GET /api/materials 可见。
    符合计划 Step 2。
- **改动**：无。实现与计划一致，仅做核对并更新文档。
- **测试**：`pytest tests/test_admin_materials_api.py -v` 通过（2 passed）。

---

## Task 20: 前端入口页与 API 文档说明

- **完成状态**：**已完成，无需修改**。
- **检查内容**：
  - **static/index.html**：已存在且实现完整。包含：
    - 登录/注册/退出按钮及完整认证流程；
    - Token 存储至 localStorage（key: `gaoshu_token`）；
    - 所有 API 请求通过 `buildAuthHeaders()` 带 `Authorization: Bearer <token>`；
    - 导航链接：聊天、计划、打卡、资料、设置；
    - 仪表盘卡片：AI 聊天（快速提问）、今日学习计划（任务列表与进度）、打卡状态（今日/连续/本月统计）；
    - 完整 JavaScript 逻辑实现各功能调用。
    符合计划 Step 1 要求。
  - **static/chat.html**：已存在，提供完整聊天界面。
  - **static/plans.html**：已存在，提供计划页占位与导航说明。
  - **app/main.py**：
    - 第 44 行：`app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")`
    - 第 53 行：`return RedirectResponse(url="/static/index.html")`
    根路径正确重定向至入口页。
  - **docs/architecture.md**：
    - 第 3 节「模块与职责」所有模块已标注「已完成」；
    - 第 4 节「数据表概要」列出所有数据表（users、user_api_credentials、chat_sessions、chat_messages、search_records、wrong_questions、plans、plan_items、daily_tasks、checkins、materials、favorites）；
    - 第 5 节「API 端点索引」列出所有 API 路由（认证、模型设置、聊天、搜题、批改、计划、每日任务、打卡、错题、资料、管理）；
    - 第 7 节「阶段性完成情况总结」涵盖 Task 1–20 全部进度。
    符合计划 Modify 要求。
- **改动**：无。实现与计划一致，仅做核对并更新文档。
- **测试**：前端为静态页面，无需单元测试；后端挂载已在 main.py 验证。

---

## Task 21：README 与运行说明（Phase 10）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：实现计划 Task 21。
- **检查项**：
  - 根目录下原无 `README.md`（仅 `docs/README.md` 为文档索引）；
  - 根目录下原无 `.env.example`。
- **改动**：
  - **新建 `README.md`**：包含项目简介、技术栈、功能模块表、环境变量说明（DATABASE_URL、SECRET_KEY、CREDENTIALS_ENCRYPTION_KEY、GLM_API_KEY 及默认值/用途）、Fernet 密钥生成命令、安装命令（创建虚拟环境 + pip install）、运行命令（uvicorn 开发/生产模式）、访问地址（前端入口、API 文档、ReDoc）、测试命令（pytest）、项目结构树、文档链接、License。
  - **新建 `.env.example`**：列出四个环境变量及中文注释说明，便于开发者复制为 `.env` 并填写。
- **测试**：无需测试；README 与 .env.example 为文档/配置示例文件。
- **文档更新**：
  - `docs/architecture.md` 第 7 节标题改为「截至 Task21」，新增 Task 21 完成记录，移除「后续完善 README」提示。

---

## Task 22：账号信息与用户资料（Phase 11）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-account-center-design.md` 第 2-3 节与实现计划 Task 22。
- **检查项**：
  - 原无 `app/models/user_profile.py`、`app/schemas/account.py`、`app/routers/account.py`；
  - `app/main.py` 未包含 account router。
- **改动**：
  - **新建 `app/models/user_profile.py`**：UserProfile 模型，字段包含：
    - `user_id`（主键，FK 到 users.id）
    - `avatar_url`（String(512)，可空）
    - `gender`（String(16)，可空）
    - `school`（String(128)，可空）
    - `birthday`（Date，可空）
    - `signature`（Text，可空）
    - `created_at`、`updated_at`（DateTime）
  - **新建 `app/schemas/account.py`**：
    - `ProfileResponse`（username、email、avatar_url、gender、school、birthday、signature）
    - `ProfileUpdateRequest`（username 可选、avatar_url、gender、school、birthday、signature 均可选）
  - **新建 `app/routers/account.py`**：
    - `GET /api/account/profile`：返回当前用户账号与资料综合视图；若 user_profiles 不存在，资料字段返回 null；
    - `PUT /api/account/profile`：更新 username（校验格式与唯一性）与资料字段；若 user_profiles 不存在则自动创建；email 只读。
  - **更新 `app/models/__init__.py`**：导出 UserProfile。
  - **更新 `app/database.py`**：新增 `import app.models.user_profile`。
  - **更新 `app/main.py`**：新增 `from app.routers import account as account_router` 并 `include_router(account_router.router)`。
  - **新建 `tests/test_account_api.py`**：7 个测试用例：
    - `test_profile_requires_auth`：无 token 得 401；
    - `test_get_profile_returns_user_info`：返回用户名、邮箱、null 资料字段；
    - `test_update_profile_fields`：更新资料字段并验证持久化；
    - `test_update_username`：更新用户名成功；
    - `test_update_username_taken`：用户名被占用返回 400 + USERNAME_TAKEN；
    - `test_update_invalid_username`：无效用户名格式返回 400 + INVALID_USERNAME；
    - `test_email_is_readonly`：邮箱字段不可修改。
- **测试**：`pytest tests/test_account_api.py -v` 通过（7 passed）。
- **文档更新**：
  - `docs/architecture.md` 第 3 节新增「个人中心 (account)」模块；
  - `docs/architecture.md` 第 4 节新增 `user_profiles` 表；
  - `docs/architecture.md` 第 5 节新增 `/api/account/profile` 端点；
  - `docs/architecture.md` 第 7 节标题改为「截至 Task22」，新增 Task 22 完成记录。

---

## Task 23：我上传的资料视图（Phase 11）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-account-center-design.md` 第 5 节与实现计划 Task 23。
- **检查项**：
  - 原无 `GET /api/account/materials` 端点；
  - `app/routers/account.py` 已存在（Task 22 创建），可直接扩展。
- **改动**：
  - **更新 `app/schemas/account.py`**：新增 `MaterialResponse` schema（id、title、description、type、url、file_path、source、owner_id、visibility），与 `/api/materials` 响应对齐。
  - **更新 `app/routers/account.py`**：
    - 新增 import `Query`、`or_`、`Material`、`MaterialResponse`；
    - 新增 `GET /api/account/materials`：
      - 仅返回 `owner_id == current_user.id` 的资料；
      - 支持 `keyword`（标题/描述模糊搜索）、`page`、`page_size` 查询参数，与 `GET /api/materials` 一致；
      - 按 id 升序排序，返回 MaterialResponse 列表。
  - **新建 `tests/test_account_materials_api.py`**：4 个测试用例：
    - `test_account_materials_requires_auth`：无 token 得 401；
    - `test_account_materials_returns_only_own_materials`：用户 A 创建 2 条资料（私有+公开），用户 B 创建 1 条；A 的 /api/account/materials 只返回 A 的，不含 B 的；反之亦然；
    - `test_account_materials_keyword_filter`：keyword 过滤生效；
    - `test_account_materials_pagination`：分页生效。
- **测试**：`pytest tests/test_account_materials_api.py -v` 通过（4 passed）。
- **文档更新**：
  - `docs/architecture.md` 第 5 节新增 `/api/account/materials` 端点说明；
  - `docs/architecture.md` 第 7 节标题改为「截至 Task23」，新增 Task 23 完成记录。

---

## Task 24：账户安全（修改密码）与前端 account.html（Phase 11）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-account-center-design.md` 第 6 节与实现计划 Task 24。
- **检查项**：
  - 原无 `POST /api/account/password` 端点；
  - 原无 `static/account.html` 页面。
- **改动**：
  - **更新 `app/schemas/account.py`**：新增 `PasswordChangeRequest` schema（old_password、new_password）。
  - **更新 `app/routers/account.py`**：
    - 新增 import `verify_password`、`hash_password` from `app.utils.security`；
    - 新增 `POST /api/account/password`：
      - 校验旧密码 → 错误返回 `400 WRONG_OLD_PASSWORD`；
      - 校验新密码长度 ≥ 8 且同时含字母和数字 → 不满足返回 `400 WEAK_PASSWORD`；
      - 成功更新 `hashed_password`，返回 `{"detail": "密码已更新"}`。
  - **新建 `static/account.html`**：
    - 与 `index.html` 统一深色主题 UI；
    - 左侧菜单：账号信息、模型设置、我上传的资料、账户安全、退出登录；
    - 四个模块面板（profile/llm/materials/security）交互完整，切换菜单显示对应面板；
    - 修改密码表单含前端校验（新密码一致、长度、字母+数字）；
    - 退出登录清除 localStorage token 并跳回首页。
  - **新建 `tests/test_account_password_api.py`**：6 个测试用例：
    - `test_change_password_requires_auth`：无 token 得 401；
    - `test_change_password_wrong_old_password`：旧密码错误 → 400 + WRONG_OLD_PASSWORD；
    - `test_change_password_weak_new_password_too_short`：新密码 < 8 位 → 400 + WEAK_PASSWORD；
    - `test_change_password_weak_no_digits`：新密码无数字 → 400 + WEAK_PASSWORD；
    - `test_change_password_weak_no_letters`：新密码无字母 → 400 + WEAK_PASSWORD；
    - `test_change_password_success_and_login_with_new`：成功修改密码后旧密码登录失败、新密码登录成功。
- **测试**：`pytest tests/test_account_password_api.py -v` 通过（6 passed）。
- **文档更新**：
  - `docs/architecture.md` 第 5 节新增 `POST /api/account/password` 端点说明；
  - `docs/architecture.md` 第 7 节标题改为「截至 Task24」，新增 Task 24 完成记录。

---

## Task 25：聊天会话管理（新建/重命名/删除）（Phase 12）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 6.2 节与实现计划 Task 25。
- **改动**：
  - **更新 `app/schemas/chat.py`**：新增 `ChatSessionCreateRequest`（title 可选）、`ChatSessionRenameRequest`（title 必填，1–200 字符）。
  - **更新 `app/routers/chat.py`**：
    - `POST /api/chat/sessions`：创建新空会话，body 可选 `{"title": "..."}`，返回 ChatSessionSummary；
    - `PUT /api/chat/sessions/{id}`：重命名会话 title，body 含 `{"title": "..."}`；
    - `DELETE /api/chat/sessions/{id}`：删除会话及其所有消息，返回 204；会话归属校验，非本人会话返回 404。
  - **新建 `tests/test_chat_sessions_api.py`**：8 个测试用例：
    - `test_create_session_requires_auth`：未登录 401；
    - `test_create_session_empty_body`：空 body 创建成功；
    - `test_create_session_with_title`：带 title 创建成功；
    - `test_rename_session_success`：重命名成功并验证列表更新；
    - `test_rename_session_not_found`：会话不存在 404；
    - `test_delete_session_success`：删除后会话不在列表中；
    - `test_delete_session_not_found`：会话不存在 404；
    - `test_delete_session_cascades_messages`：删除会话后消息一并删除，GET messages 返回 404。
- **测试**：`pytest tests/test_chat_sessions_api.py -v` 通过（8 passed）。
- **文档更新**：
  - `docs/architecture.md` 第 5 节聊天 API 索引补充 `POST /api/chat/sessions`、`PUT /api/chat/sessions/{id}`、`DELETE /api/chat/sessions/{id}`；
  - `docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 25 标记为已完成。

---

## Task 26：错题集增强（复习状态与备注）（Phase 12）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 9.3 节与实现计划 Task 26。
- **改动**：
  - **更新 `app/models/wrong_question.py`**：新增 `reviewed: bool`（默认 False）、`notes: str | None`。
  - **更新 `app/database.py`**：在 init_db 中增加 wrong_questions 表 `reviewed`、`notes` 列迁移（PRAGMA table_info + ALTER TABLE）。
  - **更新 `app/schemas/wrong_question.py`**：新增 `WrongQuestionUpdate`（reviewed、notes 可选），`WrongQuestionResponse` 增加 reviewed、notes 字段。
  - **更新 `app/routers/wrong_questions.py`**：
    - `PUT /api/wrong-questions/{id}`：更新 reviewed、notes（部分更新，仅更新传入字段）；
    - `GET` 列表与 `POST` 新增返回 reviewed、notes。
  - **新建 `tests/test_wrong_questions_update_api.py`**：6 个测试用例：
    - `test_update_requires_auth`：未登录 401；
    - `test_update_mark_reviewed`：标记已复习成功；
    - `test_update_unmark_reviewed`：取消已复习；
    - `test_update_notes`：更新备注；
    - `test_update_reviewed_and_notes_together`：同时更新 reviewed 与 notes；
    - `test_update_not_found`：错题不存在 404。
- **测试**：`pytest tests/test_wrong_questions_update_api.py tests/test_wrong_questions_api.py -v` 通过（8 passed）。
- **文档更新**：
  - `docs/architecture.md` 第 4 节 wrong_questions 表补充 reviewed、notes 列；第 5 节错题 API 索引补充 `PUT /api/wrong-questions/{id}`；第 7 节补充 Task 26 完成记录；
  - `docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 26 标记为已完成。

---

## Task 27：AI 计划生成预览接口（不落库）（Phase 12）

- **执行日期**：2026-03-07
- **结论**：**已实现，补充测试与文档**
- **依据**：`docs/plans/2026-03-06-plans-daily-tasks-design.md` 第 6 节与实现计划 Task 27。
- **说明**：`POST /api/plans/generate-preview` 已在 Task 15 阶段于 `app/routers/daily_tasks.py` 中实现（generate_router），按 plans-daily-tasks-design 6 节：接收 goal、start_date、days、include_review、daily_hours、overflow_strategy 等参数，调用 LLM 生成多日计划预览，返回 `{ "preview": [{ "date": "YYYY-MM-DD", "tasks": [{ "content": "...", "suggested_order": N }] }] }`，**不写入数据库**。
- **改动**：
  - **更新 `app/schemas/plan.py`**：新增 `PlanPreviewResponse` 别名（re-export `PlanGeneratePreviewResponse` from daily_task）。
  - **新建 `tests/test_plans_generate_preview_api.py`**：2 个测试用例：
    - `test_generate_preview_requires_auth`：未登录 401；
    - `test_generate_preview_returns_correct_format_and_does_not_persist`：mock LLM 返回固定结构，验证响应格式正确且 **数据库无新增 DailyTask 记录**。
- **测试**：`pytest tests/test_plans_generate_preview_api.py -v` 通过（2 passed）。
- **文档更新**：
  - `docs/architecture.md` 第 7 节补充 Task 27 完成记录；
  - `docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 27 标记为已完成。

---

## Task 28：学习资料单条操作（详情/更新/删除）（Phase 12）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 13.4 节与实现计划 Task 28。
- **改动**：
  - **更新 `app/routers/materials.py`**：
    - 新增 `GET /api/materials/{id}`：返回单条资料详情，可见性校验（owner 或 visibility=public），否则 404；
    - 新增 `PATCH /api/materials/{id}`：更新 title、description、visibility、url（link 类型），仅 owner 可操作，非 owner 返回 403；
    - 新增 `DELETE /api/materials/{id}`：删除资料，仅 owner 或 admin 可操作，非 owner 且非 admin 返回 403；
    - 新增 MaterialPatch schema（title、description、visibility、url 可选）。
  - **新建 `tests/test_materials_detail_api.py`**：10 个测试用例：
    - `test_get_material_detail_requires_auth`：未登录 401；
    - `test_get_material_detail_own_visible`：自己的资料可见；
    - `test_get_material_detail_public_visible_to_other_user`：公开资料他人可见；
    - `test_get_material_detail_private_not_visible_to_other`：私有资料他人 404；
    - `test_get_material_not_found`：资料不存在 404；
    - `test_patch_material_owner_success`：owner 更新成功；
    - `test_patch_material_non_owner_forbidden`：非 owner 更新 403；
    - `test_delete_material_owner_success`：owner 删除成功，删除后 404；
    - `test_delete_material_admin_can_delete_any`：admin 可删除任意资料；
    - `test_delete_material_non_owner_non_admin_forbidden`：非 owner 非 admin 删除 403。
- **测试**：`pytest tests/test_materials_detail_api.py tests/test_materials_api.py -v` 通过（13 passed）。
- **文档更新**：
  - `docs/architecture.md` 第 5 节资料 API 索引补充 `GET /api/materials/{id}`、`PATCH /api/materials/{id}`、`DELETE /api/materials/{id}`；第 7 节补充 Task 28 完成记录；
  - `docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 28 标记为已完成。

---

## Task 29：登录页 login.html（Phase 13）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 5.1 节与实现计划 Task 29。
- **改动**：
  - **新建 `static/login.html`**：
    - 入口与结构：独立页面，单列布局，标题「登录高数学习平台」，下方登录表单；
    - 表单字段：账号输入框（用户名或邮箱）、密码输入框、「在本机记住登录状态」复选框、提交按钮「登录」；
    - 记住登录：选中时 JWT 存 `localStorage`，未选中存 `sessionStorage`；
    - 登录成功跳转：若 URL 含 `?next=` 参数则跳回来源页，否则跳转首页 `/static/index.html`；
    - 错误提示：账号/密码错误显示「账号或密码错误，请重试」；网络/服务器异常显示「登录服务暂时不可用，请稍后重试」；
    - 表单校验：账号、密码非空；
    - 辅助链接：「没有账号？去注册」跳转 `register.html` 并保留 `next` 参数；
    - 样式：与 index.html/account.html 统一的深色主题。
- **测试**：需手动测试登录成功/失败、记住状态生效、跳转规则。
- **文档更新**：
  - `docs/architecture.md` 第 7 节补充 Task 29 完成记录；
  - `docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 29 标记为已完成。

---

## Task 30：注册页 register.html（Phase 13）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 5.2 节、`docs/plans/2026-03-06-register-design.md` 与实现计划 Task 30。
- **改动**：
  - **新建 `static/register.html`**：
    - 入口与结构：独立页面，单列布局，标题「注册新账号」，下方注册表单；
    - 表单字段：用户名（2–32 字符，中文/英文/数字/下划线）、邮箱、密码（≥8 位，含字母和数字）、确认密码、「在本机记住登录状态」复选框、提交按钮「注册并登录」；
    - 前端校验：用户名非空、长度、字符集；邮箱非空、格式；密码非空、长度、字母+数字；确认密码一致；
    - 后端错误映射：EMAIL_ALREADY_REGISTERED →「该邮箱已注册，请直接登录」；USERNAME_TAKEN →「该用户名已被占用，请换一个」；INVALID_EMAIL_FORMAT、WEAK_PASSWORD、INVALID_USERNAME 等；
    - 注册成功：API 返回 token，按记住勾选存 localStorage 或 sessionStorage，按 `?next=` 跳回来源页或首页；
    - 辅助链接：「已有账号？去登录」跳转 `login.html` 并保留 next 参数；
    - 样式：与 login.html 统一的深色主题。
- **测试**：需手动测试表单校验、注册成功跳转、错误提示。
- **文档更新**：
  - `docs/architecture.md` 第 7 节补充 Task 30 完成记录；
  - `docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 30 标记为已完成。

---

## Task 31：打卡页 checkins.html（Phase 14）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 2.5 节与 `docs/plans/2026-03-06-checkins-design.md`。
- **改动**：
  - **新建 `static/checkins.html`**：
    - 布局：顶部统一导航 + 主体区域（统计区 + 月历）；
    - 统计区：4 项（当前连续打卡天数、历史最长连续天数、最近 7 天打卡天数、累计打卡总天数）；
    - 月历视图：大号月历，每格显示日期与打卡状态（已打卡：绿色高亮 + ✓；未打卡：中性；今日：蓝色边框）；
    - 月份切换：上月 / 下月按钮；
    - 数据来源：`GET /api/checkins/stats?month=YYYY-MM`；
    - 点击日期：高亮选中（无编辑操作）；
    - 未登录：提示「请先登录后查看打卡记录」并显示登录入口。
- **测试**：需手动测试月历展示、统计正确、月份切换、未登录跳转。
- **文档更新**：
  - `docs/architecture.md` 第 7 节补充 Task 31 完成记录；
  - `docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 31 标记为已完成。

---

## Task 32：拍照搜题页 search.html（Phase 14）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 第 7 节。
- **改动**：
  - **新建 `static/search.html`**：
    - 布局：左侧主列（上传区 + 解析结果），右侧窄列（最近 5 次历史）；
    - 上传区：单张图片，拖拽或点击，image/*，≤10MB；可选文字说明输入框；「开始解析」按钮；
    - 解析结果：上图下解答；AI 解析支持 Markdown 与 LaTeX（marked + KaTeX CDN）；
    - 历史：localStorage 最多 5 条，图片压缩后缓存；点击恢复显示；
    - 「加入错题集」：调用 `POST /api/wrong-questions`，source=search、source_id=record_id。
- **测试**：需手动测试上传图片、解析结果、历史记录、加入错题集。
- **文档更新**：
  - `docs/architecture.md` 第 7 节补充 Task 32 完成记录；
  - `docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 32 标记为已完成。

---

## Task 33：批改作业页 homework.html（Phase 14）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 第 8 节。
- **改动**：
  - **新建 `static/homework.html`**：
    - 最多 5 张图片上传（拖拽或点击），image/*，单张≤10MB；缩略图预览与移除；
    - 可选整体说明（≤1000 字）；
    - 「开始批改」调用 `POST /api/homework/grade/images`（multipart：files + instruction）；
    - 结果区：概要（本次共批改 N 题、批改时间、提示文案）+ 按题列表（第 N 题、对错标签、评语、每题「加入错题集」）；
    - 加入错题集：source=homework、source_id=0、question_summary 为题号+评语摘要。
  - **后端**：
    - `app/routers/homework.py` 新增 `POST /api/homework/grade/images`（multipart：files 最多 5 张 + instruction，视觉批改，返回 results，不落库）；
    - `app/routers/wrong_questions.py`：source=homework 且 source_id=0 时跳过 HomeworkRecord 校验，支持从批改页加入错题。
  - **测试**：`tests/test_homework_api.py` 新增 `test_homework_grade_images_returns_structured_results`。
- **测试**：需手动测试多图上传、批改结果展示、每题加入错题集。
- **文档更新**：
  - `docs/architecture.md` 第 5 节批改 API、第 7 节 Task 33 完成记录；
  - `docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 33 标记为已完成。

---

## Task 34：错题集页 wrong-questions.html（Phase 14）

- **执行日期**：2026-03-07
- **结论**：**新建实现**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 第 9 节。
- **改动**：
  - **新建 `static/wrong-questions.html`**：
    - 单列列表 + 行内展开详情；传统分页 20 条/页；
    - 复习状态小圆点（灰色未复习、绿色已复习）；
    - 列表行：题目摘要 + 创建时间；点击展开详情；
    - 详情：题目完整内容、AI 解析/评语全文、原图预览（source=search 时）、用户备注（可编辑保存）、「标记为已复习/取消已复习」「删除」；
    - 删除前二次确认。
  - **后端扩展**：`WrongQuestionResponse` 新增 `created_at`、`image_path`、`answer_text`；`GET /api/wrong-questions` 按 `created_at` 倒序，source=search 时关联 SearchRecord 填充 image_path 与 answer_text。
- **测试**：需手动测试列表展示、展开详情、标记复习、保存备注、删除。
- **文档更新**：
  - `docs/architecture.md` 第 7 节补充 Task 34 完成记录；
  - `docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 34 标记为已完成。

---

## 2026-03-07：登录/注册 Token 存储统一与 checkins 表迁移

- **执行日期**：2026-03-07
- **结论**：**修复登录/注册后首页仍显示未登录；修复 GET /api/checkins/stats 报错 no such column: checkins.checked**
- **问题与原因**：
  1. **Token 存储 key 不一致**：`login.html`、`register.html` 将 token 写入 `localStorage['token']` / `sessionStorage['token']`，而 `index.html`、`checkins.html`、`search.html`、`chat.html`、`plans.html` 等从 `gaoshu_token` / `gaoshu_session_token` 读取，导致登录/注册成功后跳转首页仍为未登录状态。
  2. **checkins 表缺列**：旧库中 `checkins` 表为早期结构，缺少 Task 16  redesign 后的 `checked`、`total_tasks`、`completed_tasks`、`updated_at` 列，调用 `GET /api/checkins/stats` 时触发 `OperationalError: no such column: checkins.checked`。
- **改动**：
  1. **static/login.html**：登录成功后将 token 按「记住登录」写入 `gaoshu_token`（localStorage）或 `gaoshu_session_token`（sessionStorage），并清除另一侧 key，与全站读取逻辑一致。
  2. **static/register.html**：注册成功即登录，同上写入 `gaoshu_token` / `gaoshu_session_token`。
  3. **static/account.html**：`getToken()` 增加 `sessionStorage.getItem('gaoshu_session_token')` 回退，支持未勾选「记住登录」时个人中心仍可识别登录状态；退出登录时同时清除 `gaoshu_token` 与 `gaoshu_session_token`。
  4. **app/database.py**：在 `init_db()` 中增加对已有 `checkins` 表的轻量迁移：若存在该表且缺少 `checked`、`total_tasks`、`completed_tasks`、`updated_at` 列，则依次 `ALTER TABLE checkins ADD COLUMN ...`；迁移置于独立 try/except，表不存在或执行失败时静默跳过（新库由 create_all 建表）。
- **测试**：手动验证登录/注册后跳转首页显示已登录；访问打卡页或首页打卡卡片不再出现 500，月历与统计正常。
- **文档更新**：本变更记录写入 `docs/changes.md`。

---

## Task 35：学习资料页 materials.html（Phase 14）

- **执行日期**：2026-03-07
- **结论**：**已完成**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 第 10 节、`docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 35。
- **改动**：
  - **static/materials.html**：新建学习资料页。布局：左侧过滤栏（类型 link/file、可见性 private/public）+ 右侧主内容（搜索框、上传按钮、资料列表）；搜索支持 Enter 或点击搜索按钮；上传表单弹窗含标题、描述（≤1000 字）、类型（链接/文件）、可见性；链接模式需 URL（http/https 校验）；文件模式单文件上传（pdf/docx/pptx/txt/jpg/jpeg/png，≤20MB）；列表展示标题、描述摘要、类型与可见性标签，链接型可「打开链接」、文件型可「下载」。
  - **app/routers/materials.py**：`GET /api/materials` 新增可选 `type`、`visibility` 查询参数用于筛选。
- **测试**：需手动测试搜索、过滤、上传链接/文件、列表展示。
- **文档更新**：`docs/architecture.md` 第 7 节补充 Task 35 完成记录；API 索引补充 type/visibility 参数说明。

---

## Task 36：收藏页 favorites.html（Phase 14）

- **执行日期**：2026-03-07
- **结论**：**已完成**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 第 11 节、`docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 36。
- **改动**：
  - **static/favorites.html**：新建收藏页。布局与资料页同构（顶部统一导航 + 左侧过滤栏 + 右侧搜索与列表）；数据源为 `GET /api/materials/favorites`；搜索与过滤在前端对收藏集合生效（关键字匹配标题/描述，类型、可见性单选）；列表展示标题、描述摘要、类型与可见性标签；每条提供「打开链接」/「下载」及「取消收藏」按钮；取消收藏调用 `DELETE /api/materials/favorites/{material_id}`，成功后从列表移除。
- **测试**：需手动测试收藏列表展示、搜索过滤、取消收藏。
- **文档更新**：`docs/architecture.md` 第 7 节补充 Task 36 完成记录。

---

## Task 37：资料详情页 material-detail.html（Phase 14）

- **执行日期**：2026-03-07
- **结论**：**已完成**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 第 13 节、`docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 37。
- **改动**：
  - **static/material-detail.html**：新建资料详情页。URL 格式 `?id=<material_id>`；顶部统一导航 +「返回」按钮；核心信息区：标题、描述、类型、可见性、来源；「打开链接」（链接型）或「下载文件」（文件型）按钮；收藏/取消收藏控件（星标状态切换，调用 POST/DELETE /api/materials/favorites）；若 owner_id === 当前用户则显示「编辑资料」入口，弹窗可编辑标题、描述、链接 URL（仅链接型）、可见性，PATCH 保存。
  - **static/materials.html**：列表项新增「查看详情」链接，跳转 `material-detail.html?id=X`。
  - **static/favorites.html**：列表项新增「查看详情」链接。
  - **static/account.html**：我上传的资料列表项改为可点击链接，跳转详情页。
- **测试**：需手动测试详情展示、打开/下载、收藏操作、编辑（owner）。
- **文档更新**：`docs/architecture.md` 第 7 节补充 Task 37 完成记录。

---

## Task 38：首页 index.html 重写（Phase 15）

- **执行日期**：2026-03-07
- **结论**：**已完成**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 第 2 节、`docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 38。
- **改动**：
  - **static/index.html**：按 frontend-ia-design 第 2 节全面对齐。布局：左侧 2/3 聊天卡片 + 右侧 1/3 计划与打卡卡片；窄屏单列。聊天卡片：流式 SSE、Enter 发送 / Shift+Enter 换行、2000 字上限、未登录时禁用发送并提示「请先登录」；登录链接带 `next` 参数；修复 SSE 内容累积逻辑（`content`/`delta` 追加而非覆盖）。计划卡片：`GET /api/daily-tasks?date=today`，展示今日任务与完成状态，loading 与重试。打卡卡片：`GET /api/checkins/stats`，今日状态、连续天数、迷你月历。底部功能入口卡片：拍照搜题、批改作业、错题集、学习资料、收藏夹、聊天页面。
  - **app/routers/chat.py**：首条 SSE 事件增加 `session_id` 字段，便于前端关联会话。
- **测试**：需手动测试各卡片数据加载、聊天流式响应、导航链接。
- **文档更新**：`docs/architecture.md` 第 7 节补充 Task 38 完成记录。

---

## Task 39：聊天页 chat.html 增强（Phase 15）

- **执行日期**：2026-03-07
- **结论**：**已完成**
- **依据**：`docs/plans/2026-03-06-frontend-ia-design.md` 第 6 节、`docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 39。
- **改动**：
  - **static/chat.html**：引入 marked.js 与 KaTeX（含 auto-render）；消息内容使用 Markdown 渲染（marked.parse）与 LaTeX 渲染（renderMathInElement，支持 $...$ 与 $$...$$）；长内容（>500 字）折叠，提供「展开全部」/「收起」；按日期插入分隔条（今天、昨天、具体日期）；AI 消息提供「复制」按钮；修复 SSE 流式内容累积逻辑（content/delta 追加而非覆盖）。
- **测试**：需手动测试会话 CRUD、消息 Markdown/LaTeX 渲染、折叠展开。
- **文档更新**：`docs/architecture.md` 第 7 节补充 Task 39 完成记录。

---

## Task 40：计划页 plans.html AI 生成增强（Phase 15）

- **执行日期**：2026-03-07
- **结论**：**已完成**
- **依据**：`docs/plans/2026-03-06-plans-daily-tasks-design.md` 第 6–7 节、`docs/plans/2025-03-06-gaoshu-agent-implementation.md` Task 40。
- **改动**：
  - **static/plans.html**：AI 生成对话框增强。预览阶段支持行级编辑：每行任务可编辑内容（input）、删除任务（× 按钮）、每日可「+ 添加任务」；合并方式选择（M1 覆盖已有任务、M2 仅填充没有任务的日期、M3 在原有任务后追加）；应用计划时按合并策略逐日调用 `PUT /api/daily-tasks` 写入，校验响应并显示错误；应用时禁用按钮防止重复提交。
- **测试**：需手动测试 AI 生成预览、编辑、合并写入。
- **文档更新**：`docs/architecture.md` 第 7 节补充 Task 40 完成记录。

---

## 模型设置模块修复与简化（2026-03-07）

- **执行日期**：2026-03-07
- **结论**：**问题已修复，结构已简化并写入文档**
- **依据**：用户反馈「保存时右下角报错」及「模型配置简化为每 Tab 三个输入框、去掉 provider 与默认选项」；设计参考 `docs/plans/2026-03-06-account-center-design.md` 第 4 节。

### 修复过程

1. **CREDENTIALS_ENCRYPTION_KEY 报错**
   - **现象**：保存模型 API Key 时右下角提示「Server missing CREDENTIALS_ENCRYPTION_KEY」。
   - **原因**：服务端加密用户 API Key 需读取环境变量 `CREDENTIALS_ENCRYPTION_KEY`，未配置时 `app/routers/settings.py` 返回 500。
   - **改动**：
     - `app/routers/settings.py`：未配置时改为返回中文说明，并提示在项目根目录创建 `.env`、设置 `CREDENTIALS_ENCRYPTION_KEY`，以及用 `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` 生成密钥。
     - `.env.example`：补充「必填，否则保存模型 API Key 会报错」及「也可用任意长字符串，程序会做派生」。
   - **使用**：在项目根目录创建 `.env`，将 `CREDENTIALS_ENCRYPTION_KEY=` 赋值为上述命令生成的密钥或任意长字符串，重启 uvicorn 后保存即可生效。

2. **模型配置前端简化**
   - **需求**：不需要 provider 与默认选项，每个 Tab 仅三个待填字段 + 保存按钮。
   - **改动**：
     - `static/account.html` 模型设置面板：移除「默认 Provider」下拉与多 provider 列表；每个 Tab（文本模型、视觉模型、通用模型）仅保留三个表单项：**Base URL（可选）**、**API Key**、**模型名称（必填）** + 一个「保存」按钮。
     - 前端固定使用 provider `glm`；保存时除写入 credentials/config 外，自动调用 `PUT /api/settings/llm/default` 将当前能力类型的默认 provider 设为 `glm`。
     - 加载时从 `GET /api/settings/llm` 的 `text`/`vision`/`general` 中取 `providers` 里 `provider === 'glm'` 的项，回填 Base URL、模型名称；API Key 不回显，占位为「输入以更新（留空保存则清除）」或「必填（三 Tab 共用同一 Key）」。

3. **保存失败 bug 修复**
   - **现象**：保存失败时仅显示「保存失败」，无具体原因。
   - **改动**：
     - 对所有相关请求（PUT credentials、DELETE credentials、PUT config）均 `await res.json().catch(() => ({}))`，用统一 `errMsg(data)` 解析 `detail`（字符串或 422 校验数组），并 `showToast(errMsg(data) || '...', 'error')`。
     - 任一步失败即 `return`，不再继续后续请求，避免部分成功却提示不清。
     - 保存流程：先处理 API Key（有则 PUT credentials，需清除则 DELETE）；再 PUT config（capability_type、provider、base_url、model_name）；最后 PUT default 将当前 Tab 对应能力设为 `glm`。

### 修改后结构摘要

- **后端**：保持现有能力类型与接口不变。`GET /api/settings/llm` 仍返回 `{ text, vision, general }`，每项含 `default_provider` 与 `providers`（含 has_key、base_url、model_name）；`PUT /api/settings/llm/default` 请求体为 `{ text?, vision?, general? }`；`PUT /api/settings/llm/config` 请求体为 `{ capability_type, provider, base_url?, model_name }`；PUT/DELETE credentials 语义不变。users 表含 `default_provider_text`、`default_provider_vision`、`default_provider_general`；`user_llm_config` 表存 (user_id, provider, capability_type, base_url, model_name)；API Key 仍仅按 (user, provider) 存于 `user_api_credentials`。
- **前端**：个人中心「模型设置」为三 Tab（文本 / 视觉 / 通用），每 Tab 仅三个输入框 + 保存；无 provider 选择与默认下拉；保存时自动设当前能力默认 provider 为 glm，错误时展示后端返回的详细原因。
- **配置**：运行前需在 `.env` 中配置 `CREDENTIALS_ENCRYPTION_KEY`，否则保存 API Key 会报错并提示配置方法。

### 文档更新

- `docs/architecture.md`：第 4 节数据表补充 `user_llm_config` 与 users 三字段；第 5 节模型设置 API 补充 `PUT /api/settings/llm/config` 与 GET 响应结构；第 6 节注明 CREDENTIALS_ENCRYPTION_KEY 必填及错误提示；第 7 节补充本修复与简化记录。

---

## 拍照搜题视觉请求超时修复（2026-03-07）

- **执行日期**：2026-03-07
- **结论**：**已修复，超时设为 300 秒并写入文档**
- **依据**：用户反馈更换视觉模型后拍照搜题显示解析失败；终端报错 `httpx.ReadTimeout`，请求智谱视觉 API 时在默认 60 秒内未收到完整响应。

### 修复过程

1. **原因**：视觉/多模态请求（上传 base64 图片 + 模型推理）耗时长，原 `app/services/glm.py` 中 `httpx.AsyncClient(timeout=60.0)` 读超时过短，易在更换为视觉模型（如 glm-4v-flash）后触发 ReadTimeout，接口返回 500。
2. **改动**：
   - **app/services/glm.py**：新增常量 `HTTP_READ_TIMEOUT = 300.0`（5 分钟）；`chat()` 与 `chat_stream()` 中创建 `httpx.AsyncClient` 时均使用 `timeout=HTTP_READ_TIMEOUT`，保证所有调用智谱的请求（含拍照搜题、批改作业图片）读超时为 5 分钟。
   - **app/routers/search.py**：在调用 `llm.chat_for_user` 时用 `try/except` 捕获 `httpx.ReadTimeout`；捕获后抛出 `HTTPException(status_code=504, detail="请求视觉模型超时，请稍后重试或换用更小图片")`，便于前端展示明确超时提示。
3. **验收**：修改后拍照搜题在视觉模型响应较慢时不再因 60 秒超时失败；若仍超时则返回 504 及上述文案。

### 修改后结构摘要

- **GLM 服务**：`app/services/glm.py` 中 `HTTP_READ_TIMEOUT = 300.0`，`chat()`、`chat_stream()` 统一使用该超时。
- **拍照搜题**：`app/routers/search.py` 在调用视觉能力前无变更；调用后对 `httpx.ReadTimeout` 做捕获并返回 504，接口入参、响应结构、SearchRecord 写入不变。

### 文档更新

- `docs/architecture.md` 第 7 节补充本修复记录（超时 300s、504 返回）。