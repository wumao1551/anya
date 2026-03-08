# 错题集：保存内容与页面细节设计

> 设计日期：2026-03-07  
> 范围：添加错题时保存的内容（快照 + 图片入库）、错题集页面展示与排序  
> 依据：头脑风暴确认 — 快照策略 B、图片 BLOB ≤2MB、独立列存解析/题目、页面不展示来源与缩略图、详情 Markdown+LaTeX、仅时间正/逆序

---

## 1. 目标与原则

- **添加时快照**：加入错题时即将「题目全文、解析/评语全文、题目图片」写入错题表，不依赖原搜题/批改记录是否仍存在。
- **图片存库**：图片以 BLOB 存入数据库，单张上限 2MB；批改来源可无图（NULL）。
- **页面**：列表不展示来源标签与缩略图；详情用 Markdown + LaTeX 渲染；仅支持按时间正/逆序；操作与分页保持现状。

---

## 2. 数据模型变更

### 2.1 `wrong_questions` 表新增字段

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `answer_text` | TEXT | 可空 | 解析/评语全文（搜题=AI 解析，批改=该题评语） |
| `question_text` | TEXT | 可空 | 题目/题干全文（用户补充说明或批改题目文字） |
| `image_data` | BLOB | 可空 | 题目图片二进制；仅当有图时写入，单条 ≤2MB |
| `image_content_type` | VARCHAR(64) | 可空 | 如 `image/jpeg`、`image/png`，用于响应 Content-Type |

- 保留现有字段：`user_id`, `source`, `source_id`, `question_summary`, `detail_json`, `reviewed`, `notes`, `created_at`。
- `source` / `source_id` 仍用于区分来源与可选关联，但详情展示**不再依赖** SearchRecord/HomeworkRecord 的联表查询，以本表快照为准。

### 2.2 迁移与兼容

- 已有错题：新字段为 NULL；列表/详情展示时，若 `answer_text` 为空可回退到原逻辑（如 source=search 时查 SearchRecord 的 answer_text），或仅展示 question_summary / detail_json，实现阶段二选一或兼容过渡。
- 新建错题：加入时必须写入 `question_summary`；有则写入 `answer_text`、`question_text`、`image_data`、`image_content_type`。

---

## 3. 接口变更

### 3.1 POST `/api/wrong-questions`（添加错题）

- **请求**：
  - 现有：`source`, `source_id`, `question_summary`, `detail_json`（可选），JSON body。
  - 扩展：支持 **multipart/form-data**，以便同时上传图片；或沿用 JSON 且 `image_base64` + `image_content_type` 放 body（实现择一）。
  - 建议：**multipart**，字段：`source`, `source_id`, `question_summary`, `answer_text`（可选）, `question_text`（可选）, `detail_json`（可选）, `file`（可选，题目图片）。后端校验 `file` 存在时大小 ≤2MB、类型为 image/*，写入 BLOB 与 content_type。
- **行为**：
  - 仍调用 `_ensure_source_record_belongs_to_user`（source_id 非 0 时）；若 source=homework 且 source_id=0，不校验作业记录。
  - 写入 `answer_text`、`question_text`、`image_data`、`image_content_type`（有图时）；无图时 image 相关为 NULL。

### 3.2 GET `/api/wrong-questions`（列表）

- **响应**：
  - 每条**不再**联表查 SearchRecord 取 `image_path`、`answer_text`；改为返回本表字段：`answer_text`, `question_text`（用于详情展开），**不返回** `image_data`（体积大）。
  - 保留：`id`, `source`, `source_id`, `question_summary`, `detail_json`, `reviewed`, `notes`, `created_at`；新增：`answer_text`, `question_text`，以及 `has_image`（布尔，表示是否有 `image_data`，便于详情是否渲染 `<img src=".../image">`）；移除或弃用：`image_path`。若前端需在详情中展示图片，通过 3.4 的图片接口获取。

### 3.3 排序（列表）

- **查询参数**：`order=asc` | `order=desc`（可选，默认 `desc`），按 `created_at` 排序。
- 实现：GET 列表时支持 `order`，SQL `order_by(WrongQuestion.created_at.asc()|desc())`。

### 3.4 GET `/api/wrong-questions/{id}/image`（图片，新增）

- **用途**：详情展开时，若有图，前端 `<img src="/api/wrong-questions/123/image">` 加载。
- **认证**：需登录，且该错题属于当前用户。
- **响应**：200 返回二进制 body，`Content-Type` 为保存时的 `image_content_type`（如 `image/jpeg`）；若无图或错题不存在/非本人，返回 404。

---

## 4. 前端：搜题页 / 批改页「加入错题集」

- **拍照搜题**（search.html）：
  - 加入时提交：`source=search`, `source_id=record_id`, `question_summary`（如解析前 50 字或标题）, `answer_text`=本次解析全文, `question_text`=用户补充说明（若有）, 以及**题目图片**（当前结果对应的那张图，multipart 或 base64 二选一与后端约定一致）。
  - 图片即当前上传的 file 或结果区展示用的同一张图，大小需 ≤2MB（超出时可前端压缩或提示）。
- **批改作业**（homework.html）：
  - 加入时提交：`source=homework`, `source_id=0`, `question_summary`（如「第 2 题：评语前 80 字」）, `answer_text`=该题评语全文, `question_text`=该题题干若后端有返回（否则空）, **不传图片**（image_data 为 NULL）。

---

## 5. 错题集页面（wrong-questions.html）细节

### 5.1 列表（未展开）

- **展示**：题目摘要（`question_summary`）、创建时间、复习状态小圆点（灰/绿）；**不展示**来源标签、不展示缩略图。
- **排序**：页面提供「按时间正序 / 逆序」切换（如下拉或两个链接）；调用 GET 列表时带 `order=asc` 或 `order=desc`，默认逆序（最新在前）。

### 5.2 详情（展开）

- **题目内容**：优先展示 `question_text`，为空时用 `question_summary`。
- **AI 解析 / 评语**：展示 `answer_text`，使用 **Markdown + LaTeX** 渲染（与搜题页一致，如引入 marked + KaTeX），不再纯文本 escapeHtml。
- **原图**：若有图（后端列表项可带 `has_image` 布尔或详情请求再取），`<img src="/api/wrong-questions/{id}/image" alt="题目图片">`，不依赖 `/static/...` 路径。
- **用户备注、删除、标记已复习**：保持现有交互与接口（PUT/DELETE）。

### 5.3 分页与操作

- 分页：保持当前每页条数（如 20）与「上一页 / 下一页」逻辑。
- 操作：删除二次确认、标记已复习、保存备注，无需更改。

---

## 6. 非目标与后续

- 本设计不包含：来源筛选、复习状态筛选、多图、视频、题目分类标签。
- 后续可扩展：错题导出、复习提醒、统计「未复习数量」等。

---

## 7. 验收要点

- 从搜题页加入错题：该条含 `answer_text`、`question_text`、`image_data`（≤2MB），列表与详情不查 SearchRecord 即可展示完整内容；详情图通过 `/api/wrong-questions/{id}/image` 显示。
- 从批改页加入错题：该条含 `answer_text`、`question_text`，`image_data` 为 NULL；详情无图区域不展示或隐藏。
- 错题集列表：无来源标签、无缩略图；支持按时间正/逆序；详情内解析/评语为 Markdown+LaTeX 渲染，图片从新接口加载。
- 旧数据：已有错题新字段为 NULL 时，展示策略（回退到原联表或仅摘要）在实现时统一并注明。

---

## 附录：实现 Prompt（供代码修改 AI 执行）

将以下整段复制给负责实现的 AI 使用：

---

**【任务】按设计文档实现错题集快照与页面调整**

**设计依据**：`docs/plans/2026-03-07-wrong-questions-design.md`（错题集：保存内容与页面细节设计）。

**要求**：

1. **后端 — 数据模型**
   - 在 `wrong_questions` 表新增列：`answer_text`（TEXT 可空）、`question_text`（TEXT 可空）、`image_data`（BLOB 可空）、`image_content_type`（VARCHAR(64) 可空）。单张图片写入时大小 ≤2MB。
   - 在 `app/models/wrong_question.py` 增加对应字段；在 `app/database.py` 的 init_db 中增加迁移逻辑（若列不存在则 ALTER TABLE 添加）。

2. **后端 — 接口**
   - **POST `/api/wrong-questions`**：支持 **multipart/form-data**，字段：`source`, `source_id`, `question_summary`，以及可选 `answer_text`, `question_text`, `detail_json`, `file`（题目图片）。校验 `file` 存在时为 image/* 且 ≤2MB；将图片写入 `image_data`、Content-Type 写入 `image_content_type`；无图时二者为 NULL。仍对 source_id 做 `_ensure_source_record_belongs_to_user`（source=homework 且 source_id=0 时跳过）。请求体若为 JSON（无 file），也支持，便于兼容；实现时至少支持 multipart 带 file。
   - **GET `/api/wrong-questions`**：不再联表 SearchRecord；直接从本表返回 `answer_text`, `question_text`，以及 `has_image`（布尔：`image_data IS NOT NULL`）。移除或弃用对 `image_path` 的返回。支持查询参数 **`order=asc` | `order=desc`**（默认 `desc`），按 `created_at` 排序。
   - **GET `/api/wrong-questions/{id}/image`**（新增）：需登录且错题属于当前用户；若该条有 `image_data`，返回 200，body 为二进制，`Content-Type` 为 `image_content_type`；无图或不存在/非本人返回 404。

3. **后端 — Schema**
   - 更新 `app/schemas/wrong_question.py`：WrongQuestionCreate 支持可选 `answer_text`, `question_text`（POST 若为 JSON）；WrongQuestionResponse 增加 `answer_text`, `question_text`, `has_image`；不再返回 `image_path`。POST 若为 multipart，在 router 中从 Form 与 File 解析后组成本表字段写入。

4. **前端 — 搜题页（search.html）**
   - 「加入错题集」时改为提交 **multipart/form-data**（或与后端约定的方式），包含：`source=search`, `source_id=record_id`, `question_summary`, `answer_text`=本次解析全文, `question_text`=用户补充说明（若有）, `file`=当前题目图片（当前结果对应的图片，需 ≤2MB，超出可压缩或提示）。不再仅传 JSON 且不传图。

5. **前端 — 批改页（homework.html）**
   - 「加入错题集」时提交：`source=homework`, `source_id=0`, `question_summary`（如「第 N 题：评语前 80 字」）, `answer_text`=该题评语全文, `question_text`=该题题干若存在（否则空），**不传 file**。

6. **前端 — 错题集页（wrong-questions.html）**
   - **列表**：仅展示题目摘要、创建时间、复习状态小圆点；不展示来源标签、不展示缩略图。增加「按时间正序 / 逆序」切换，调用 GET 时带 `order=asc` 或 `order=desc`，默认逆序。
   - **详情**：题目内容优先用 `question_text`，为空用 `question_summary`；AI 解析/评语用 **Markdown + LaTeX** 渲染（引入 marked、KaTeX，与 search.html 一致），不再纯文本 escapeHtml。原图：若 `has_image` 为 true，使用 `<img src="/api/wrong-questions/{id}/image" alt="题目图片">`，否则不展示图区。用户备注、删除、标记已复习、分页逻辑保持现状。

7. **兼容与测试**
   - 已有错题新字段为 NULL 时：列表/详情若 `answer_text` 为空，可回退显示 `question_summary` 或原联表逻辑（可选）；`has_image` 为 false 时不请求图片接口。
   - 更新或新增测试：POST 添加带图/无图、GET 列表含 `order`、GET `/{id}/image` 返回 200/404、列表响应含 `has_image` 且无 `image_path`。
