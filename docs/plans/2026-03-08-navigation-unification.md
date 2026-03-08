## 个人中心导航栏统一设计

> 设计日期：2026-03-08
> 页面：`static/account.html`
> 目标：统一个人中心页面的导航栏与其他页面风格

---

## 1. 当前问题
个人中心页面导航栏与其他页面存在以下差异：

### 1.1 品牌显示不一致
- **其他页面**：`∫ 高数学习 AI 平台` + 描述文字
- **个人中心**：`G 高数学习 AI`（无描述）

### 1.2 导航链接不完整
- **其他页面**：包含所有功能模块（首页、计划、拍照搜题、批改作业、资料、错题集、收藏、管理）
- **个人中心**：只有4个简化链接（首页、AI 聊天、学习计划、个人中心）

### 1.3 缺少用户区域
- **其他页面**：有完整的用户下拉菜单、登录/注册按钮
- **个人中心**：没有任何用户相关控件

### 1.4 缺少移动端支持
- **其他页面**：有完整的移动端导航菜单
- **个人中心**：无移动端导航

---

## 2. 修改方案

### 2.1 品牌显示统一
将个人中心页面的品牌区域改为与其他页面完全一致：
```html
<a href="/static/index.html" class="brand">
  <div class="brand-icon">∫</div>
  <div class="brand-text">
    <span class="brand-title">高数学习 AI 平台</span>
    <span class="brand-tagline">提问、刷题、批改、计划与复盘的一站式助手</span>
  </div>
</a>
```

### 2.2 导航链接扩展
添加与其他页面相同的完整导航链接：
```html
<nav class="main-nav">
  <a href="/static/index.html" class="nav-link">首页</a>
  <a href="/static/plans.html" class="nav-link">计划</a>
  <a href="/static/search.html" class="nav-link">拍照搜题</a>
  <a href="/static/homework.html" class="nav-link">批改作业</a>
  <a href="/static/materials.html" class="nav-link">资料</a>
  <a href="/static/wrong-questions.html" class="nav-link">错题集</a>
  <a href="/static/favorites.html" class="nav-link">收藏</a>
  <a href="/static/admin-materials.html" class="nav-link hidden" id="nav-admin">管理</a>
</nav>
```

### 2.3 用户区域添加
添加简化的用户下拉菜单（只有个人中心和退出登录）：
```html
<div class="user-area">
  <!-- Mobile Nav Toggle -->
  <button class="mobile-nav-toggle" id="mobile-nav-toggle" aria-label="菜单">
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <path d="M3 12h18M3 6h18M3 18h18"/>
    </svg>
  </button>

  <!-- Theme Toggle Button -->
  <button class="theme-toggle" id="theme-toggle" aria-label="切换主题">
    <svg class="theme-icon-sun" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <circle cx="12" cy="12" r="5"/>
      <path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/>
    </svg>
    <svg class="theme-icon-moon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
    </svg>
  </button>

  <!-- Logged In -->
  <div id="user-dropdown" class="user-dropdown">
    <div class="user-trigger" id="user-trigger">
      <div class="user-avatar" id="user-avatar">U</div>
      <span class="user-name" id="user-name">用户</span>
      <span class="dropdown-arrow">▼</span>
    </div>
    <div class="dropdown-menu">
      <a href="/static/account.html" class="dropdown-item">
        <span>👤</span> 个人中心
      </a>
      <div class="dropdown-divider"></div>
      <div class="dropdown-item" id="logout-btn">
        <span>🚪</span> 退出登录
      </div>
    </div>
  </div>
</div>
```

### 2.4 移动端导航菜单
添加移动端导航菜单：
```html
<!-- Mobile Navigation -->
<nav class="mobile-nav" id="mobile-nav">
  <div class="mobile-nav-links">
    <a href="/static/index.html" class="mobile-nav-link">首页</a>
    <a href="/static/plans.html" class="mobile-nav-link">计划</a>
    <a href="/static/search.html" class="mobile-nav-link">拍照搜题</a>
    <a href="/static/homework.html" class="mobile-nav-link">批改作业</a>
    <a href="/static/materials.html" class="mobile-nav-link">资料</a>
    <a href="/static/wrong-questions.html" class="mobile-nav-link">错题集</a>
    <a href="/static/favorites.html" class="mobile-nav-link">收藏</a>
  </div>
</nav>
```

---

## 3. CSS 样式统一
需要添加其他页面已有的所有导航栏相关样式：

### 3.1 品牌样式
```css
.brand-text {
  display: flex;
  flex-direction: column;
}

.brand-title {
  font-size: 16px;
  font-weight: 600;
}

.brand-tagline {
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.2;
}
```

### 3.2 导航链接样式
```css
.main-nav {
  display: none;
  align-items: center;
  gap: 4px;
}

@media (min-width: 1024px) {
  .main-nav {
    display: flex;
  }
}

.nav-link {
  padding: 8px 14px;
  border-radius: var(--radius-full);
  font-size: 14px;
  color: var(--text-secondary);
  transition: all 0.2s;
}

.nav-link:hover {
  color: var(--text-primary);
  background: var(--bg-tertiary);
}

.nav-link.active {
  color: var(--accent);
  background: var(--accent-soft);
}
```

### 3.3 用户区域样式
```css
.user-area {
  display: flex;
  align-items: center;
  gap: 12px;
}

.user-dropdown {
  position: relative;
}

.user-trigger {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: var(--radius-full);
  cursor: pointer;
  transition: all 0.2s;
}

.user-trigger:hover {
  background: var(--bg-tertiary);
}

.user-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--accent);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
  color: white;
}

.dropdown-menu {
  position: absolute;
  top: 100%;
  right: 0;
  min-width: 160px;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow);
  z-index: 1000;
  opacity: 0;
  visibility: hidden;
  transform: translateY(-8px);
  transition: all 0.2s;
}

.user-dropdown.open .dropdown-menu {
  opacity: 1;
  visibility: visible;
  transform: translateY(0);
}
```

### 3.4 移动端样式
```css
.mobile-nav-toggle {
  display: flex;
  padding: 8px;
  border-radius: var(--radius-sm);
  background: transparent;
  border: none;
  color: var(--text-secondary);
  cursor: pointer;
}

@media (min-width: 1024px) {
  .mobile-nav-toggle {
    display: none;
  }
}

.mobile-nav {
  display: none;
  position: fixed;
  top: 64px;
  left: 0;
  right: 0;
  background: var(--bg-primary);
  border-bottom: 1px solid var(--border);
  padding: 16px;
  z-index: 99;
}

.mobile-nav.open {
  display: block;
}

.mobile-nav-links {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.mobile-nav-link {
  padding: 12px 16px;
  border-radius: var(--radius-md);
  font-size: 15px;
  color: var(--text-secondary);
}

.mobile-nav-link:hover,
.mobile-nav-link.active {
  background: var(--bg-tertiary);
  color: var(--text-primary);
}
```

---

## 4. JavaScript 功能统一
需要添加其他页面已有的所有导航栏相关功能：

### 4.1 用户状态管理
```javascript
// 用户状态检查和显示
async function checkAuthStatus() {
  try {
    const res = await fetch('/api/auth/me');
    if (res.ok) {
      const user = await res.json();
      showLoggedInState(user);
    } else {
      showLoggedOutState();
    }
  } catch (e) {
    showLoggedOutState();
  }
}

// 显示已登录状态
function showLoggedInState(user) {
  document.getElementById('auth-buttons').classList.add('hidden');
  document.getElementById('user-dropdown').classList.remove('hidden');

  const avatar = document.getElementById('user-avatar');
  const name = document.getElementById('user-name');
  name.textContent = user.username || '用户';

  // 处理头像显示
  const initial = (user.username || 'U').charAt(0).toUpperCase();
  avatar.textContent = '';
  avatar.querySelectorAll('img').forEach(i => i.remove());
  if (user.avatar_url) {
    const img = document.createElement('img');
    img.src = user.avatar_url;
    img.alt = '';
    img.style.cssText = 'width:100%;height:100%;object-fit:cover;border-radius:50%;display:block';
    img.onerror = function() { this.remove(); avatar.textContent = initial; };
    avatar.appendChild(img);
  } else {
    avatar.textContent = initial;
  }

  // 管理员权限检查
  if (user.is_admin) {
    document.getElementById('nav-admin')?.classList.remove('hidden');
  }
}

// 显示未登录状态
function showLoggedOutState() {
  document.getElementById('auth-buttons').classList.remove('hidden');
  document.getElementById('user-dropdown').classList.add('hidden');
  document.getElementById('nav-admin')?.classList.add('hidden');
}

// 退出登录
function logout() {
  localStorage.removeItem('token');
  showLoggedOutState();
  // 重定向到首页或其他页面
  window.location.href = '/static/index.html';
}
```

### 4.2 下拉菜单交互
```javascript
// 用户下拉菜单切换
document.getElementById('user-trigger').addEventListener('click', (e) => {
  e.stopPropagation();
  document.getElementById('user-dropdown').classList.toggle('open');
});

// 点击其他地方关闭下拉菜单
document.addEventListener('click', () => {
  document.getElementById('user-dropdown').classList.remove('open');
});

// 退出登录按钮
document.getElementById('logout-btn').addEventListener('click', logout);
```

### 4.3 移动端导航
```javascript
// 移动端导航切换
document.getElementById('mobile-nav-toggle').addEventListener('click', () => {
  document.getElementById('mobile-nav').classList.toggle('open');
});
```

---

## 5. 初始化流程
在页面加载时执行：
```javascript
document.addEventListener('DOMContentLoaded', () => {
  checkAuthStatus();
  // ... 其他现有初始化代码 ...
});
```

---

## 6. 主题切换功能

### 6.1 功能说明
- 添加深色/浅色模式切换功能
- 使用太阳/月亮图标切换
- 默认为浅色模式
- 主题设置保存在用户配置中（后端持久化，跨设备同步）

### 6.2 CSS 样式
```css
/* Theme Toggle Button */
.theme-toggle {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: var(--radius-full);
  background: transparent;
  border: none;
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.2s;
}

.theme-toggle:hover {
  background: var(--bg-tertiary);
  color: var(--text-primary);
}

.theme-toggle svg {
  transition: opacity 0.3s;
}

/* 浅色模式显示太阳图标 */
[data-theme="light"] .theme-icon-sun {
  display: block;
}

[data-theme="light"] .theme-icon-moon {
  display: none;
}

/* 深色模式显示月亮图标 */
[data-theme="dark"] .theme-icon-sun {
  display: none;
}

[data-theme="dark"] .theme-icon-moon {
  display: block;
}

/* 浅色模式变量覆盖 */
[data-theme="light"] {
  --bg-primary: #ffffff;
  --bg-secondary: #f8fafc;
  --bg-tertiary: #e2e8f0;
  --bg-card: rgba(248, 250, 252, 0.95);
  --text-primary: #1e293b;
  --text-secondary: #64748b;
  --text-muted: #94a3b8;
  --border: rgba(100, 116, 139, 0.2);
  --border-light: rgba(100, 116, 139, 0.1);
  --shadow: 0 4px 24px rgba(0, 0, 0, 0.1);
}

body[data-theme="light"] {
  background: linear-gradient(135deg, #ffffff 0%, #f8fafc 50%, #ffffff 100%);
}
```

### 6.3 JavaScript 功能
```javascript
// 主题切换功能
function initTheme() {
  // 从用户配置加载主题设置（如果已登录）
  // 否则从 localStorage 加载
  loadUserTheme();
}

async function loadUserTheme() {
  try {
    const res = await fetch('/api/account/preferences/theme', {
      headers: authHeaders()
    });
    if (res.ok) {
      const data = await res.json();
      applyTheme(data.theme || 'light');
    } else {
      // 用户未登录或获取失败，从 localStorage 加载
      const savedTheme = localStorage.getItem('theme') || 'light';
      applyTheme(savedTheme);
    }
  } catch (e) {
    // 加载失败，从 localStorage 加载
    const savedTheme = localStorage.getItem('theme') || 'light';
    applyTheme(savedTheme);
  }
}

function applyTheme(theme) {
  document.body.setAttribute('data-theme', theme);
  localStorage.setItem('theme', theme);
}

function toggleTheme() {
  const currentTheme = document.body.getAttribute('data-theme') || 'light';
  const newTheme = currentTheme === 'light' ? 'dark' : 'light';
  applyTheme(newTheme);

  // 如果用户已登录，保存到用户配置
  saveUserTheme(newTheme);
}

async function saveUserTheme(theme) {
  try {
    await fetch('/api/account/preferences/theme', {
      method: 'PUT',
      headers: { ...authHeaders(), 'Content-Type': 'application/json' },
      body: JSON.stringify({ theme })
    });
  } catch (e) {
    console.error('Failed to save theme preference:', e);
  }
}

// 主题切换按钮事件绑定
document.getElementById('theme-toggle')?.addEventListener('click', toggleTheme);
```

---

## 7. 后端 API

### 7.1 新增 API 端点
需要新增以下 API 端点来支持主题设置的用户配置持久化：

#### GET /api/account/preferences/theme
获取用户主题设置

**响应：**
```json
{
  "theme": "light" | "dark"
}
```

#### PUT /api/account/preferences/theme
更新用户主题设置

**请求：**
```json
{
  "theme": "light" | "dark"
}
```

**响应：**
```json
{
  "success": true
}
```

### 7.2 数据库模型
需要在 User 模型或 UserProfile 模型中添加 `theme` 字段：
```python
# app/models/user_profile.py
theme: str = "light"  # 默认为浅色模式
```

---

## 8. 注意事项
- 需要确保所有新增的CSS类名与现有样式一致
- JavaScript功能需要与现有代码整合，避免重复定义
- 移动端导航需要测试响应式效果
- 用户状态管理需要与现有的认证系统兼容
- 主题切换功能需要在所有页面同步支持
- 浅色模式需要完善所有页面的样式适配