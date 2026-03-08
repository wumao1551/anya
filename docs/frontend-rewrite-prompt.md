# 前端重写 AI 指令

## 一、任务概述

请完全按照需求文档重写本项目的所有前端页面。这是一个「高数学习 AI 平台」，后端已全部实现完毕，现在需要你严格按照设计文档实现前端。

**核心约束**：
- 必须严格按照需求文档实现，不要自由发挥
- 如果文档中有歧义或未明确的细节，优先保守实现，不要擅自添加功能
- 所有页面共享统一的导航结构
- 前端为纯静态 HTML + CSS + JavaScript（无框架，或可选轻量框架如 Alpine.js）

---

## 二、必读文档（按优先级）

在开始实现前，请务必完整阅读以下文档：

### 2.1 主设计文档（最重要）
- **`docs/plans/2026-03-06-frontend-ia-design.md`**
  - 包含所有页面的详细设计规范
  - 包含每个页面的布局、字段、交互行为
  - 这是前端实现的主要依据

### 2.2 补充设计文档
- **`docs/plans/2026-03-06-register-design.md`** - 注册页设计细节
- **`docs/plans/2026-03-06-account-center-design.md`** - 个人中心设计细节
- **`docs/plans/2026-03-06-checkins-design.md`** - 打卡功能设计
- **`docs/plans/2026-03-06-plans-daily-tasks-design.md`** - 每日任务设计

### 2.3 后端 API 参考
- **`docs/architecture.md`** - 第 5 节 API 端点索引
- **`app/routers/`** 目录下的各路由文件 - 可查看具体请求/响应格式

---

## 三、需要创建/重写的页面

根据 `docs/plans/2026-03-06-frontend-ia-design.md` 第 1 节，需要实现以下页面：

| 页面 | 路径 | 状态 | 说明 |
|------|------|------|------|
| 首页（仪表盘） | `/static/index.html` | 重写 | 网站首页 + 学习仪表盘 |
| 聊天页 | `/static/chat.html` | 重写 | 完整聊天体验 |
| 计划页 | `/static/plans.html` | 重写 | 每日任务管理 |
| 打卡页 | `/static/checkins.html` | 新建 | 打卡记录与统计 |
| 拍照搜题页 | `/static/search.html` | 新建 | 上传题目图片解题 |
| 批改作业页 | `/static/homework.html` | 新建 | 提交作业批改 |
| 错题集页 | `/static/wrong-questions.html` | 新建 | 错题管理 |
| 学习资料页 | `/static/materials.html` | 新建 | 资料浏览与上传 |
| 收藏页 | `/static/favorites.html` | 新建 | 收藏的资料 |
| 资料详情页 | `/static/material-detail.html` | 新建 | 单条资料详情 |
| 登录页 | `/static/login.html` | 新建 | 用户登录 |
| 注册页 | `/static/register.html` | 新建 | 用户注册 |
| 个人中心 | `/static/account.html` | 新建 | 账号信息与设置 |
| 设置页（可选） | `/static/settings.html` | 可选 | 可合并到个人中心 |

---

## 四、后端 API 端点一览

### 4.1 认证
```
POST /api/auth/register    - 注册（body: username, email, password）
POST /api/auth/login       - 登录（body: identifier, password）
GET  /api/auth/me          - 当前用户（需 Bearer token）
POST /api/auth/logout      - 登出
```

### 4.2 LLM 设置
```
GET    /api/settings/llm                     - 获取设置
PUT    /api/settings/llm/default             - 设置默认 provider
PUT    /api/settings/llm/credentials         - 保存 API Key
DELETE /api/settings/llm/credentials/{provider} - 删除 API Key
```

### 4.3 聊天
```
POST /api/chat                            - 发送消息（SSE 流式响应）
GET  /api/chat/sessions                   - 获取会话列表
GET  /api/chat/sessions/{id}/messages     - 获取会话消息
```

### 4.4 拍照搜题
```
POST /api/search/photo   - multipart 上传图片搜题
```

### 4.5 批改作业
```
POST /api/homework/grade - 批改作业（纯计算，不落库）
```

### 4.6 错题集
```
GET    /api/wrong-questions           - 错题列表
POST   /api/wrong-questions           - 添加错题
DELETE /api/wrong-questions/{id}      - 删除错题
```

### 4.7 每日任务
```
GET /api/daily-tasks?date=YYYY-MM-DD  - 获取某日任务
PUT /api/daily-tasks?date=YYYY-MM-DD  - 保存某日任务（快照方式）
POST /api/plans/generate-preview       - AI 生成计划预览（不落库）
```

### 4.8 打卡统计
```
GET /api/checkins/stats?month=YYYY-MM - 获取月度打卡统计
```

### 4.9 学习资料
```
GET  /api/materials                   - 资料列表（支持 keyword, page, page_size）
POST /api/materials                   - 创建资料（multipart）
GET  /api/materials/favorites         - 收藏列表
POST /api/materials/favorites         - 添加收藏
DELETE /api/materials/favorites/{id}  - 取消收藏
```

### 4.10 管理员
```
GET    /api/admin/materials           - 管理员资料列表
POST   /api/admin/materials           - 创建管理员资料
PATCH  /api/admin/materials/{id}      - 更新资料
DELETE /api/admin/materials/{id}      - 删除资料
```

---

## 五、技术规范

### 5.1 技术栈
- **HTML5 + CSS3 + Vanilla JavaScript**
- 可选轻量框架：Alpine.js
- 不使用 React/Vue/Angular 等重型框架
- 不使用 Node.js 构建工具

### 5.2 样式规范
- 深色主题为主（参考现有 `index.html` 的配色）
- 响应式设计：桌面端优先，移动端自适应
- 使用 CSS 变量管理主题色
- 现代化 UI 风格，简洁美观

### 5.3 认证处理
- JWT 存储：根据「记住登录」选项存 `localStorage` 或 `sessionStorage`
- 所有需认证的 API 请求添加 `Authorization: Bearer <token>` 头
- token 过期或无效时跳转登录页

### 5.4 SSE 流式处理
- 聊天 API 返回 Server-Sent Events 流式响应
- 格式：`data: {"session_id": 1, "delta": "..."}\n\n`
- 结束标志：`data: [DONE]\n\n`

### 5.5 文件结构
```
static/
├── index.html          # 首页
├── login.html          # 登录
├── register.html       # 注册
├── chat.html           # 聊天
├── plans.html          # 计划
├── checkins.html       # 打卡
├── search.html         # 搜题
├── homework.html       # 批改
├── wrong-questions.html # 错题集
├── materials.html      # 资料
├── favorites.html      # 收藏
├── material-detail.html # 资料详情
├── account.html        # 个人中心
├── css/
│   └── common.css      # 公共样式（可选）
├── js/
│   ├── auth.js         # 认证相关（可选）
│   └── api.js          # API 封装（可选）
└── uploads/            # 用户上传目录（已存在）
```

---

## 六、各页面详细规范

请严格按照 `docs/plans/2026-03-06-frontend-ia-design.md` 实现，以下为关键要点提炼：

### 6.1 首页 (index.html) - 第 2 节

**布局**：
- 顶部：统一导航栏（三段式：左侧品牌、中间功能菜单、右侧用户区）
- 主体：左侧 2/3 聊天卡片 + 右侧 1/3 计划卡片和打卡卡片
- 底部：功能入口小卡片区

**聊天卡片**（第 2.3 节）：
- 直接在首页支持流式聊天
- Enter 发送，Shift+Enter 换行
- 2000 字符上限
- 未登录时禁用发送

**计划卡片**（第 2.4 节）：
- 展示今日学习任务列表
- 可标记完成状态

**打卡卡片**（第 2.5 节）：
- 今日打卡状态
- 连续打卡天数
- 当月迷你月历

### 6.2 登录页 (login.html) - 第 5.1 节

- 用户名或邮箱登录
- 记住登录状态复选框
- 登录成功后跳回来源页或首页

### 6.3 注册页 (register.html) - 第 5.2 节 + register-design.md

- 用户名、邮箱、密码、确认密码
- 前端校验：格式、密码一致性
- 注册成功自动登录

### 6.4 聊天页 (chat.html) - 第 6 节

**布局**：
- 左侧会话列表（新建、重命名、删除）
- 右侧消息区 + 输入区

**消息展示**：
- 左右分列（AI 左、用户右）
- 按日期分隔
- 支持 Markdown 和 LaTeX 渲染
- 长内容可折叠

### 6.5 拍照搜题页 (search.html) - 第 7 节

- 单张图片上传（拖拽或点击）
- 可选文字说明
- 结果：题目理解 + 解题步骤 + 最终答案
- 本地缓存最近 5 次历史
- 「加入错题集」按钮

### 6.6 批改作业页 (homework.html) - 第 8 节

- 最多 5 张图片上传
- 可选整体说明
- 结果按题列表展示
- 每题显示对错、评语
- 每题可「加入错题集」

### 6.7 错题集页 (wrong-questions.html) - 第 9 节

- 单列列表 + 行内展开详情
- 传统分页
- 复习状态标记（小圆点）
- 详情含完整内容、AI 解析、原图预览、用户备注
- 删除和复习标记操作

### 6.8 学习资料页 (materials.html) - 第 10 节

- 左侧过滤栏 + 右侧列表
- 顶部搜索框 + 上传按钮
- 上传表单：标题、描述、类型、可见性
- 链接型/文件型资料

### 6.9 收藏页 (favorites.html) - 第 11 节

- 与资料页同构
- 仅展示已收藏资料
- 支持取消收藏

### 6.10 资料详情页 (material-detail.html) - 第 13 节

- 统一详情页入口
- 标题、描述、类型、来源
- 打开链接/下载文件
- 收藏/取消收藏

### 6.11 个人中心 (account.html) - 第 12 节

- 左侧菜单 + 右侧内容区
- 账号信息模块（用户名、头像、邮箱等）
- 模型设置模块（文本/多模态 Tab、API Key 配置）
- 我上传的资料模块
- 账户安全模块（修改密码）
- 退出登录

### 6.12 计划页 (plans.html) - 参考 daily-tasks-design.md

- 日期选择器
- 任务列表（可拖拽排序）
- 添加/编辑/删除任务
- AI 生成计划预览功能

### 6.13 打卡页 (checkins.html) - 参考 checkins-design.md

- 月历视图
- 打卡统计数据
- 与计划完成度联动

---

## 七、实现顺序建议

1. **基础架构**
   - 公共导航组件
   - 认证逻辑（login/register）
   - API 封装

2. **核心页面**
   - 首页（index.html）
   - 聊天页（chat.html）

3. **功能页面**
   - 拍照搜题（search.html）
   - 批改作业（homework.html）
   - 错题集（wrong-questions.html）

4. **计划与打卡**
   - 计划页（plans.html）
   - 打卡页（checkins.html）

5. **资料系统**
   - 学习资料（materials.html）
   - 收藏（favorites.html）
   - 资料详情（material-detail.html）

6. **个人中心**
   - account.html

---

## 八、质量要求

### 8.1 功能完整性
- 每个页面的所有功能必须可用
- API 调用必须正确处理成功和错误情况
- 加载状态和空状态必须有合适的 UI 反馈

### 8.2 代码质量
- 代码结构清晰，合理拆分模块
- 适当添加注释说明复杂逻辑
- 避免重复代码，公共逻辑抽取复用

### 8.3 用户体验
- 响应式设计，移动端可用
- 加载状态反馈
- 错误提示友好
- 操作反馈及时

### 8.4 测试要求
- 实现后需在浏览器中实际测试每个功能
- 确保与后端 API 正确对接
- 测试认证流程（登录、登出、token 过期）

---

## 九、特别注意事项

1. **不要自由发挥**：严格按照设计文档实现，不确定的地方保守处理

2. **聊天 SSE 处理**：首页和聊天页都需要处理流式响应，参考现有实现

3. **打卡逻辑**：打卡状态完全由每日任务完成情况决定，没有手动打卡按钮

4. **批改不落库**：`POST /api/homework/grade` 是纯计算接口，结果不保存在数据库

5. **API Key 安全**：模型设置页面不回显明文 API Key，只显示掩码

6. **导航一致性**：所有页面共享统一的顶部导航，确保用户可以在任意页面切换

7. **管理员入口**：仅 `is_admin=true` 的用户显示管理员相关入口

---

## 十、开始实现

请按照以下步骤开始：

1. 首先阅读 `docs/plans/2026-03-06-frontend-ia-design.md` 全文
2. 阅读其他补充设计文档
3. 查看 `docs/architecture.md` 的 API 端点索引
4. 按照第七节建议的顺序依次实现各页面
5. 每个页面实现后进行测试验证

如有任何疑问，请参考设计文档或询问确认，不要自行假设。
