# 高等数学学习 AI Agent

基于 FastAPI 构建的高等数学学习助手后端，集成多模型 AI 对话、拍照搜题、作业批改、学习计划与打卡、错题集、学习资料管理等功能。

## 技术栈

- **后端**：FastAPI（异步、流式响应、OpenAPI）
- **数据库**：SQLite（初期；表结构兼容后续迁移 PostgreSQL）
- **AI**：多模型 Provider（用户级默认 provider + 用户自带 API Key 加密落库）
- **认证**：JWT（Bearer）

## 功能模块

| 模块 | 说明 |
|------|------|
| 认证 | 注册、登录、JWT 鉴权 |
| 模型设置 | 用户默认 provider、API Key 管理（加密存储） |
| AI 聊天 | 流式对话、历史记录 |
| 拍照搜题 | 上传题目图片，AI 解题 |
| 批改作业 | 文本作业批改，逐题对错与评语 |
| 学习计划 | 每日任务、AI 生成计划预览 |
| 打卡 | 基于每日任务完成度的打卡统计 |
| 错题集 | 从搜题/批改加入错题 |
| 学习资料 | 搜索、上传、收藏 |
| 管理后台 | 管理员维护公共学习资料 |

## 环境变量

在项目根目录创建 `.env` 文件，参考 `.env.example`：

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `DATABASE_URL` | 数据库连接字符串 | `sqlite+aiosqlite:///./study.db` |
| `SECRET_KEY` | JWT 签名密钥 | `change-me-in-production` |
| `CREDENTIALS_ENCRYPTION_KEY` | 用户 API Key 加密密钥（Fernet 格式） | 无（必填） |
| `GLM_API_KEY` | 全局 GLM API Key（可选，仅本地开发兼容用） | 无 |

### 生成加密密钥

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## 安装

```bash
# 创建虚拟环境（推荐）
python -m venv .venv

# 激活虚拟环境
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

## 运行

```bash
# 开发模式（热重载）
uvicorn app.main:app --reload

# 生产模式（指定端口）
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

启动后访问：
- 前端入口：http://localhost:8000/static/index.html
- API 文档：http://localhost:8000/docs
- ReDoc：http://localhost:8000/redoc

## 测试

```bash
# 运行全部测试
pytest

# 运行指定测试文件
pytest tests/test_auth_api.py -v

# 查看测试覆盖率（需安装 pytest-cov）
pytest --cov=app tests/
```

## 项目结构

```
studyPlatV2/
├── app/                    # 后端应用
│   ├── main.py             # FastAPI 入口
│   ├── config.py           # 配置
│   ├── database.py         # 数据库连接
│   ├── dependencies.py     # 依赖注入（认证等）
│   ├── models/             # ORM 数据模型
│   ├── schemas/            # Pydantic 请求/响应模型
│   ├── routers/            # API 路由
│   ├── services/           # 业务逻辑（LLM 调用等）
│   └── utils/              # 通用工具
├── static/                 # 前端静态资源
│   └── uploads/            # 用户上传文件
├── tests/                  # 测试
├── docs/                   # 文档
│   ├── architecture.md     # 架构文档
│   └── plans/              # 设计与实现计划
├── requirements.txt        # Python 依赖
└── README.md               # 本文件
```

## 文档

- [架构文档](docs/architecture.md)：技术栈、模块划分、数据表与 API 索引
- [设计计划](docs/plans/)：功能设计与实现计划

## License

MIT
