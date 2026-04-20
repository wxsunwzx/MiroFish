# `dev:local` Startup Improvements Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `npm run dev:local` fail fast with a clear Chinese message when Docker is unavailable, and use root `.env` as the single source of truth for the local Neo4j password.

**Architecture:** Add a tiny Node script that validates Docker and required env before starting Neo4j via `docker compose`. Route `package.json` scripts through that entrypoint and update Compose to interpolate `NEO4J_PASSWORD` instead of hard-coding it.

**Tech Stack:** Node.js 18+, built-in `node:test`, Docker Compose env interpolation

---

### Task 1: Add failing tests for the startup script

**Files:**
- Create: `scripts/dev-local.test.mjs`
- Test: `scripts/dev-local.test.mjs`

- [ ] **Step 1: Write the failing test**

```js
import test from 'node:test';
import assert from 'node:assert/strict';
import { runChecks } from './dev-local.mjs';

test('returns clear error when docker daemon is unavailable', async () => {
  const result = await runChecks({
    env: { NEO4J_PASSWORD: 'secret' },
    execFileImpl: async () => {
      throw new Error('docker info failed');
    },
  });

  assert.equal(result.ok, false);
  assert.match(result.message, /Docker.*未启动|daemon/i);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test scripts/dev-local.test.mjs`
Expected: FAIL because `scripts/dev-local.mjs` and `runChecks` do not exist yet.

- [ ] **Step 3: Expand tests for env propagation and missing password**

```js
test('returns clear error when NEO4J_PASSWORD is missing', async () => {
  const result = await runChecks({
    env: {},
    execFileImpl: async () => ({ stdout: '', stderr: '' }),
  });

  assert.equal(result.ok, false);
  assert.match(result.message, /NEO4J_PASSWORD/);
});

test('starts compose with env password when checks pass', async () => {
  const calls = [];
  const execFileImpl = async (command, args, options = {}) => {
    calls.push({ command, args, options });
    return { stdout: '', stderr: '' };
  };

  const result = await runChecks({
    env: { NEO4J_PASSWORD: 'secret' },
    execFileImpl,
    startCompose: true,
  });

  assert.equal(result.ok, true);
  assert.equal(calls[0].command, 'docker');
  assert.deepEqual(calls[0].args, ['info']);
  assert.equal(calls[1].command, 'docker');
  assert.deepEqual(calls[1].args, ['compose', '-f', 'docker-compose.local.yml', 'up', 'neo4j', '-d']);
  assert.equal(calls[1].options.env.NEO4J_PASSWORD, 'secret');
});
```

- [ ] **Step 4: Run test to verify it still fails for missing implementation**

Run: `node --test scripts/dev-local.test.mjs`
Expected: FAIL with module/function missing, not a syntax error.

### Task 2: Implement the precheck script

**Files:**
- Create: `scripts/dev-local.mjs`
- Test: `scripts/dev-local.test.mjs`

- [ ] **Step 1: Write minimal implementation**

```js
import { promisify } from 'node:util';
import { execFile } from 'node:child_process';

const execFileAsync = promisify(execFile);

export async function runChecks({ env = process.env, execFileImpl = execFileAsync, startCompose = false } = {}) {
  if (!env.NEO4J_PASSWORD) {
    return { ok: false, message: '缺少 NEO4J_PASSWORD，请先在项目根目录 .env 中配置。' };
  }

  try {
    await execFileImpl('docker', ['info']);
  } catch {
    return {
      ok: false,
      message: [
        'Docker 未启动或当前 context 不可用，无法启动本地 Neo4j。',
        '请先启动 Docker Desktop（或切换到可用的 Docker context），再执行：docker info',
      ].join('\n'),
    };
  }

  if (startCompose) {
    await execFileImpl('docker', ['compose', '-f', 'docker-compose.local.yml', 'up', 'neo4j', '-d'], {
      env: { ...process.env, ...env },
    });
  }

  return { ok: true };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const result = await runChecks({ startCompose: true });
  if (!result.ok) {
    console.error(result.message);
    process.exit(1);
  }
}
```

- [ ] **Step 2: Run tests to verify they pass**

Run: `node --test scripts/dev-local.test.mjs`
Expected: PASS

- [ ] **Step 3: Refine CLI output to be user-facing**

```js
console.error('');
console.error(result.message);
console.error('可先手动执行：docker info');
```

- [ ] **Step 4: Re-run tests**

Run: `node --test scripts/dev-local.test.mjs`
Expected: PASS

### Task 3: Route startup through the script and unify password source

**Files:**
- Modify: `package.json`
- Modify: `docker-compose.local.yml`
- Test: `scripts/dev-local.test.mjs`

- [ ] **Step 1: Update `package.json` scripts**

```json
{
  "scripts": {
    "dev:local": "node scripts/dev-local.mjs && concurrently --kill-others -n \"backend,frontend\" -c \"green,cyan\" \"npm run backend\" \"npm run frontend\"",
    "neo4j:start": "node scripts/dev-local.mjs"
  }
}
```

- [ ] **Step 2: Update Compose auth to read env**

```yaml
environment:
  - NEO4J_AUTH=neo4j/${NEO4J_PASSWORD:-neo4jpasswordmirror}
  - NEO4J_PLUGINS=["graph-data-science", "apoc"]
```

- [ ] **Step 3: Run targeted tests**

Run: `node --test scripts/dev-local.test.mjs`
Expected: PASS

### Task 4: Document the new behavior

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Update local startup notes**

```md
- `npm run dev:local` 会先检查 Docker 是否可用。
- 若 Docker 未启动，会输出中文提示并退出。
- 本地 Neo4j 密码统一读取根目录 `.env` 的 `NEO4J_PASSWORD`。
```

- [ ] **Step 2: Run final focused verification**

Run: `node --test scripts/dev-local.test.mjs`
Expected: PASS
