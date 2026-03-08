# 手动测试指南

本文档提供 Task 1-20 所有已实现功能的手动测试步骤。

## 前置准备

### 1. 启动服务器

```bash
cd d:\Study\VSC_ipynb\studyPlatV2
.venv\Scripts\activate
uvicorn app.main:app --reload --port 8001
```

### 2. 测试工具

可选择以下任一方式：
- **浏览器**：访问 `http://localhost:8000/docs` 使用 Swagger UI
- **curl / httpie**：命令行测试
- **Postman / Insomnia**：GUI 工具
- **前端页面**：访问 `http://localhost:8000` 使用实际前端

### 3. 环境变量（.env 文件）

确保项目根目录有 `.env` 文件：

```
DATABASE_URL=sqlite+aiosqlite:///./study.db
SECRET_KEY=your-secret-key-for-jwt
CREDENTIALS_ENCRYPTION_KEY=your-32-byte-encryption-key-here
GLM_API_KEY=your-glm-api-key  # 可选，用于测试 LLM 功能
```

---

## Phase 1-2: 认证与用户管理 (Task 1-5)

### 测试 1.1: 服务器启动与根路由

| 步骤 | 操作 | 预期结果 |
|------|------|----------|
| 1 | 访问 `http://localhost:8000` | 重定向到前端页面 `/static/index.html` |
| 2 | 访问 `http://localhost:8000/docs` | 显示 Swagger API 文档 |

### 测试 1.2: 用户注册

**API**: `POST /api/auth/register`

**请求体**:
```json
{
  "username": "testuser",
  "email": "testuser@example.com",
  "password": "Test123456"
}
```

| 测试场景 | 请求内容 | 预期状态码 | 预期结果 |
|----------|----------|------------|----------|
| 正常注册 | 如上 | 200 | 返回 `access_token` |
| 用户名太短 | username: "a" | 400 | `detail` 包含用户名格式错误 |
| 邮箱格式错误 | email: "invalid" | 400 | `detail` 包含邮箱格式错误 |
| 密码太简单 | password: "123" | 400 | `detail` 包含密码要求 |
| 重复邮箱 | 同一邮箱再次注册 | 400 | `detail` 提示邮箱已存在 |
| 重复用户名 | 同一用户名再次注册 | 400 | `detail` 提示用户名已存在 |

**保存返回的 `access_token` 用于后续测试！**

### 测试 1.3: 用户登录

**API**: `POST /api/auth/login`

**请求体（邮箱登录）**:
```json
{
  "identifier": "testuser@example.com",
  "password": "Test123456"
}
```

**请求体（用户名登录）**:
```json
{
  "identifier": "testuser",
  "password": "Test123456"
}
```

| 测试场景 | 请求内容 | 预期状态码 | 预期结果 |
|----------|----------|------------|----------|
| 邮箱登录 | identifier: 邮箱 | 200 | 返回 `access_token` |
| 用户名登录 | identifier: 用户名 | 200 | 返回 `access_token` |
| 密码错误 | password: "wrong" | 401 | `detail` 提示认证失败 |
| 用户不存在 | identifier: "nouser" | 401 | `detail` 提示认证失败 |

### 测试 1.4: 获取当前用户

**API**: `GET /api/auth/me`

**请求头**: `Authorization: Bearer <access_token>`

| 测试场景 | 请求头 | 预期状态码 | 预期结果 |
|----------|--------|------------|----------|
| 有效 token | Bearer xxx | 200 | 返回 `id`, `username`, `email`, `is_admin` |
| 无 token | 无 | 401 | 未认证 |
| 无效 token | Bearer invalid | 401 | token 无效 |

### 测试 1.5: 登出

**API**: `POST /api/auth/logout`

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 调用登出 | 200 | 返回成功，前端应清除 token |

---

## Phase 3-4: LLM 设置与聊天 (Task 6-10)

### 测试 2.1: 获取 LLM 设置

**API**: `GET /api/settings/llm`

**请求头**: `Authorization: Bearer <access_token>`

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 首次获取 | 200 | `default_provider: null`, `providers: [{name: "glm", has_key: false}]` |

### 测试 2.2: 设置默认 Provider

**API**: `PUT /api/settings/llm/default`

**请求体**:
```json
{
  "provider": "glm"
}
```

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 设置 glm | 200 | `default_provider: "glm"` |
| 设置无效 provider | 400 | 不支持的 provider |

### 测试 2.3: 保存 API Key

**API**: `PUT /api/settings/llm/credentials`

**请求体**:
```json
{
  "provider": "glm",
  "api_key": "your-actual-glm-api-key"
}
```

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 保存 key | 200 | `provider: "glm"`, `saved: true` |
| 再次获取设置 | 200 | `providers` 中 glm 的 `has_key: true` |

### 测试 2.4: 删除 API Key

**API**: `DELETE /api/settings/llm/credentials/glm`

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 删除 key | 204 | 无返回体 |
| 再次获取设置 | 200 | `has_key: false` |

### 测试 2.5: 聊天（需要有效 API Key）

> ⚠️ 先执行测试 2.2 和 2.3 设置好 provider 和 API key

**API**: `POST /api/chat`

**请求头**:
- `Authorization: Bearer <access_token>`
- `Accept: text/event-stream`

**请求体**:
```json
{
  "message": "你好，请介绍一下高等数学"
}
```

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 首次对话 | 200 | SSE 流式返回，包含 AI 回复内容 |
| 无 API key | 400 | 提示未配置 API key |

**SSE 响应格式**:
```
data: {"session_id": 1, "delta": "高等数学是..."}
data: {"session_id": 1, "delta": "研究极限..."}
data: [DONE]
```

### 测试 2.6: 获取聊天会话列表

**API**: `GET /api/chat/sessions`

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 有会话 | 200 | 返回会话数组，含 `id`, `title` |

### 测试 2.7: 获取会话消息

**API**: `GET /api/chat/sessions/{session_id}/messages`

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 有效 session_id | 200 | 返回消息数组，含 `role`, `content` |
| 无效 session_id | 404 | 会话不存在 |

---

## Phase 5: 拍照搜题与批改 (Task 11-13)

### 测试 3.1: 拍照搜题（需要有效 API Key）

**API**: `POST /api/search/photo`

**请求类型**: `multipart/form-data`

**请求字段**:
- `image`: 图片文件（包含题目的图片）
- `question_text`: （可选）题目文字描述

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 上传题目图片 | 200 | 返回 `record_id`, `answer`（AI 解析） |
| 图片过大 (>5MB) | 400 | 文件过大 |
| 非图片文件 | 400 | 文件类型错误 |

### 测试 3.2: 批改作业（需要有效 API Key）

**API**: `POST /api/homework/grade`

**请求体**:
```json
{
  "content_type": "text",
  "content": "1. 求极限 lim(x→0) sinx/x = 1\n2. 求导数 d/dx(x²) = 2x\n3. 求积分 ∫x dx = x²"
}
```

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 提交作业 | 200 | 返回 `results` 数组，每题含 `question_index`, `correct`, `comment` |

**预期响应示例**:
```json
{
  "record_id": null,
  "results": [
    {"question_index": 1, "correct": true, "comment": "正确"},
    {"question_index": 2, "correct": true, "comment": "正确"},
    {"question_index": 3, "correct": false, "comment": "积分结果应为 x²/2 + C"}
  ]
}
```

### 测试 3.3: 错题集管理

#### 3.3.1 添加错题

**API**: `POST /api/wrong-questions`

**请求体**（从搜题记录添加）:
```json
{
  "source": "search",
  "source_id": 1,
  "question_summary": "求极限问题",
  "detail_json": {"question": "...", "answer": "..."}
}
```

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 添加错题 | 200 | 返回错题记录，含 `id`, `source`, `question_summary` |
| source_id 不存在 | 404 | 来源记录不存在 |

#### 3.3.2 获取错题列表

**API**: `GET /api/wrong-questions`

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 有错题 | 200 | 返回错题数组 |

#### 3.3.3 删除错题

**API**: `DELETE /api/wrong-questions/{wrong_id}`

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 删除自己的错题 | 204 | 无返回体 |
| 删除不存在的 | 404 | 不存在 |

---

## Phase 6: 每日任务与计划 (Task 14-15)

### 测试 4.1: 获取每日任务

**API**: `GET /api/daily-tasks?date=2026-03-07`

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 有任务的日期 | 200 | 返回 `tasks` 数组 |
| 无任务的日期 | 200 | 返回空 `tasks: []` |
| 日期格式错误 | 400 | 日期格式错误 |

### 测试 4.2: 保存每日任务（快照方式）

**API**: `PUT /api/daily-tasks?date=2026-03-07`

**请求体**:
```json
{
  "tasks": [
    {"id": null, "content": "复习第一章", "done": false, "order_index": 0},
    {"id": null, "content": "做习题 1-10", "done": false, "order_index": 1},
    {"id": null, "content": "整理笔记", "done": false, "order_index": 2}
  ]
}
```

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 创建新任务 | 200 | 返回带 `id` 的任务列表 |
| 更新任务（带 id） | 200 | 更新成功，保留 id |
| 删除任务（不在列表中） | 200 | 未列出的任务被删除 |

### 测试 4.3: 标记任务完成

**API**: `PUT /api/daily-tasks?date=2026-03-07`

**请求体**（修改 done 状态）:
```json
{
  "tasks": [
    {"id": 1, "content": "复习第一章", "done": true, "order_index": 0},
    {"id": 2, "content": "做习题 1-10", "done": false, "order_index": 1}
  ]
}
```

### 测试 4.4: AI 生成计划预览（需要有效 API Key）

**API**: `POST /api/plans/generate-preview`

**请求体**:
```json
{
  "goal": "一周内掌握高等数学第一章极限与连续",
  "days": 7
}
```

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 生成预览 | 200 | 返回 `days` 数组，每天含 `date`, `tasks` |

**预期响应示例**:
```json
{
  "days": [
    {
      "date": "2026-03-07",
      "tasks": [
        {"content": "阅读极限定义", "order_index": 0},
        {"content": "理解 ε-δ 语言", "order_index": 1}
      ]
    },
    ...
  ]
}
```

> ⚠️ 注意：此接口只返回预览，不写入数据库。前端需调用 `PUT /api/daily-tasks` 保存。

---

## Phase 7: 打卡统计 (Task 16)

### 测试 5.1: 获取打卡统计

**API**: `GET /api/checkins/stats?month=2026-03`

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 有效月份 | 200 | 返回 `month`, `days`, `stats` |
| 月份格式错误 | 400 | 月份参数格式错误 |

**预期响应示例**:
```json
{
  "month": "2026-03",
  "days": [
    {"date": "2026-03-01", "checked": false},
    {"date": "2026-03-02", "checked": true},
    ...
  ],
  "stats": {
    "current_streak": 3,
    "longest_streak": 5,
    "last_7_days_checked": 4,
    "total_checked_days": 10
  }
}
```

### 测试 5.2: 验证打卡逻辑

1. 创建今日任务并全部完成
2. 获取当月统计
3. 验证今日 `checked: true`

| 步骤 | 操作 | 预期结果 |
|------|------|----------|
| 1 | PUT /api/daily-tasks 创建 2 个任务 | 成功 |
| 2 | PUT /api/daily-tasks 将 2 个任务都标记 done=true | 成功 |
| 3 | GET /api/checkins/stats | 今日 `checked: true` |
| 4 | PUT /api/daily-tasks 将 1 个任务改回 done=false | 成功 |
| 5 | GET /api/checkins/stats | 今日 `checked: false`（未全部完成） |

---

## Phase 8: 学习资料与收藏 (Task 17-18)

### 测试 6.1: 创建链接型资料

**API**: `POST /api/materials`

**请求类型**: `multipart/form-data`

**请求字段**:
- `title`: 高数网课
- `type`: link
- `url`: https://example.com/math
- `description`: 高等数学在线课程
- `visibility`: private

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 创建链接资料 | 200 | 返回资料详情，`source: "user"` |

### 测试 6.2: 上传文件型资料

**API**: `POST /api/materials`

**请求类型**: `multipart/form-data`

**请求字段**:
- `title`: 高数笔记
- `type`: file
- `file`: PDF 文件
- `visibility`: public

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 上传文件 | 200 | 返回资料详情，含 `file_path` |

### 测试 6.3: 获取资料列表

**API**: `GET /api/materials`

**可选参数**:
- `keyword`: 搜索关键词
- `page`: 页码（默认 1）
- `page_size`: 每页数量（默认 20）

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 列表资料 | 200 | 返回自己的 + public 的资料 |
| keyword 过滤 | 200 | 只返回匹配标题/描述的资料 |

### 测试 6.4: 资料可见性验证

1. 用户 A 创建 private 资料
2. 用户 B 获取资料列表
3. 验证用户 B 看不到用户 A 的 private 资料

### 测试 6.5: 收藏资料

**API**: `POST /api/materials/favorites`

**请求体**:
```json
{
  "material_id": 1
}
```

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 收藏资料 | 200 | 返回资料详情 |
| 收藏不可见资料 | 404 | 资料不存在 |

### 测试 6.6: 获取收藏列表

**API**: `GET /api/materials/favorites`

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 有收藏 | 200 | 返回收藏的资料数组 |

### 测试 6.7: 取消收藏

**API**: `DELETE /api/materials/favorites/{material_id}`

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 取消收藏 | 204 | 无返回体 |
| 未收藏的资料 | 404 | 收藏不存在 |

---

## Phase 9: 管理员功能 (Task 19)

### 前置：创建管理员用户

需要直接在数据库中将用户的 `is_admin` 设为 `1`：

```sql
UPDATE users SET is_admin = 1 WHERE email = 'admin@example.com';
```

### 测试 7.1: 普通用户访问管理接口

**API**: `GET /api/admin/materials`

**请求头**: 普通用户的 token

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 普通用户 | 403 | Admin privileges required |

### 测试 7.2: 管理员创建公共资料

**API**: `POST /api/admin/materials`

**请求头**: 管理员的 token

**请求体**:
```json
{
  "title": "官方高数教程",
  "description": "官方推荐学习资料",
  "type": "link",
  "url": "https://official.example.com/math",
  "visibility": "public"
}
```

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 创建资料 | 200 | 返回资料详情，`source: "admin"` |

### 测试 7.3: 管理员更新资料

**API**: `PATCH /api/admin/materials/{material_id}`

**请求体**:
```json
{
  "title": "官方高数教程（更新版）"
}
```

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 更新标题 | 200 | 返回更新后的资料 |

### 测试 7.4: 管理员删除资料

**API**: `DELETE /api/admin/materials/{material_id}`

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 删除资料 | 204 | 无返回体 |

### 测试 7.5: 普通用户可见管理员公共资料

**API**: `GET /api/materials`

**请求头**: 普通用户的 token

| 测试场景 | 预期状态码 | 预期结果 |
|----------|------------|----------|
| 获取列表 | 200 | 包含管理员创建的 public 资料 |

---

## Phase 10: 前端页面 (Task 20)

### 测试 8.1: 首页访问

| 步骤 | 操作 | 预期结果 |
|------|------|----------|
| 1 | 访问 `http://localhost:8000` | 显示登录/注册页面 |
| 2 | 注册新用户 | 注册成功，显示主界面 |
| 3 | 刷新页面 | 保持登录状态（token 存于 localStorage） |

### 测试 8.2: 前端功能区验证

| 功能区 | 测试操作 | 预期结果 |
|--------|----------|----------|
| 聊天 | 输入问题并发送 | 流式显示 AI 回复 |
| 搜题 | 上传题目图片 | 显示 AI 解析 |
| 批改 | 输入作业内容 | 显示每题批改结果 |
| 计划 | 创建/完成任务 | 任务状态更新 |
| 打卡 | 查看打卡日历 | 显示完成情况 |
| 错题集 | 查看错题列表 | 显示已添加的错题 |
| 资料 | 浏览/搜索资料 | 显示资料列表 |
| 收藏 | 收藏/取消收藏 | 收藏状态更新 |

### 测试 8.3: 登出功能

| 步骤 | 操作 | 预期结果 |
|------|------|----------|
| 1 | 点击登出按钮 | 返回登录页面 |
| 2 | 刷新页面 | 仍为登录页面（token 已清除） |

---

## 综合测试场景

### 场景 1: 新用户完整学习流程

1. 注册新账号
2. 设置 GLM API Key
3. 与 AI 聊天询问学习建议
4. 使用 AI 生成一周学习计划
5. 将计划保存到每日任务
6. 每天完成任务并查看打卡统计
7. 使用拍照搜题解决难题
8. 将错题加入错题集
9. 浏览学习资料并收藏

### 场景 2: 多用户隔离验证

1. 用户 A 创建私有资料
2. 用户 B 登录
3. 验证用户 B 看不到用户 A 的私有资料
4. 用户 A 将资料改为 public
5. 验证用户 B 现在可以看到

### 场景 3: 管理员工作流

1. 管理员登录
2. 创建官方学习资料（public）
3. 普通用户登录
4. 验证可以看到并收藏管理员资料

---

## 常见问题排查

| 问题 | 可能原因 | 解决方案 |
|------|----------|----------|
| 401 Unauthorized | Token 过期或无效 | 重新登录获取新 token |
| 400 Bad Request | 请求参数错误 | 检查请求体格式 |
| LLM 功能不可用 | 未配置 API Key | 调用 PUT /api/settings/llm/credentials |
| 聊天无响应 | API Key 无效 | 检查 GLM API Key 是否正确 |
| 打卡状态不更新 | 任务未全部完成 | 确保所有任务 done=true |

---

## 测试检查清单

- [ ] 服务器正常启动
- [ ] 注册/登录/登出正常
- [ ] JWT 认证有效
- [ ] LLM 设置 CRUD 正常
- [ ] 聊天流式响应正常
- [ ] 拍照搜题正常
- [ ] 作业批改正常
- [ ] 错题集 CRUD 正常
- [ ] 每日任务 CRUD 正常
- [ ] AI 计划生成正常
- [ ] 打卡统计正常
- [ ] 学习资料 CRUD 正常
- [ ] 收藏功能正常
- [ ] 管理员功能正常
- [ ] 前端页面正常
- [ ] 多用户数据隔离正常
