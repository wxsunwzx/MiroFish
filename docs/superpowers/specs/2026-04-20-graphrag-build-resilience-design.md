# GraphRAG 构建稳态与吞吐优化设计

**目标**

让阶段 02 的 GraphRAG 构建在本地 `Graphiti` 模式下具备更好的抗抖动能力与吞吐表现：单块失败自动重试、重试耗尽后跳过继续、去掉本地模式的固定 1 秒节流，并将批大小与并发度配置化。

**范围**

- 保持现有构建入口与任务轮询接口不变。
- 仅调整图谱构建链路中的批处理、重试、并发与任务结果摘要。
- 优先优化 `KNOWLEDGE_GRAPH_MODE=local` 的 `Graphiti` 构建路径。
- 保持 `cloud` 模式兼容，不改变其核心调用方式。

**非目标**

- 不重构前端界面。
- 不改写 Graphiti / Zep SDK 的内部实现。
- 不引入全新的全局调度器或队列系统。

**方案**

1. 在配置层新增图谱构建参数：
   - `GRAPH_BUILD_BATCH_SIZE`
   - `GRAPH_BUILD_MAX_RETRIES`
   - `GRAPH_BUILD_RETRY_BACKOFF_SECONDS`
   - `GRAPHITI_ADD_EPISODE_CONCURRENCY`
2. `build_graph` 接口读取请求参数中的 `batch_size`，未提供时回退到配置值，替代写死的 `3`。
3. `GraphBuilderService.add_text_batches` 改为：
   - 收集成功写入的 `episode_uuids`
   - 收集失败并被跳过的文本块数与错误摘要
   - 当某一批中存在失败块时不再抛错中断，而是跳过失败块继续后续批次
   - 返回构建统计信息，供任务结果与日志展示
4. `GraphitiAdapter.add_episodes_batch` 改为真正的批内有限并发：
   - 使用线程池并发处理单个 chunk
   - 每个 chunk 内部执行有限次数重试与指数退避
   - 重试耗尽后返回带 `error` 的结果，而不是抛异常打断整批
5. 节流策略调整：
   - `local` 模式移除外层固定 `sleep(1)`
   - `cloud` 模式保留现有节流，避免误伤远端 API
6. 任务结果增加告警摘要：
   - `successful_count`
   - `skipped_count`
   - `warning`

**错误处理**

- 单块出现上游 `504`、超时或其他异常：按配置重试。
- 单块重试耗尽：记录错误并跳过。
- 全部块都失败：任务仍视为失败，因为最终没有可等待或可展示的图谱内容。
- 部分块失败：任务完成，但返回 warning。

**测试**

- 验证失败块可在重试后成功。
- 验证重试耗尽后跳过，整体仍继续。
- 验证 `local` 模式不再固定休眠，`cloud` 模式仍保留。
- 验证 `batch_size` 配置和接口参数生效。
- 验证本地适配器的并发执行路径会提交全部任务并汇总结果。

**涉及文件**

- 修改：`backend/app/config.py`
- 修改：`backend/app/api/graph.py`
- 修改：`backend/app/services/graph_builder.py`
- 修改：`backend/app/services/kg_adapter.py`
- 修改：`backend/tests/test_graph_builder.py`
- 修改：`backend/tests/test_kg_adapter.py`
