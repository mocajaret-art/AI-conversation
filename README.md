# 核聚变知识库 RAG 系统

基于 **LangGraph + CrewAI + RAG** 架构的核聚变等离子体物理知识问答系统。支持通用问答与实验规划双管线，集成 FAISS 向量检索与通义千问大模型，提供流式 SSE 输出与完整的前端交互界面。

---
## 快速开始
点击start.bat启动服务，访问 http://127.0.0.1:8000 即可开始使用。




## 功能特性
### 双管线智能问答

| 管线 | 触发条件 | 执行链路 | 耗时 |
|------|----------|----------|------|
| **通用问答** | 默认（非实验类问题） | 文献检索 → 科学撰稿 | ~15s |
| **实验规划** | 包含"设计实验/实验方案/运行参数"等关键词 | 文献检索 → 参数提取 → 参数校验(可重试) → 实验方案生成 | ~50s |

- 参数校验不通过时自动回退重试（最多 2 次），将校验反馈注入提取 Agent 指导改进
- 重试耗尽后降级输出，保证服务可用性

### 五角色 Agent 体系

基于 CrewAI 构建的五个专业 Agent，在 LangGraph 节点内以单 Agent 单 Task 形式执行：

| Agent | 职责 | 自研工具 |
|-------|------|----------|
| **文献检索专家** | 从 FAISS 向量库检索相关文献片段 | `SearchKnowledgeBase` |
| **科学撰稿人** | 基于检索结果撰写专业回答，不相关时拒答 | — |
| **参数提取专家** | 提取 10 项实验参数，输出结构化 JSON | — |
| **参数校验专家** | 校验参数物理可行性（Lawson 判据、Greenwald 极限等） | `ValidateParamRange` |
| **实验方案规划师** | 生成六章完整实验方案 | — |

### 自研工具

- **SearchKnowledgeBase**：封装 Embedding API + FAISS 检索，返回带来源章节和相似度得分的格式化文本
- **ValidateParamRange**：内置 10 项托卡马克参数范围字典，通过模糊键匹配 + 范围检查逐项验证

### 流式 SSE 输出

每完成一个 Agent 后立即通过 Server-Sent Events 推送状态，前端可分段渲染：

```
data: {"type":"status","content":"检索文献中..."}
data: {"type":"status","content":"撰稿中..."}
data: {"type":"token","content":"托卡马克（Tokamak）是一种..."}
data: {"type":"done","content":"..."}
data: [DONE]
```

实验管线额外推送参数提取结果和校验结论。

### 知识库

基于一篇核聚变等离子体物理仿真综述论文（~9000 字），经语义切分 + 向量化（text-embedding-v3, 1024 维）+ FAISS 内积索引，构建 34 条向量的知识库。

### 数据库持久化

- 聊天历史记录（按 session_id 分组查询）
- 工作流执行节点日志（追踪每个 Agent 的执行状态与耗时）
- 上传文档元数据管理

---

## 项目结构

```
├── main.py                  # FastAPI 应用入口
├── build.py                 # 知识库构建脚本
├── chunker.py               # 文本语义切分模块
├── embedding.py             # 通义千问 Embedding API 封装
├── vector_store.py          # FAISS 向量存储与检索
├── requirements.txt         # Python 依赖
├── Dockerfile               # Docker 构建文件
├── docker-compose.yml       # Docker Compose 编排
├── start.bat                # Windows 启动脚本
├── start.ps1                # PowerShell 启动脚本
│
├── api/
│   └── chat.py              # 问答 API 路由（SSE 流式 + 同步）
│
├── base/
│   └── knowledge_base.md    # 核聚变知识库源文件
│
├── crew/
│   ├── agents.py            # CrewAI Agent 定义
│   ├── tasks.py             # CrewAI Task 定义
│   ├── tools.py             # 自定义工具（检索/校验）
│   └── workflow.py          # CrewAI 独立测试入口
│
├── graph/
│   ├── state.py             # LangGraph 共享状态定义
│   ├── nodes.py             # LangGraph 节点实现
│   └── workflow.py          # LangGraph 双管线工作流编排
│
├── db/
│   ├── database.py          # 数据库连接与会话管理
│   ├── models.py            # SQLAlchemy ORM 模型
│   ├── schemas.py           # Pydantic 数据模式
│   ├── crud.py              # 数据库 CRUD 操作
│   └── example_usage.py     # 数据库使用示例
│
├── static/                  # Vue 前端静态文件
│   ├── index.html           # 前端入口
│   ├── _src/                # Vue 源码
│   └── assets/              # 编译后的前端资源
│
└── vector_data/             # 向量数据持久化目录
    ├── index.faiss          # FAISS 索引文件
    └── metadata.pkl         # 向量元数据
```

---



### 环境要求

- Python 3.10+
- PostgreSQL（可选，用于持久化存储）
- 通义千问 API Key（[DashScope](https://dashscope.aliyun.com/)）

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 API Key

在项目根目录创建 `.env` 文件：

```env
DASHSCOPE_API_KEY=your_api_key_here
```

### 3. 构建知识库

```bash
python build.py
```

此脚本将：
1. 读取 `base/knowledge_base.md` 知识库文件
2. 按 Markdown 标题层级语义切分文本
3. 调用通义千问 Embedding API 生成向量
4. 构建 FAISS 索引并保存到 `vector_data/` 目录
5. 执行检索测试验证构建结果

### 4. 启动服务

**Windows（CMD）**：
```bash
start.bat
```

**PowerShell**：
```powershell
.\start.ps1
```

**手动启动**：
```bash
python main.py
```

服务默认运行在 `http://127.0.0.1:8000`，端口被占用时自动递增。

### 5. 访问前端

打开浏览器访问 `http://127.0.0.1:8000` 即可使用 Web 界面进行问答。

---

## API 文档

### 流式问答

```
POST /chat
Content-Type: application/json

{
  "question": "什么是托卡马克装置？"
}
```

响应为 SSE 流（`text/event-stream`），包含 `status`、`token`、`params`、`done`、`error` 等事件类型。

### 同步问答

```
GET /chat/sync?question=什么是托卡马克装置？
POST /chat/sync
Content-Type: application/json

{
  "question": "什么是托卡马克装置？"
}
```

响应格式：

```json
{
  "answer": "托卡马克（Tokamak）是一种...",
  "sources": []
}
```

### 系统状态

```
GET /status
```

返回向量存储状态、数据库连接状态等信息。

### 聊天历史

```
GET /history?session_id=xxx&limit=50
GET /history/sessions?limit=20
```

---

## Docker 部署

```bash
# 构建并启动
docker-compose up -d

# 查看日志
docker-compose logs -f
```

---

## 技术栈

| 组件 | 技术 |
|------|------|
| 框架 | FastAPI |
| 工作流引擎 | LangGraph (StateGraph) |
| 多 Agent 框架 | CrewAI |
| 大模型 | 通义千问 (DashScope) |
| 向量检索 | FAISS (IndexFlatIP) |
| 文本向量化 | text-embedding-v3 (1024维) |
| 数据库 | PostgreSQL + SQLAlchemy (async) |
| 前端 | Vue 3 + Vite |
| 流式输出 | Server-Sent Events (SSE) |

---

## 开发说明

### 知识库更新

编辑 `base/knowledge_base.md` 后重新运行 `python build.py` 即可更新向量索引。

### 添加新文档

1. 将文档放入 `base/` 目录
2. 修改 `chunker.py` 中的读取逻辑以支持新格式
3. 重新构建知识库

### Windows CrewAI 兼容性

CrewAI 1.14 在 Windows 下因 `%LOCALAPPDATA%` 权限问题无法直接导入。系统通过在 `import crewai` 前 monkey-patch 存储路径，将凭证和数据库路径重定向到项目本地目录，零配置化解。

---

## License

MIT
