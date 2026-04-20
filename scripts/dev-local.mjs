import { execFile } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

const execFileAsync = promisify(execFile);

function parseEnvFile(content) {
  const env = {};

  for (const rawLine of content.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) {
      continue;
    }

    const separatorIndex = line.indexOf('=');
    if (separatorIndex <= 0) {
      continue;
    }

    const key = line.slice(0, separatorIndex).trim();
    let value = line.slice(separatorIndex + 1).trim();

    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }

    env[key] = value;
  }

  return env;
}

export async function loadProjectEnv({ cwd = process.cwd() } = {}) {
  const envPath = path.join(cwd, '.env');
  const content = await readFile(envPath, 'utf8');
  return parseEnvFile(content);
}

export async function runChecks({
  env = process.env,
  execFileImpl = execFileAsync,
  startCompose = false,
} = {}) {
  if (!env.NEO4J_PASSWORD) {
    return {
      ok: false,
      message: '缺少 NEO4J_PASSWORD，请先在项目根目录 `.env` 中配置后再启动。',
    };
  }

  try {
    await execFileImpl('docker', ['info']);
  } catch (error) {
    if (error?.code === 'ENOENT') {
      return {
        ok: false,
        message: [
          '未检测到 Docker CLI，无法启动本地 Neo4j。',
          '请先安装 Docker Desktop，并确认 `docker --version` 可用。',
        ].join('\n'),
      };
    }

    return {
      ok: false,
      message: [
        'Docker 未启动或当前 context 不可用，无法启动本地 Neo4j。',
        '请先启动 Docker Desktop（或切换到可用的 Docker context），再执行：`docker info`',
        '确认可用后重新运行：`npm run dev:local`',
      ].join('\n'),
    };
  }

  if (!startCompose) {
    return { ok: true };
  }

  try {
    await execFileImpl(
      'docker',
      ['compose', '-f', 'docker-compose.local.yml', 'up', 'neo4j', '-d'],
      { env: { ...process.env, ...env } },
    );
  } catch (error) {
    return {
      ok: false,
      message: [
        'Neo4j 容器启动失败，请检查 Docker Compose 输出。',
        error?.stderr?.trim() || error?.message || '未知错误',
      ].join('\n'),
    };
  }

  return { ok: true };
}

const entrypoint = fileURLToPath(import.meta.url);

if (process.argv[1] && path.resolve(process.argv[1]) === entrypoint) {
  let env;

  try {
    env = { ...process.env, ...(await loadProjectEnv()) };
  } catch {
    console.error('未找到项目根目录 `.env`，请先复制 `.env.example` 并补齐配置。');
    process.exit(1);
  }

  const result = await runChecks({ env, startCompose: true });

  if (!result.ok) {
    console.error('');
    console.error(result.message);
    console.error('');
    process.exit(1);
  }
}
