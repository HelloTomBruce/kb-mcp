# kb-mcp-lite 待办与方向跟踪清单

> 本文件是项目的统一 backlog：吸收自 TASK-002 迭代方向分析（2026-11-12，原
> next-iteration-direction.md，已归档删除）与本轮架构治理（2026-12-29）新发现的遗留项。
> 已完成项不再罗列，历史见 git log。

## A. 工程遗留（本轮治理显性化，优先级最高）

| 项 | 说明 | 来源 |
|---|---|---|
| **连接级并发互斥** | 主连接已 `check_same_thread=False`（MCP 2.x worker 线程 / FastAPI 线程池共享），单语句原子但多语句事务可被并发撕裂。方案：`threading.Lock` 包裹 store 操作或 per-thread 连接 | docs/spike-mcp-2x-migration.md |
| **CJK 2 字词检索盲区** | 纯中文 2 字词（「存储」「选择」）在 lexical/fuzzy/hybrid 全模式无结果（FTS5 无分词 + trigram 需 ≥3 字符）。方案：索引层 CJK bigram 或短词子串扫描降级 | 真实场景测试 2026-12-29 |
| **并发 401 竞态** | TokenModal 提交瞬间，多个已挂起请求的重试可能携带旧 token；稳态无影响（React Query 失效重取兜底），可选优化为共享 single-flight handler | 真实场景测试 2026-12-29 |
| **静默吞并防回归** | 已清零存量；可加 `scripts/check_silent_except.py` 进 CI 防增量 | PR-A |

## B. 产品方向（自 TASK-002，未落地）

| 方向 | 内容 | 备注 |
|---|---|---|
| **B1 本地嵌入** | 内嵌本地模型（数十 MB 级），需保留纯 HTTP embedder 路径并作为可选 extra | 权衡包体积 |
| **B2 kb_context 上下文包** | 为 agent 打包「一份可带上车的知识上下文」的聚合工具 | |
| **B3 分块级嵌入** | 突破文档级向量粒度，支持 section 级语义检索 | |
| **C1 streamable-http 传输** | MCP 2.x 的 `MCPServer.run(transport="streamable-http")` 已原生支持，比 v0.9 时预估成本低；须先写清「不做多租户、不做细粒度权限」 | 上游已铺路 |
| **D1 GitHub Action 一键发布** | release 工作流自动化 | |
| **D2 Claude Code 插件形态** | 将 kb 能力封装为宿主插件 | |
| **E 智能维护** | doctor 检查项扩展为自修复闭环（已有 doctor_fix_hygiene 雏形） | |
| **F 阅读体验台** | 面向人类的只读知识浏览增强 | |

## C. 文档维护约定

- `docs/` 自 2026-12-29 起纳入跟踪（.gitignore 已收窄为仅忽略 `docs/*.html` 渲染产物）；
- 架构全景图（architecture-diagram.md）随重大结构变更更新基线版本号与日期；
- 迁移/升级决策证据类文档（如 spike-mcp-2x-migration.md）只增不改主体，遗留项沉淀到本文件。
