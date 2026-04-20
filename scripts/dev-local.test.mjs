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
