# 批改作业加入错题时附带题目内容

> 设计日期：2026-03-07  
> **状态：已完成**（2026-03-07）  
> 问题：从批改作业页「加入错题集」时，只保存了 AI 评语，未保存题目。  
> 方案：由批改接口在每题结果中增加「题目摘要/题干」字段，前端加入错题时一并提交。

---

## 1. 目标

- 从批改作业页加入错题时，错题记录中除评语（`answer_text`）外，应包含**题目内容**（`question_text`）。
- 题目内容由**批改接口**在调用视觉模型时一并要求返回：模型对每道题除给出 correct/comment 外，还需给出该题的题目摘要或题干（从图片中识别或概括，一两句话即可）。

---

## 2. 后端变更

### 2.1 Schema：`QuestionResult` 增加 `question_text`

- **文件**：`app/schemas/homework.py`
- **变更**：在 `QuestionResult` 中新增字段 `question_text: str = ""`（默认空字符串，兼容未返回该字段的旧响应或解析失败）。
- 含义：该道题从图片中识别/概括出的题目摘要或题干，供错题集展示用。

### 2.2 批改接口 prompt（`POST /api/homework/grade/images`）

- **文件**：`app/routers/homework.py`
- **变更**：在发给视觉模型的 prompt 中，将「数组中每个元素包含三个字段」改为**四个字段**：
  - `question_index`（题目编号，从 1 开始的整数）
  - `correct`（布尔值）
  - `comment`（简短中文评语）
  - `question_text`（本道题的题目摘要或题干，从图片中识别或概括，一两句话即可，用于错题记录）
- 解析 JSON 后构造 `QuestionResult` 时，从每项取 `question_text`，若无则用空字符串。

### 2.3 文本批改接口（可选）

- `POST /api/homework/grade`（纯文本作业）当前也返回 `QuestionResult` 列表，若希望从该入口加入错题时也有题目，可同样在 prompt 中要求模型返回每题的 `question_text`（从用户提交的 content 中对应题目文本截取或概括），并在 `QuestionResult` 中使用同一字段。本设计**不强制**文本批改也返回 question_text，实现时可与图片批改保持一致。

---

## 3. 前端变更

### 3.1 批改作业页 homework.html

- **加入错题**：调用 `POST /api/wrong-questions` 时，请求体中 `question_text` 不再传空字符串，改为传当前题的题目内容：`question_text: q.question_text ?? ''`（`q` 为 `currentResults[idx]`，即该题对应的 `QuestionResult`，已含后端返回的 `question_text`）。
- **question_summary**：可继续使用「第 N 题：评语前 80 字」，或改为「第 N 题：题目前 80 字」等，与产品约定一致即可；本设计不强制修改 summary 规则。

---

## 4. 验收

- 批改作业（图片）后，每题结果中均有 `question_text`（模型返回）；点击「加入错题集」后，错题集中该条记录的题目内容与批改结果中的题目摘要一致。
- 若模型某题未返回 `question_text` 或返回空，后端不报错（默认 `""`），前端传空字符串，错题集中题目为空，评语仍保留。

---

## 附录：实现 Prompt（供代码修改 AI 执行）

将以下整段复制给负责实现的 AI 使用：

---

**【任务】批改作业加入错题时附带题目内容**

**设计依据**：`docs/plans/2026-03-07-homework-question-text-design.md`。

**要求**：

1. **后端 Schema**（`app/schemas/homework.py`）  
   - 在 `QuestionResult` 中新增字段：`question_text: str = ""`（该道题的题目摘要/题干，从图片识别或概括）。

2. **后端批改接口**（`app/routers/homework.py`）  
   - **图片批改** `POST /api/homework/grade/images`：修改发给视觉模型的 prompt，要求返回的 JSON 数组中每个元素包含**四个**字段：`question_index`、`correct`、`comment`、`question_text`（本道题的题目摘要或题干，从图片中识别或概括，一两句话即可）。解析后构造 `QuestionResult` 时从每项读取 `question_text`，若无则用 `""`。  
   - **文本批改** `POST /api/homework/grade`（可选）：若希望一致，同样在 prompt 中要求每题返回 `question_text`，并在 `QuestionResult` 中使用。

3. **前端**（`static/homework.html`）  
   - 在 `addQuestionToWrong(idx)` 中，调用 `POST /api/wrong-questions` 时，请求体里的 `question_text` 改为传当前题的题目：`question_text: (currentResults[idx].question_text ?? '')`，不再传固定空字符串。

4. **验收**  
   - 批改图片作业后加入错题，错题集中该条应同时有题目（question_text）与评语（answer_text）；若某题模型未返回 question_text，则不报错且题目为空。

---

## 5. 实现记录

- **Schema**：`app/schemas/homework.py` 中 `QuestionResult` 已增加 `question_text: str = ""`。
- **图片批改** `POST /api/homework/grade/images`：prompt 要求四字段，解析时 `question_text` 缺失则用 `""`。
- **文本批改** `POST /api/homework/grade`：同上，与图片批改保持一致。
- **前端**：`static/homework.html` 中 `addQuestionToWrong(idx)` 已改为 `question_text: (q.question_text ?? '')`。
- **Prompt 加强**：为促使模型稳定返回题目摘要，prompt 已改为「对每题三件事（判断对错、评语、题干填入 question_text）」+ 带 `question_text` 的 JSON 示例 + 结尾再次强调「每条必须包含 question_text」。
