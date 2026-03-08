## 个人中心与账号模块设计（account.html）

> 设计日期：2026-03-06  
> 页面：`static/account.html`  
> 目标：统一定义账号信息、模型设置、「我上传的资料」、账户安全与退出登录在前端与后端的职责与接口

---

### 1. 页面整体结构

- **页面路径**：`/static/account.html`。  
- **布局**：
  - 顶部：全站统一导航（与首页等一致，含用户下拉）；  
  - 导航下方：左侧菜单 + 右侧内容区：
    - 左侧：个人中心专用垂直菜单；  
    - 右侧：仅显示当前选中菜单对应的一个模块内容。
- **默认状态**：
  - 进入页面时左侧高亮「账号信息」，右侧展示账号信息模块内容。

- **左侧菜单初始项**（文案在实现前可微调）：
  - 「账号信息」  
  - 「模型设置」  
  - 「我上传的资料」  
  - 「账户安全」  
  - 「退出登录」：可以是一个独立菜单项，也可以放在「账户安全」模块中显著位置（行为保持一致）。

---

### 2. 数据模型：`users` 与 `user_profiles`

#### 2.1 `users` 表（账号核心字段）

- 字段（关键部分）：
  - `id`：主键；  
  - `email`：邮箱，必填且唯一，登录与找回账号的主标识；  
  - `username`：展示昵称；  
  - `hashed_password`：密码哈希；  
  - `is_admin`：是否管理员；  
  - `created_at`：创建时间。

- 约束：
  - `UNIQUE(email)`；  
  - 建议对 `username` 也加唯一约束，方便检测占用。

#### 2.2 新增 `user_profiles` 表（一对一扩展资料）

- 字段建议：
  - `user_id`：主键或唯一外键，关联 `users.id`；  
  - `avatar_url`：头像 URL，可为空（无值时为 `null`）；  
  - `gender`：字符串或枚举，可为空（无值时为 `null`）；  
  - `school`：字符串，可为空（无值时为 `null`）；  
  - `birthday`：日期，可为空（无值时为 `null`）；  
  - `signature`：个性签名文本，可为空（无值时为 `null`）；  
  - `created_at`：创建时间；  
  - `updated_at`：最近更新时间。

- 语义：
  - 每个用户最多一条 profile 记录；  
  - 若尚未存在记录，在首次保存账号信息时自动插入。

---

### 3. 模块一：账号信息模块（P2）与 `/api/account/profile`

#### 3.1 字段范围（前端展示）

- **用户名**：可修改；  
- **头像**：可修改；  
- **邮箱**：只读，不可修改（展示注册邮箱）；  
- **性别**：可修改，可为空；  
- **学校**：可修改，可为空；  
- **生日**：可修改，可为空；  
- **个性签名**：可修改，可为空。

初始值：

- 用户名：初始为注册时用户名，可在此模块修改；  
- 头像：初始为系统默认头像（如通用人形/轮廓图），支持更换；  
- 邮箱：为注册邮箱，仅展示；  
- 性别 / 学校 / 生日 / 个性签名：初始为空，用户填写后可以再次清空。

#### 3.2 前端编辑行为（概览）

- 模块以表单形式展示上述字段，仅邮箱为只读；
- 有「保存」按钮：
  - 点击时做基础前端校验（如用户名非空、生日为合法日期等，具体规则在实现阶段细化）；
  - 保存成功后，在模块内展示轻量提示（如「已保存」）。

#### 3.2.1 性别输入控件

- **控件类型**：下拉选择框（`<select>`）
- **选项列表**：
  - `女` → 后端值 `female`
  - `男` → 后端值 `male`
  - `保密` → 后端值 `secret`
- **默认值**：空白（不选中任何选项，对应后端 `null`）
- **前端实现示例**：
  ```html
  <select id="profileGender" class="form-input">
    <option value="">请选择</option>
    <option value="female">女</option>
    <option value="male">男</option>
    <option value="secret">保密</option>
  </select>
  ```

#### 3.2.2 生日输入控件

- **控件类型**：三个下拉选择框（年、月、日）
- **年份范围**：1950 年至当前年份（动态计算）
- **月份范围**：1-12
- **日期范围**：1-31（前端可选：根据年月动态调整，如 2 月最多 28/29 天）
- **默认值**：三个下拉框均为空白（不选中任何值，对应后端 `null`）
- **提交格式**：当三个下拉框均有值时，拼接为 `YYYY-MM-DD` 字符串发送给后端；若有任一为空，则发送 `null`
- **前端实现要点**：
  - 加载时：若后端返回 `birthday: "2000-05-15"`，拆分填充到三个下拉框
  - 保存时：若年月日三者均有值，拼接发送；否则发送 `null` 表示清空
  - 行内样式：三个下拉框水平排列，间距适中，整体宽度与其它输入框一致

#### 3.3 后端接口：`GET/PUT /api/account/profile`

#### 3.3 后端接口：`GET/PUT /api/account/profile`

- **GET `/api/account/profile`**  
  - 认证：需要登录；  
  - 返回当前用户的账号与资料综合视图，例如：

```json
{
  "username": "张三",
  "email": "z@example.com",
  "avatar_url": "https://.../avatar.png",
  "gender": "male",
  "school": "XX大学",
  "birthday": "2000-01-01",
  "signature": "爱数学的程序员"
}
```

  - 若 `user_profiles` 尚不存在，`avatar_url`/`gender`/`school`/`birthday`/`signature` 均返回 `null`。

- **PUT `/api/account/profile`**  
  - 认证：需要登录；  
  - 请求体（允许部分字段，仅更新提供的键）例：

```json
{
  "username": "新用户名",
  "avatar_url": "https://.../new.png",
  "gender": "female",
  "school": "YY大学",
  "birthday": "2001-02-03",
  "signature": "新的签名"
}
```

  - 约束：
    - `email` 不可写；  
    - `username` 非空且唯一，满足长度/字符集规则；  
    - `birthday` 为合法日期；  
    - 其它字段允许为空（传 `null` 表示清空，在存储层也使用 `null` 表示无值）。
  - 行为：
    - 更新 `users.username`；  
    - 若 `user_profiles` 不存在，则创建一条；  
    - 更新其中对应字段；  
    - 返回更新后的完整 profile（与 GET 相同结构）。
  - 错误示例：

```json
{ "detail": "该用户名已被占用，请换一个", "code": "USERNAME_TAKEN" }
```

---

### 4. 模块二：模型与 API Key 设置（P3）与 `/api/settings/llm`

#### 4.1 能力分类与 Tab 结构

- 右侧内容区顶部为**三个 Tab**（展示顺序建议：文本模型、视觉模型、通用模型）：
  - **文本模型**：用于聊天、生成学习计划等；可配置仅具备语言能力、无视觉的模型。
  - **视觉模型**：用于拍照搜题、批改作业等；模型需具备视觉能力、能识别图像。
  - **通用模型**：需支持图形识别，作为兜底；当文本或视觉未配置时由通用模型替代。

- **优先级**：文本模型 = 视觉模型 > 通用模型。  
- **使用与回退逻辑**（后端每个接入模型的接口均需遵守）：
  - 文本类能力（聊天、学习计划等）：优先使用「文本模型」Tab 的默认配置；若未配置有效 API，则回退到「通用模型」Tab 的配置。
  - 视觉类能力（拍照搜题、批改作业等）：优先使用「视觉模型」Tab 的默认配置；若未配置有效 API，则回退到「通用模型」Tab 的配置。
  - 三个 Tab 都填写时，文本/视觉接口只用各自 Tab 的配置；仅当对应 Tab 的 API 空缺时，才使用通用模型。

#### 4.2 Provider 配置字段（三个 Tab 一致）

- 每个 Tab 内，每个支持的 provider（如 `glm`）在列表中一行，行内字段包括：
  - **Provider 标识**：只读，如「GLM」；  
  - **Base URL（可选）**：用户可填写自定义接口地址，留空时使用后端默认；  
  - **API Key（必填）**：密码型输入框，用于 provider 鉴权；  
  - **模型名称（必填）**：文本输入，用户根据 provider 文档填写具体模型名（无内置枚举）。

- **同一 provider 在不同 Tab 可配置不同值**：  
  - Base URL、模型名称按「用户 + provider + 能力类型」分别存储，即同一 provider 在文本/视觉/通用三个 Tab 中可各填不同的 Base URL 与模型名称。  
  - API Key 仍按「用户 + provider」存一份，三个 Tab 中该 provider 共用同一 Key；前端在任选一 Tab 中填写/更新即可，保存后三处均视为已配置（掩码一致）。

- Provider 列表与默认值由后端 `GET /api/settings/llm` 提供，本设计不限定具体 provider 集合。

#### 4.3 默认 provider 选择

- 每个 Tab 内独立提供单选控件，选择该能力类型的默认 provider。  
  - 文本模型 Tab 的默认 → 聊天、学习计划等文本能力；  
  - 视觉模型 Tab 的默认 → 拍照搜题、批改作业等视觉能力；  
  - 通用模型 Tab 的默认 → 仅在上述文本/视觉未配置时作为回退使用。

- 若某能力类型下未配置有效默认项（或默认 provider 无有效 API Key/模型名）：
  - 调用对应能力接口时，后端先按 4.1 回退逻辑尝试通用模型；若仍无可用配置则返回「未配置」类错误。  
  - 前端需引导用户跳转到 `account.html` 的「模型设置」并可通过 URL hash 自动激活对应 Tab（如 `#llm&tab=vision`）。

#### 4.4 API Key 安全展示策略

- 采集时使用密码输入框；保存后：
  - 列表中仅展示掩码（如前几位 + 星号），不提供「显示明文」；  
  - 再次编辑时：
    - API Key 输入框不回显旧值，仅显示占位文案（如「输入以更新」）；  
    - 若用户在编辑表单中**将 API Key 留空并保存**，视为「清除/删除该 provider 的 Key」（等价于后端删除该 provider 的凭据）；  
    - 若用户输入了新 Key 并保存，则用新值覆盖原有加密 Key。

> 目标：前端界面不成为泄露完整 API Key 的渠道。

#### 4.5 与其它模块的关系

- 当用户在首页聊天卡片 / 计划页 / 搜题 / 批改等模块中因未配置有效模型/凭据而收到错误提示时：
  - 引导用户跳转到 `account.html` → 左侧「模型设置」 → 通过 hash 自动激活对应能力 Tab（文本 / 视觉 / 通用）；  
  - 用户完成设置并保存后，返回原功能页即可正常使用；  
  - 不在个人中心内重复提供具体业务调用入口（如聊天/搜题入口）。

#### 4.6 后端数据模型与接口变更

- **能力类型枚举**：`text`（文本）、`vision`（视觉）、`general`（通用），用于存储与请求区分。

- **存储**：
  - **凭据**：沿用现有 `user_api_credentials` 表，按 `(user_id, provider)` 存 API Key 密文，不按能力类型拆分。  
  - **每能力类型的默认 provider**：在 `users` 表增加字段，或单独小表，保存 `default_provider_text`、`default_provider_vision`、`default_provider_general`（均为可选）。  
  - **每 (user, provider, capability_type) 的 Base URL、模型名称**：新增表，例如 `user_llm_config`，字段：`user_id`、`provider`、`capability_type`（text/vision/general）、`base_url`（可选）、`model_name`（必填，可为空字符串时由后端默认）；唯一约束 `(user_id, provider, capability_type)`。

- **接口约定**：
  - **GET `/api/settings/llm`**  
    - 认证：需登录。  
    - 响应：按能力类型返回结构，例如：
    ```json
    {
      "text": {
        "default_provider": "glm",
        "providers": [
          { "provider": "glm", "has_key": true, "base_url": null, "model_name": "glm-4-flash" },
          { "provider": "openai", "has_key": false, "base_url": null, "model_name": "" }
        ]
      },
      "vision": { "default_provider": null, "providers": [ ... ] },
      "general": { "default_provider": "glm", "providers": [ ... ] }
    }
    ```
    - `has_key` 表示该 provider 是否已保存 API Key（三 Tab 共用）；`base_url`、`model_name` 为该能力类型下该 provider 的配置。  
  - **PUT `/api/settings/llm/default`**  
    - 请求体示例：`{ "text": "glm", "vision": "glm", "general": null }`，允许只传部分键。  
    - 行为：更新当前用户各能力类型的默认 provider。  
  - **PUT `/api/settings/llm/config`**（新增）  
    - 请求体示例：`{ "capability_type": "text", "provider": "glm", "base_url": null, "model_name": "glm-4-flash" }`。  
    - 行为：写入或更新 `user_llm_config` 中对应 (user, provider, capability_type) 的 base_url、model_name。  
  - **PUT `/api/settings/llm/credentials`**、**DELETE `/api/settings/llm/credentials/{provider}`**  
    - 保持现有语义：按 provider 保存或删除 API Key，与能力类型无关。

- **调用方（LLM 分发）**：
  - 所有使用 LLM 的接口（聊天、学习计划、拍照搜题、批改作业等）不再仅读 `user.default_provider`，而是根据**能力类型**解析：  
    - 文本能力 → 先取 `default_provider_text` 及其 config（base_url、model_name），无则回退 `default_provider_general`；  
    - 视觉能力 → 先取 `default_provider_vision` 及其 config，无则回退 `default_provider_general`。  
  - 解析到的 provider 必须有有效 API Key（查 `user_api_credentials`）及对应 config（model_name 等），否则继续回退或返回 400 并提示到模型设置页配置。

---

### 5. 模块三：「我上传的资料」（P4）与 `/api/account/materials`

#### 5.1 职责与与资料模块的关系

- 职责：
  - 列出当前用户 `owner_id == current_user.id` 的所有资料（无论私有/公开）；  
  - 作为「只看我上传」视图，与 `materials.html` 的「所有可见资料」区分开来。

- 与学习资料模块的关系：
  - 布局可以简化为单列表，或复用 `materials.html` 的列表样式；  
  - 点击列表中的某条记录，跳转到统一的 `material-detail.html?id=...` 详情页，避免重复实现详情逻辑。

#### 5.2 后端接口：`GET /api/account/materials`

- **接口**：`GET /api/account/materials`  
- **认证**：需要登录；  
- **语义**：返回 `materials` 表中 `owner_id == current_user.id` 的记录。

- **查询参数（可选，与 `GET /api/materials` 尽量对齐）**：
  - `page`, `page_size`：分页；  
  - `keyword`：按标题/描述模糊搜索；  
  - （可选）`type=link/file`：按资料类型过滤。

- **响应**：
  - 列表元素结构与 `GET /api/materials` 保持一致，包含标题、描述、类型、可见性等字段，便于重用前端列表组件。

#### 5.3 编辑能力（入口统一在详情页）

- 从 `account.html` 点击某条资料 → 跳转详情页 `material-detail.html?id=...`；  
- 在详情页使用现有资料 API（如 `PATCH /api/materials/{id}`、`DELETE /api/materials/{id}`）：  
  - 后端根据 `owner_id` 或管理员权限决定是否允许修改或删除；  
  - 个人中心本身不额外定义新编辑接口，只提供「过滤视图 + 跳转详情」。

---

### 6. 模块四：账户安全与退出登录（P5）

#### 6.1 修改密码表单

- 前端字段（在「账户安全」模块中）：
  - 旧密码：必填；  
  - 新密码：必填；  
  - 确认新密码：必填，与新密码一致。

- 前端校验：
  - 三个字段非空；  
  - 新密码长度与复杂度满足规则（长度 ≥ 8，且同时包含字母和数字，与注册规则一致）；  
  - 确认新密码与新密码一致，否则在字段下提示「两次输入的密码不一致」。

#### 6.2 后端接口：`POST /api/account/password`

- **接口**：`POST /api/account/password`  
- **认证**：需要登录；  
- **请求体**：

```json
{
  "old_password": "string",
  "new_password": "string"
}
```

（`confirm_new_password` 在前端校验即可，不强制上送。）

- **行为**：
  - 验证 `old_password` 与当前用户 `hashed_password` 是否匹配；  
  - 校验 `new_password` 长度与复杂度（长度 ≥ 8，且同时包含字母和数字）；  
  - 通过后更新 `hashed_password`；  
  - 返回成功响应，如：

```json
{ "detail": "密码已更新" }
```

- **错误示例**：

```json
{ "detail": "旧密码不正确", "code": "WRONG_OLD_PASSWORD" }
```

```json
{ "detail": "密码长度至少为 8 位", "code": "WEAK_PASSWORD" }
```

#### 6.3 退出登录行为

- 推荐策略：**由前端完成退出登录逻辑**：
  - 左侧菜单的「退出登录」项或「账户安全」模块中的按钮：  
    - 清除浏览器中存储的 JWT（`localStorage` 或 `sessionStorage`）；  
    - 跳转回首页 `index.html` 或登录页（与全局认证行为保持一致）。  

- 如需保留 `/api/auth/logout` 接口：
  - 可实现为无状态 JWT 环境下的空接口（仅返回 200），前端仍负责清 token；  
  - 具体是否需要此接口可在实现阶段根据中间件/会话机制决定。

---

### 7. 非目标与后续扩展

- 本设计不包括：
  - 修改邮箱流程；  
  - 多因子认证 / 安全设备管理；  
  - 复杂的账号冻结/解冻流程。

- 后续如需扩展：
  - 可在 `user_profiles` 中增加更多字段（如年级、专业等）；  
  - 在「账户安全」中增加登录历史、安全通知等模块；  
  - 这些扩展不影响当前接口约定，可在本设计基础上增量演进。

