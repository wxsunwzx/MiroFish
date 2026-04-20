# `dev:local` 启动前检查与 Neo4j 密码单一来源设计

**目标**

让 `npm run dev:local` 在 Docker daemon 未启动时输出清晰中文提示并立即退出，同时消除本地开发路径中 Neo4j 密码的双份定义。

**范围**

- 保持现有 `npm run dev:local` 的行为：先启动本地 Neo4j，再并发启动前后端。
- 新增一个轻量启动前检查脚本，负责：
  - 检查 Docker CLI 是否可用且 daemon 可连接。
  - 失败时输出可执行的中文提示，并以非 0 退出。
  - 从根目录 `.env` 读取 `NEO4J_PASSWORD`，将其作为 `docker compose` 启动 Neo4j 的唯一密码来源。
- 更新 `package.json` 与 `docker-compose.local.yml` 以接入该脚本。
- 补充最小测试覆盖检查脚本的成功/失败路径。

**非目标**

- 不自动启动 Docker Desktop。
- 不修改前后端的业务逻辑。
- 不重构现有 Docker Compose 结构。

**方案**

1. 新增一个仓库内脚本，封装本地 Neo4j 启动逻辑，而不是把检查逻辑塞进 `package.json` 的单行命令中。
2. 脚本调用 `docker info` 作为 daemon 探针：
   - 成功：继续启动 `docker compose -f docker-compose.local.yml up neo4j -d`
   - 失败：打印中文错误摘要、常见原因、建议命令，然后退出 `1`
3. Compose 文件中的 `NEO4J_AUTH` 改为读取环境变量，如 `neo4j/${NEO4J_PASSWORD}`，默认值仅作为兜底，避免与 `.env` 漂移。
4. `dev:local` 与 `neo4j:start` 统一走该脚本，确保行为一致。

**错误处理**

- Docker CLI 不存在：提示先安装 Docker。
- Docker daemon 不可连接：提示启动 Docker Desktop 或切换正确 context，并建议运行 `docker info`。
- `.env` 缺少 `NEO4J_PASSWORD`：提示补齐配置并退出，避免启动出一个后端无法认证的 Neo4j。

**测试**

- 验证脚本在 `docker info` 失败时返回非 0，且包含中文提示。
- 验证脚本在 `NEO4J_PASSWORD` 缺失时返回非 0。
- 验证脚本在依赖满足时会以传入环境变量调用 `docker compose`。

**涉及文件**

- 新增：`scripts/dev-local.mjs`
- 新增：`scripts/dev-local.test.mjs`
- 修改：`package.json`
- 修改：`docker-compose.local.yml`
- 修改：`README.md`
