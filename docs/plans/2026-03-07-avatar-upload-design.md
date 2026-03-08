# 个人信息卡片与头像上传设计

> 设计日期：2026-03-07  
> **状态：已完成**（2026-03-07）  
> 问题：当前账号信息模块为纯表单，头像只支持粘贴 URL 且无预览；全站导航头像只显示用户名首字母。  
> 方案：顶部头像预览区 + 卡片式布局；支持文件上传头像；全站导航同步使用自定义头像。

---

## 1. 目标

- **账号信息模块布局**：顶部增加头像预览区，整体采用卡片式布局（顶部头像 + 用户名邮箱 + 下方表单字段），而非纯表单。
- **头像上传方式**：支持从本地选择图片上传（文件上传），后端存储到 `static/uploads/avatars/{user_id}/{uuid}.{ext}`，可访问 URL 写入 `user_profiles.avatar_url`；移除「头像 URL」文本输入。
- **全站导航头像**：各页右上角用户头像区域，若 `avatar_url` 有值且可访问则显示自定义头像；否则显示默认头像（人形轮廓图）或用户名首字母。

---

## 2. 后端变更

### 2.1 新增头像上传接口

- **路径**：`POST /api/account/avatar`
- **请求**：`multipart/form-data`，字段名为 `file`（图片文件）。
- **约束**：
  - 文件类型：`image/jpeg` / `image/png` / `image/gif` / `image/webp`；否则 400。
  - 文件大小：≤ 2MB；否则 400。
  - 图片尺寸：后端不做强制裁剪，前端可在上传前做压缩/预览。
- **存储路径**：`static/uploads/avatars/{user_id}/{uuid}.{ext}`；例如 `static/uploads/avatars/42/a1b2c3d4.jpg`。
- **行为**：
  - 删除该用户旧头像文件（若存在）；保存新文件；将可访问的相对路径 `/static/uploads/avatars/42/a1b2c3d4.jpg` 写入 `user_profiles.avatar_url`。
  - 若 `user_profiles` 记录不存在则创建一条。
- **响应**：
  - 200：`{"avatar_url": "/static/uploads/avatars/42/a1b2c3d4.jpg"}`。
  - 400/500：`{"detail": "..."}`。

### 2.2 GET/PUT `/api/account/profile`

- **GET**：返回的 `avatar_url` 保持不变（若已上传头像则为相对路径，如 `/static/uploads/avatars/42/a1b2c3d4.jpg`；若未上传则为 `null`）。
- **PUT**：请求体中**不再接受** `avatar_url` 字段（或忽略）；头像统一由 `POST /api/account/avatar` 管理。

---

## 3. 前端变更：账号信息模块（account.html）

### 3.1 布局：卡片式 + 顶部头像预览区

- **顶部区域（头像 + 基本信息卡片）**：
  - 左侧：80x80 圆形头像容器，显示当前头像（`avatar_url` 若有）或默认占位（如人形轮廓图标或用户名首字母）；点击可触发文件选择；hover 时显示「更换头像」遮罩或图标。
  - 右侧：用户名（可点击编辑或只读）、邮箱（只读）、其它 1–2 个核心信息（如学校、签名，简洁展示）。
  - 样式：卡片背景、圆角、适度阴影，与左右侧菜单和整体暗色主题一致。
- **下方区域（表单字段）**：
  - 保留现有字段：用户名、性别、学校、生日、个性签名；**移除**「头像 URL」输入框。
  - 布局可简化为单列或两列表单，字段间有合理间距；点击「保存」后更新并在顶部卡片同步更新展示。

### 3.2 头像上传交互

- 点击顶部头像容器或「更换头像」按钮：
  - 触发隐藏的 `<input type="file" accept="image/*">`；选择文件后：
    - 前端先做本地预览（FileReader/base64），若需裁剪/压缩可在上传前处理。
    - 调用 `POST /api/account/avatar`（FormData，字段 `file`）；成功后更新页面头像展示，并同步更新 `avatar_url`（供后续保存 profile 时使用，后端已落库）。
  - 上传过程中头像容器显示 loading；失败则 toast 提示。

### 3.3 默认头像

- 若 `avatar_url` 为空或加载失败（onerror），则显示默认占位：
  - 方案 1：灰色背景 + 人形轮廓图标（SVG/图标字体）。
  - 方案 2：灰色背景 + 用户名首字母（与当前导航一致）。
  - 实现时可统一为一套默认图（建议方案 2 更直观）。

---

## 4. 前端变更：全站导航栏用户头像

- **涉及页面**：所有含 `.user-avatar` 的页面（index、chat、plans、checkins、materials、favorites、wrong-questions、search、homework 等）。
- **展示逻辑**：
  - 获取用户信息时（`/api/auth/me`），若返回的 `user` 对象包含 `avatar_url` 且非空：
    - `.user-avatar` 元素的 `background-image` 设为 `url(avatar_url)`，并设置 `background-size: cover; background-position: center;`。
    - 清空 `textContent`（不再显示首字母）。
  - 若 `avatar_url` 为空或加载失败：
    - 移除背景图，设置默认背景色（如 `var(--accent-soft)`），并在 `textContent` 显示用户名首字母（与现有逻辑一致）。
- **API 调整（可选）**：
  - 若 `/api/auth/me` 当前不返回 `avatar_url`，则需扩展该接口，从 `user_profiles` 表读取并合并返回。
  - 或前端在加载导航时单独请求 `GET /api/account/profile`（只取 `avatar_url`）；推荐前者减少请求。

---

## 5. 文件存储与清理

- **存储目录**：`static/uploads/avatars/{user_id}/{uuid}.{ext}`。
- **清理策略**：
  - 每次上传新头像时，删除该用户旧头像文件（后端在保存新文件前执行）。
  - 若用户删除账号或清理 profile，可一并删除 `avatars/{user_id}` 目录（不在本次范围，可后续扩展）。

---

## 6. 验收要点

- 账号信息模块：顶部有头像预览区，点击可上传；上传成功后页面立即展示新头像；下方表单无「头像 URL」输入；保存 profile 后顶部卡片与表单字段同步更新。
- 全站导航：登录后各页右上角用户头像使用自定义头像（若有）；无自定义时显示首字母/默认头像。
- 上传接口：仅接受图片、大小 ≤2MB，超出返回 400；文件落盘且路径写入 `user_profiles.avatar_url`；旧头像文件被删除。
- 错误处理：上传失败或图片加载失败时显示默认头像或首字母，不报错。

---

## 附录：实现 Prompt（供代码修改 AI 执行）

将以下整段复制给负责实现的 AI 使用：

---

**【任务】个人信息卡片与头像上传**

**设计依据**：`docs/plans/2026-03-07-avatar-upload-design.md`。

**要求**：

1. **后端 — 新增头像上传接口**
   - 在 `app/routers/account.py` 中新增 `POST /api/account/avatar`（multipart/form-data，字段 `file`）。校验文件类型为 `image/*`、大小 ≤2MB；存储路径为 `static/uploads/avatars/{user_id}/{uuid}.{ext}`；删除该用户旧头像文件（若存在）；将可访问相对路径（如 `/static/uploads/avatars/42/a1b2c3d4.jpg`）写入 `user_profiles.avatar_url`，若 profile 不存在则创建。返回 `{"avatar_url": "..."}`。

2. **后端 — GET/PUT `/api/account/profile`**
   - GET 保持不变（返回 `avatar_url`）。PUT 不再接受 `avatar_url` 字段或忽略；头像统一由上传接口管理。

3. **后端 — `/api/auth/me` 返回 avatar_url**
   - 若当前 `/api/auth/me` 不返回 `avatar_url`，则扩展：从 `user_profiles` 表读取 `avatar_url` 合并到响应的 `user` 对象中，便于前端导航栏使用。

4. **前端 — account.html 布局**
   - 「账号信息」模块改为卡片式布局：顶部左侧为 80x80 圆形头像（点击触发上传，hover 显示「更换头像」），右侧为用户名、邮箱等关键信息；下方为表单字段（用户名、性别、学校、生日、个性签名），**移除**「头像 URL」输入框。表单保存后同步更新顶部卡片展示。

5. **前端 — account.html 头像上传交互**
   - 点击头像触发隐藏的 `<input type="file" accept="image/*">`；选择文件后先本地预览，再调用 `POST /api/account/avatar`（FormData，字段 `file`）；成功后更新头像展示；上传中显示 loading；失败则 toast 提示。若 `avatar_url` 为空或加载失败，显示默认头像（用户名首字母或人形轮廓）。

6. **前端 — 全站导航栏头像**
   - 各页 `.user-avatar` 元素在获取用户信息后，若 `avatar_url` 非空则设置 `background-image` 并清空 `textContent`；否则显示首字母。图片加载失败（onerror）时回退为首字母。

7. **验收**  
   - 上传头像后账号模块与全站导航均立即展示新头像；上传接口拒绝非图片或 >2MB；旧头像文件被删除；无自定义头像时导航显示首字母。

---

## 7. 实现记录

- **后端 — 头像上传接口**：`app/routers/account.py` 新增 `POST /api/account/avatar`，校验图片类型与大小 ≤2MB，存储到 `static/uploads/avatars/{user_id}/{uuid}.{ext}`，删除旧头像文件后写入 `user_profiles.avatar_url`。
- **后端 — GET/PUT profile**：PUT 不再接受/更新 `avatar_url` 字段；GET 仍返回 `avatar_url`。
- **后端 — /api/auth/me**：`app/routers/auth.py` 扩展，从 `user_profiles` 读取 `avatar_url` 合并入 `UserResponse`。
- **前端 — account.html**：新增卡片布局（80x80 圆形头像 + 用户名邮箱 + 学校签名），点击头像触发上传；移除「头像 URL」输入框；上传成功后刷新卡片。
- **前端 — 全站导航**：index、chat、plans、checkins、materials、material-detail、favorites、wrong-questions、search、homework 共 10 个页面，获取 `/api/auth/me` 后若 `user.avatar_url` 非空则用 `<img>` 展示头像，否则显示首字母；图片加载失败回退首字母。
- **测试**：`tests/test_account_api.py` 新增 `test_avatar_upload_requires_auth`、`test_avatar_upload_accepts_image`；更新 `test_update_profile_fields` 不再断言 PUT 更新 `avatar_url`。
