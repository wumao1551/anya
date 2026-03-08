# 全站 AI 内容 Markdown + LaTeX 渲染设计

> 设计日期：2026-03-07  
> 范围：所有展示 AI 生成内容或可能含公式的页面，统一通过公共脚本渲染  
> 依据：头脑风暴确认 — 范围 B（首页、搜题、批改、错题集、计划页），实现方式 B（公共脚本）

---

## 1. 目标与原则

- **统一体验**：凡展示「AI 回复、解析、评语、计划任务文案」等可能含 Markdown/公式的区块，均使用 Markdown + LaTeX 渲染，与 chat/search 一致。
- **公共脚本**：新增 `static/js/render-markdown-math.js`，依赖全局 `marked` 与 `katex`（含 auto-render），暴露统一 API，各页引入 CDN 后引用该脚本并调用。
- **降级**：若脚本未加载或解析/渲染抛错，回退为纯文本（escape 后展示）。

---

## 2. 公共脚本

### 2.1 路径与依赖

- **路径**：`static/js/render-markdown-math.js`
- **依赖**（由各页在脚本前通过 CDN 注入到全局）：
  - `marked`（建议 11.1.1）
  - `katex.min.js` + `katex.min.css`
  - `katex/contrib/auto-render.min.js`（提供 `renderMathInElement`）

### 2.2 API

- **`window.renderMarkdownWithMath(container, text)`**
  - `container`：DOM 元素（如 `div`），将作为渲染结果的容器。
  - `text`：字符串，可能含 Markdown 与 LaTeX（`$...$` 行内、`$$...$$` 块级）。
  - 行为：先清空 `container`；若 `text` 为空则返回；否则 `marked.parse(text)` 得到 HTML，写入 `container.innerHTML`，再对 `container` 调用 `renderMathInElement`（delimiters 与 chat/search 一致：`$$` 块级、`$` 行内）。若 `marked` 或 `renderMathInElement` 不存在或抛错，则回退为 `container.textContent = text`（或先 escape 再 `innerHTML`，避免 XSS）。
- **可选**：脚本内可设置 `marked.setOptions({ gfm: true })`，与现有页面一致。

### 2.3 公式 delimiters

- 与 chat/search 一致：
  - `$$ ... $$`：display 模式（块级）；
  - `$ ... $`：inline 模式。

---

## 3. 各页改动

### 3.1 首页 index.html

- **位置**：聊天卡片中 AI 助手回复的展示。
- **现状**：`updateLastAssistantMessage` 内使用 `contentEl.textContent = content`，纯文本。
- **改动**：在 `<head>` 或 body 底部先引入 marked、katex、auto-render 的 CDN，再引入 `render-markdown-math.js`。在 `updateLastAssistantMessage` 中改为：将 `content` 交给 `renderMarkdownWithMath(contentEl, content)`（或先清空 contentEl 再调用）。流式逐字追加时，若仍为「先追加文本再一次性渲染」，可在流结束后调用一次 `renderMarkdownWithMath`；若为边追加边更新 DOM，需在每次更新后对同一容器调用一次渲染（注意性能）。
- **CDN**：与 search/chat 一致，例如 `marked@11.1.1`、`katex@0.16.9`。

### 3.2 拍照搜题 search.html

- **现状**：已引入 marked、katex、auto-render，并有本地 `renderAnswer(container, text)` 实现相同逻辑。
- **改动**：改为引用公共脚本 `render-markdown-math.js`（并保留 CDN 引入），`renderAnswer` 内改为调用 `renderMarkdownWithMath(container, text)`，删除本页内重复的 marked/KaTeX 调用逻辑，保持行为一致。

### 3.3 批改作业 homework.html

- **位置**：批改结果列表中每题的「评语」区域（`.question-comment`）。
- **现状**：`card.innerHTML = ... + '<div class="question-comment">' + escapeHtml(q.comment || '') + '</div>'`，纯文本。
- **改动**：在页面中引入 CDN + `render-markdown-math.js`。生成卡片时，评语区域先设为空容器（如 `<div class="question-comment"></div>`），在 `listEl.appendChild(card)` 之后，对该容器调用 `renderMarkdownWithMath(commentEl, q.comment || '')`。

### 3.4 错题集 wrong-questions.html

- **位置**：展开详情中的「AI 解析 / 评语」区块。
- **现状**：`escapeHtml(aiContent)` 纯文本展示。
- **改动**：引入 CDN + `render-markdown-math.js`。详情中该区块改为空容器（如 `<div class="detail-content markdown-body"></div>`），在插入 DOM 后对该容器调用 `renderMarkdownWithMath(el, item.answer_text || item.question_summary || '')`。

### 3.5 计划页 plans.html

- **位置 1**：当日任务列表（日历/任务列表）中每条任务的**展示文案**（只读的 `task.content`）。
- **现状**：`<span class="task-content">${escapeHtml(task.content)}</span>`。
- **改动**：引入 CDN + `render-markdown-math.js`。任务行内改为占位容器（如 `<span class="task-content"></span>`），append 后对该 span 调用 `renderMarkdownWithMath(span, task.content)`。若任务为可编辑输入框，则输入框内保持纯文本，不渲染。
- **位置 2**：AI 生成预览弹窗中的任务为可编辑 `<input>`，保持当前 `escapeHtml` 或纯文本即可，不要求公式渲染。

---

## 4. CDN 与样式

- **版本**：与现有 search/chat 一致（marked 11.1.1，katex 0.16.9），避免行为不一致。
- **样式**：各页若需与 chat 一致的公式字号，可增加 `.katex { font-size: 1.1em; }` 等（按需）；katex.min.css 已在 chat/search 使用，引入同一 CDN 即可。

---

## 5. 错误处理与安全

- 公共脚本内：`marked.parse` 或 `renderMathInElement` 抛错时，捕获后回退为仅展示纯文本（对 `text` 做 escape 再写入容器，避免 XSS）。
- 不信任的用户输入若未经验证即传入 `renderMarkdownWithMath`，需依赖 marked 的默认转义；若有 XSS 顾虑，可在脚本内对输入做白名单或额外转义，本设计暂不强制。

---

## 6. 验收要点

- 首页：聊天卡片 AI 回复含 `$...$` 或 `$$...$$` 时，正确显示为公式。
- 搜题页：解析结果仍与现有一致，且使用公共脚本后行为不变。
- 批改页：每题评语含公式或 Markdown 时，正确渲染。
- 错题集：详情中解析/评语含公式或 Markdown 时，正确渲染。
- 计划页：当日任务列表中任务文案含公式或 Markdown 时，正确渲染；预览弹窗内可编辑任务保持纯文本即可。
- 任意页在 marked 或 katex 未加载/报错时，不报错且降级为纯文本展示。

---

## 附录：实现 Prompt（供代码修改 AI 执行）

将以下整段复制给负责实现的 AI 使用：

---

**【任务】全站 AI 内容 Markdown + LaTeX 渲染（公共脚本 + 各页接入）**

**设计依据**：`docs/plans/2026-03-07-latex-render-design.md`。

**要求**：

1. **新增公共脚本 `static/js/render-markdown-math.js`**
   - 依赖全局 `marked`、`renderMathInElement`（katex auto-render）。提供 `window.renderMarkdownWithMath(container, text)`：对 `container`（DOM 元素）先清空，再 `marked.parse(text)` 得到 HTML 写入 `container.innerHTML`，再对 `container` 调用 `renderMathInElement`，delimiters 为 `$$`（display）与 `$`（inline）。若 `marked`/`renderMathInElement` 不存在或抛错，回退为安全展示纯文本（escape 后写入）。
   - 脚本内可设置 `marked.setOptions({ gfm: true })`。

2. **首页 index.html**
   - 在合适位置引入 CDN：marked@11.1.1、katex@0.16.9（katex.min.js + katex.min.css + contrib/auto-render.min.js），再引入 `static/js/render-markdown-math.js`。
   - 聊天卡片中更新 AI 回复时，不再使用 `contentEl.textContent = content`，改为调用 `renderMarkdownWithMath(contentEl, content)`（在流式结束后或每次更新后调用，确保有 DOM 容器）。

3. **拍照搜题 search.html**
   - 保留现有 CDN 引入；增加对 `static/js/render-markdown-math.js` 的引用。将本页 `renderAnswer` 内对 marked 与 `renderMathInElement` 的调用改为调用 `renderMarkdownWithMath(container, text)`。

4. **批改作业 homework.html**
   - 引入 CDN（同上）+ `render-markdown-math.js`。批改结果列表每题评语：不再用 `escapeHtml(q.comment)` 拼进 innerHTML，改为占位容器（如 `<div class="question-comment"></div>`），在卡片 append 后对该 div 调用 `renderMarkdownWithMath(div, q.comment || '')`。

5. **错题集 wrong-questions.html**
   - 引入 CDN + `render-markdown-math.js`。展开详情中「AI 解析/评语」区块：改为空容器，在插入 DOM 后对该容器调用 `renderMarkdownWithMath(el, item.answer_text || item.question_summary || '')`。

6. **计划页 plans.html**
   - 引入 CDN + `render-markdown-math.js`。当日任务列表中每条任务的展示文案（`task.content`）：由 `<span class="task-content">` 内 escapeHtml 改为占位容器，append 后调用 `renderMarkdownWithMath(span, task.content)`。AI 预览弹窗内可编辑 input 保持纯文本，无需渲染。

7. **验收**
   - 各页含 `$...$` 或 `$$...$$` 的 AI 内容正确显示为公式；脚本缺失或报错时降级为纯文本且不抛错。
