# kb-mcp-lite 架构全景图

> 基于 v0.11.0 代码库梳理（2026-12-29 更新；初版基于 v0.9.0，2026-10-19），采用 Mermaid 绘制，可在支持 Mermaid 的查看器中直接渲染。

## 1. 系统总体架构

三入口共享单一存储层：MCP（AI 代理第一入口）、CLI（人类开发者）、Web 管理控制台（FastAPI + React SPA，API 可选 Bearer Token 鉴权）。

```mermaid
flowchart TB
    subgraph Entries["入口层（3 个访问面）"]
        MCP["🤖 MCP Server<br/>mcp_server/ 包 + mcp_compat<br/>SDK 双栈 1.x/2.x · stdio<br/>27 tools / 13 resources / 7 prompts"]
        CLI["⌨️ CLI (kb)<br/>cli.py · Click 8.x<br/>28+ 命令 · --json 输出"]
        WEB["🖥️ Web 管理控制台<br/>admin/ · FastAPI + React SPA<br/>静态产物托管于 static/app/<br/>API 可选 Bearer Token 鉴权"]
    end

    subgraph Services["领域服务层"]
        VAULT["vault.py<br/>多 Vault 管理与动态路由"]
        GRAPH["graph_query.py<br/>多跳图谱查询 (BFS)"]
        REL["relations.py<br/>10 种标准关系词汇 + 影响分析"]
        LINKP["link_parser.py<br/>正文引用自动提取 [text](id)"]
        MERGE["merge.py<br/>Markdown 三方智能合并"]
        GUARD["context_guard.py<br/>Git diff → 关联决策/教训"]
        MDIO["md_io.py<br/>Frontmatter 解析 · 批量导入导出"]
        SCHED["scheduler.py<br/>APScheduler 5 个内置任务"]
        WATCH["watcher.py<br/>文件监听（事件/轮询双模式）"]
        WORKER["worker.py + embedder.py<br/>嵌入后台线程 · OpenAI 兼容客户端"]
    end

    subgraph Core["存储抽象层"]
        PROTO["store.py<br/>Store Protocol (PEP 544)"]
        SCHEMA["schema.py<br/>Pydantic v2 强类型模型<br/>Document / Link / 9 种内置类型"]
    end

    subgraph Store["SqliteStore（组合 4 个 Mixin）"]
        SQLITE["store/sqlite.py<br/>主存储 (WAL · 跨线程共享连接)"]
        SEARCHM["store/search.py<br/>FTS5 + vec0 混合检索"]
        EMBM["store/embedding.py<br/>向量 · 相似度 · 去重"]
        VERM["store/versioning.py<br/>历史快照 · Diff · 恢复"]
        MAINT["store/maintenance.py<br/>doctor(含锁/驱动体检) · prune · stats"]
        EMBQ["store/embedding_queue.py<br/>异步嵌入队列状态机"]
        LOCK["concurrency/write_lock.py<br/>flock 跨进程写锁"]
        CONN["store/connection.py<br/>统一连接工厂 (vec0 · 驱动标记)"]
    end

    subgraph DB["SQLite 单文件库（每 Vault 一个 .db）"]
        T1[("documents 表")]
        T2[("FTS5 索引 (BM25)")]
        T3[("FTS5 trigram (模糊)")]
        T4[("vec0 向量虚表")]
        T5[("links 图谱边")]
        T6[("history/snapshots")]
        T7[("audit_log 审计")]
        T8[("embedding_queue")]
        T9[("schedule_history")]
    end

    MCP --> PROTO
    CLI --> PROTO
    WEB --> PROTO
    Entries -.-> Services
    Services --> PROTO
    PROTO --> SCHEMA
    PROTO --> Store
    Store --> DB
```

## 2. 检索管线（多模式混合检索 RAG）

```mermaid
flowchart LR
    Q["查询 query<br/>+ type/tags/vault 过滤"] --> D{mode}
    D -->|lexical 默认| L["FTS5 MATCH<br/>BM25 排序<br/>中英混合优化"]
    D -->|fuzzy| F["FTS5 trigram<br/>容错拼写/缩写"]
    D -->|semantic 需 vec 扩展| S["vec0 余弦相似度<br/>需向量已嵌入"]
    D -->|hybrid 推荐| RRF["RRF 倒数排名融合<br/>rrf_k=60<br/>未装 vec 自动降级"]
    L --> R["reranker.py<br/>Cross-Encoder 重排序（可选）"]
    F --> R
    S --> R
    RRF --> R
    R --> OUT["SearchHit 列表<br/>+ expand_graph 一跳邻居<br/>+ 章节级 Token 保护"]
```

## 3. 异步嵌入管线（写不阻塞、最终一致）

```mermaid
sequenceDiagram
    participant U as 调用方 (MCP/CLI/Web)
    participant S as SqliteStore
    participant Q as embedding_queue 表
    participant W as EmbeddingWorker (后台单线程)
    participant E as OpenAI 兼容 API
    participant V as vec0 虚表

    U->>S: kb_add / kb_update
    S->>Q: 入队 (pending)
    S-->>U: 立即返回（不阻塞）
    loop 后台排空（启动时自动）
        W->>Q: 取 pending → in_progress
        W->>E: POST /v1/embeddings
        E-->>W: 向量
        W->>V: 写入 vec0
        W->>Q: 标记 done
    end
    Note over W,Q: 失败指数退避重试 1s→2s→4s…<br/>最终 failed，可 kb_embed_retry 重排
```

## 4. 数据模型与存储（10 个前向迁移）

```mermaid
erDiagram
    DOCUMENTS ||--o{ LINKS : "from_id / to_id"
    DOCUMENTS ||--o{ HISTORY : "版本快照"
    DOCUMENTS ||--o{ AUDIT_LOG : "操作审计"
    DOCUMENTS ||--o| VEC0 : "语义向量"
    DOCUMENTS ||--o{ EMBEDDING_QUEUE : "嵌入任务"

    DOCUMENTS {
        string id PK "类型前缀/slug，如 dec/use-sqlite"
        string type "9 种内置类型 + 自定义"
        string title
        string body "Markdown"
        json tags
        json aliases "别名 ID"
        string source "Git 跟踪的源文件路径"
        json metadata "强类型结构化元数据"
        string created_at
        string updated_at
        string deleted_at "软删除"
    }
    LINKS {
        string from_id FK
        string to_id FK
        string rel "10 种标准关系，幂等于三元组"
    }
```

迁移脚本（`migrations/0001~0009`，前向-only，启动时自动执行）：

| # | 内容 |
|---|------|
| 0001 | 初始 schema：documents、links、FTS5 |
| 0002 | trigram 模糊索引 |
| 0003 | vec0 向量虚表 |
| 0004 | 版本历史 / 快照 |
| 0005 | aliases 列 |
| 0006 | metadata 列 |
| 0007 | embedding_queue 表 |
| 0008 | schedule_history 表 |
| 0009 | 自定义文档类型 |

## 5. 后台子系统

```mermaid
flowchart TB
    subgraph BG["后台子系统"]
        direction LR
        W1["watcher.py<br/>kb watch<br/>inotify/FSEvents/RDC<br/>或 1s 轮询兜底"]
        W2["worker.py<br/>嵌入后台线程"]
        W3["scheduler.py<br/>APScheduler<br/>失败 3 次自动熔断"]
    end

    GIT["Git 仓库<br/>md/ 纯文本导出"] <-->|智能三方合并<br/>tags/links/metadata 集合并集| W1
    W1 -->|"md 变更实时增量入库"| DB[("SQLite")]
    W3 --> T1["auto-commit · 1h<br/>导出变更到 md/"]
    W3 --> T2["auto-embed · 15min"]
    W3 --> T3["auto-reindex · 6h"]
    W3 --> T4["doctor · 每日"]
    W3 --> T5["prune · 每日"]
```

## 6. 并发模型

| 机制 | 作用 |
|------|------|
| SQLite WAL 模式 | 并发读、串行写 |
| `WriteLock`（flock，`--strict-lock`） | 跨进程写安全 |
| EmbeddingWorker 单后台线程 | 避免嵌入并发冲突 |
| 文件监听事件/轮询双模式 | 跨平台实时同步 |

## 7. 测试与质量

- **43 个测试文件**覆盖：存储、搜索（CJK/模糊/语义）、图谱、合并、监听、调度、多 Vault、MCP 契约/兼容性/E2E、真实 stdio wire、doctor 体检、admin 鉴权、并发写锁、嵌入队列、压测（benchmark 标记，默认 CI 不跑）
- 质量红线：`ruff format/check` + `mypy src/` + `pytest -q`（覆盖率 ≥70%）+ `web/ npm run build`

## 8. 技术栈速查

| 层 | 技术 |
|----|------|
| 数据库 | SQLite 3（WAL）单文件/Vault |
| 检索 | FTS5 BM25 + trigram + sqlite-vec vec0 + RRF 融合 |
| 嵌入 | httpx · OpenAI 兼容 API |
| MCP | mcp_compat 双栈：MCPServer 2.x / FastMCP 1.x（stdio，`python -m` 可达） |
| Web | FastAPI + React SPA（Vite/TS/Tailwind） |
| CLI | Click 8.x |
| 模型 | Pydantic v2 + python-frontmatter |
| 调度/监听 | APScheduler / watchfiles |
| 打包 | setuptools（`pip install kb-mcp-lite`，extras: `vec`、`v0_8`、`dev`） |
