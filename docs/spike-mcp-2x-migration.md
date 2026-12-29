# Spike：MCP SDK 2.x 迁移成本评估

> 日期：2026-12-29 · 实测对象：`mcp==2.4.1`（PyPI latest）· 基线：本项目 v0.10.0 / mcp 1.30.0
> 方法：临时环境安装 2.4.1，内省 `MCPServer` API + 注册最小工具实测错误契约与返回形态。

## 结论先行

**迁移成本远低于预期：约 1 个工作日可完成双栈支持。** 原计划"等 2.x 稳定再迁"可以提前。
风险集中在一个静默劣化点：错误契约（RuntimeError → ToolError）。

## 逐项实测结果

| 关注点 | 1.x 现状 | 2.4.1 实测 | 结论 |
|---|---|---|---|
| 类名/导入路径 | `from mcp.server.fastmcp import FastMCP` | 改名 `MCPServer`（`mcp.server.mcpserver`） | 🔴 必改，1 处（配 mcp_compat 后仅此一处） |
| 构造签名 | `FastMCP(name, instructions=...)` | `MCPServer(name, version=..., instructions=...)` 同形 | ✅ 兼容 |
| 版本注入 | hack：`mcp._mcp_server.version = __version__`（私有属性） | **一等参数 `version=`**，私有属性已消失 | ✅ hack 可删，更干净 |
| 工具注册 | `@mcp.tool()` + docstring → description | 装饰器存在，docstring 解析行为一致 | ✅ 27 个工具零改动 |
| 启动方式 | `mcp.run(transport="stdio")` | 签名完全相同 | ✅ 零改动 |
| 正常返回 | dict → `TextContent`（JSON 文本），`structured_content=None` | 实测形态一致 | ✅ 兼容 |
| **错误契约** | 工具抛任意异常 → 2.x 语义分叉（见下） | | 🔴 **唯一高危点** |

## 关键发现：错误契约三通道（tools/base.py:225-264 源码实证）

2.x 对工具函数抛出的异常按类型分三条路：

1. **`ToolError`**（2.x 新增，"deliberately raised"）→ 包装为
   `ToolError("Error executing tool {name}: {原文}")` → 最终成为 `isError=True` 结果，
   **模型可见原文**。文本格式与 1.x 一致。
2. **`MCPError`** → 变成**顶层 JSON-RPC 协议错误**（不同通道，不进 tool result）。
3. **其他一切异常（含 RuntimeError）** → `UnexpectedToolError("Error executing tool {name}")`，
   **异常自身文本被吞掉（"stays on the server"）**。

**影响**：kb 的 `_raise_tool_error` 把 `{"error": {"code", "message"}}` JSON 塞进
`RuntimeError` 文本。1.x 下模型能看到完整 JSON；2.x 下若不迁移，模型只会看到
`Error executing tool kb_get`——错误码和详情静默丢失。

**修复面极小**：全文件仅 1 处业务 raise（`_raise_tool_error` helper，27 个工具均经它），
改为 `raise ToolError(json)` 即可；另一处 `RuntimeError` 是依赖检查守卫，无需动。

## 迁移工作清单（双栈方案）

| # | 工作项 | 处数 | 预估 |
|---|---|---|---|
| 1 | `mcp_compat.py`：`load_fastmcp()` 增 2.x 分支（MCPServer + ToolError 导出） | 1 | 1h |
| 2 | `_raise_tool_error` 改抛 ToolError（compat 按 SDK 版本选择异常类） | 1 | 1h |
| 3 | `_make_server` 构造适配 + 删 `_mcp_server.version` hack | 1 | 0.5h |
| 4 | 错误契约 e2e 断言（两套 SDK 下 JSON 详情均对模型可见） | 新增测试 | 2h |
| 5 | 全量回归 + 压力用例验证同步工具线程模型 | 复用现有 | 1h |
| 6 | pyproject 放宽 `mcp>=1.0,<3`，CI 双版本矩阵 | 1 | 0.5h |

**待验证项 → 已实测确认（实施阶段）**：2.x 将同步 handler 移到 worker 线程，
SqliteStore 主连接默认 ``check_same_thread=True`` 会直接拒绝跨线程使用
（pysqlite3 ``ProgrammingError``，1.x 在事件循环线程内调用所以从未暴露）。
已在 ``store/sqlite.py`` 主连接放宽为 ``check_same_thread=False``——这与既有
先例一致（embedding worker 自己的连接早已如此，且 FastAPI 的同步 admin
路由本来就在线程池并发使用该连接，此隐患在 v0.10.0 即存在）。
**后续硬化项**：连接级并发互斥（``threading.Lock`` 或 per-thread 连接），
避免多语句事务在并发工具调用下被逻辑性撕裂（不会损坏库文件，但可能读到
中间态）。

## 参考

- 官方迁移指南：https://py.sdk.modelcontextprotocol.io/v2/migration/
- 2.x 错误语义源码：`mcp/server/mcpserver/tools/base.py` L225-264（2.4.1）
