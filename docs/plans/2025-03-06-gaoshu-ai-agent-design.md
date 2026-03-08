# 高等数学学习 AI Agent 网站 — 设计说明

> 设计日期：2025-03-06  
> 方案：FastAPI 后端 + 前端 (HTML/JS 或轻量框架) + SQLite

## 1. 目标与范围

- **目标**：为「自己 + 身边朋友」提供高等数学学习辅助，包含 AI 答疑、拍照解题、批改作业、计划与打卡、错题与收藏、学习资料浏览与收藏、账号与数据持久化。
- **范围**：小范围使用；AI 使用已有 GLM API；先不做公网大规模部署与复杂运维。

## 2. 功能需求摘要

| 功能 | 说明 |
|------|------|
| 实时 AI 聊天 | 与 AI 对话解答高数疑问，支持流式输出。 |
| 拍照搜题 | 上传题目图片，AI 看图解题；架构预留后续扩展「题库 + 搜题」。 |
| 批改作业 | 用户上传作业（图/文），AI 对每道题给对/错与评语或解析。 |
| 学习计划与打卡 | 支持用户自写计划 + 简单打卡；支持 AI 生成计划并按计划项打卡。 |
| 错题集 | 在拍照搜题、批改作业结果处，用户可手动将题目加入错题集。 |
| 收藏夹 | 在「学习资料」页面浏览时，用户可将资料加入收藏夹。 |
| 学习资料 | 独立页面：搜索、浏览、收藏；来源 = 用户上传（可私有/公开）+ 管理员录入的公共资料。 |
| 登录注册 | 用户注册、登录，会话保持。 |
| 数据持久化 | 用户、对话、作业、计划、打卡、错题、收藏、学习资料等落库。 |

## 3. 技术选型

- **后端**：FastAPI（异步、流式响应、OpenAPI）
- **前端**：HTML/CSS/JavaScript，可按需引入 Alpine.js 或 Vue 等轻量框架
- **数据库**：SQLite（初期），表结构设计便于后续迁移至 PostgreSQL
- **AI**：多模型（GLM + 可扩展其他厂商），统一封装调用；**模型选择粒度为用户级默认模型**
- **部署**：单机运行，小范围访问

## 4. 数据模型概要

- **用户**：id, 用户名, 邮箱（唯一主标识）, 密码哈希, 创建时间等
- **用户模型设置**：用户默认 provider（如 `glm` / `openai` / ...）
- **用户 API 凭据**：用户为各 provider 提供自己的 API Key，服务端**加密后**存储（不以明文落库）
- **会话/聊天**：用户维度，多轮对话记录（可存为会话 + 消息两条表或 JSON）
- **拍照搜题/批改**：记录每次请求（图片/文本、AI 结果、时间），与用户关联
- **错题集**：用户 + 题目内容/图片引用 + 来源（搜题/批改）+ 时间
- **学习计划**：用户 + 计划内容、是否 AI 生成、创建/更新时间
- **计划项**：计划 id + 条目内容、是否完成、完成时间
- **打卡**：用户 + 日期 + 关联计划项（可选）+ 备注
- **学习资料**：标题、描述、类型（链接/文件等）、来源（用户上传/管理员）、可见性、上传者/创建时间
- **收藏夹**：用户 + 学习资料 id + 时间

（具体字段与索引在实现时在 `architecture.md` 或迁移脚本中细化。）

## 5. API 概要

- **认证**：`POST /api/auth/register`, `POST /api/auth/login`；登录后 Cookie/Session 或 JWT
- **模型设置**：\n+  - `GET /api/settings/llm`（返回默认 provider、各 provider 是否已配置 key）\n+  - `PUT /api/settings/llm/default`（设置默认 provider）\n+  - `PUT /api/settings/llm/credentials`（保存 provider 的 API Key，服务端加密落库）\n+  - `DELETE /api/settings/llm/credentials/{provider}`（删除某 provider 的 key）
- **聊天**：`POST /api/chat`（支持流式），可选 `GET /api/chat/history`
- **拍照搜题**：`POST /api/search/photo`（multipart 图片 + 可选文案）
- **批改作业**：`POST /api/homework/grade`（multipart 或 JSON，图/文）
- **计划**：`GET/POST/PATCH /api/plans`，`GET/POST/PATCH /api/plans/{id}/items`，`POST /api/plans/generate`（AI 生成）
- **打卡**：`GET/POST /api/checkins`（按日、可关联计划项）
- **错题集**：`GET/POST/DELETE /api/wrong-questions`
- **学习资料**：`GET /api/materials`（搜索、分页），`POST /api/materials`（上传/创建），`GET/POST/DELETE /api/materials/favorites`
- **管理**：管理员录入/编辑/删除学习资料（如 `POST/PATCH/DELETE /api/admin/materials`）

（具体请求/响应体在实现时在 `architecture.md` 中补充。）

## 6. 错误处理与安全

- 统一错误响应格式（如 `{ "detail": "...", "code": "..." }`）
- 未登录接口返回 401；无权限（如管理接口）返回 403
- 上传文件类型与大小限制；存储路径与访问方式统一
- 密码仅存哈希；敏感配置（如加密密钥）环境变量
- 用户提供的各厂商 **API Key 仅以密文存储**；接口不返回明文 key（仅返回 `has_key: true/false`）

## 7. 多模型与凭据（设计约束）

- **选择粒度**：用户级默认模型（provider）。所有 AI 能力（聊天/搜题/批改/计划生成）默认使用该 provider。
- **凭据来源**：用户为自己使用的 provider 提供 API Key；服务端用 `CREDENTIALS_ENCRYPTION_KEY` 加密后存入数据库。
- **缺失凭据**：当用户未配置默认 provider 的 API Key 时，AI 相关接口返回 400 并提示先在“模型设置”页配置。

## 8. 扩展预留

- 拍照搜题：当前「图片 → AI 解题」；后续可增加 OCR + 题库检索，接口与前端入口可复用
- 数据库：SQLite → PostgreSQL 仅换连接与部分 SQL，表结构保持一致

---

*实现进度与变更记录见 `docs/architecture.md`。*
