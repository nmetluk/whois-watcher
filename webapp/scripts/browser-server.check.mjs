import test from 'node:test';
import assert from 'node:assert/strict';
import { IMAGE, verifyContainer } from './browser-server.mjs';

function own() {
  return {
    Id: 'a'.repeat(64), Image: 'sha256:example',
    Config: { Image: IMAGE, User: 'pwuser', Labels: { 'ww.e2e.owner': 'own-uuid' } },
    State: { Running: true },
    HostConfig: { Privileged: false, NetworkMode: 'bridge', IpcMode: 'private',
      NanoCpus: 1_000_000_000, Memory: 1_073_741_824, PidsLimit: 256 },
    Mounts: [{ Source: '/private-driver', Destination: '/driver', RW: false, Type: 'bind' }],
    NetworkSettings: { Ports: { '3000/tcp': [{ HostIp: '127.0.0.1', HostPort: '32123' }] } },
  };
}
test('exact own running and stopped profiles pass the cleanup gate', () => {
  const value = own();
  assert.equal(verifyContainer(value, 'own-uuid', '/private-driver', 'a'.repeat(64)), value);
  value.State.Running = false; value.NetworkSettings.Ports = {};
  assert.equal(verifyContainer(value, 'own-uuid', '/private-driver', 'a'.repeat(64)), value);
});
for (const [name, mutate] of [
  ['swapped ID', value => { value.Id = 'b'.repeat(64); }],
  ['missing state', value => { delete value.State; }],
  ['foreign UUID', value => { value.Config.Labels['ww.e2e.owner'] = 'foreign'; }],
  ['unknown record', value => { delete value.Config.Labels; }],
  ['wrong image', value => { value.Config.Image = 'floating:tag'; }],
  ['root user', value => { value.Config.User = 'root'; }],
  ['writable mount', value => { value.Mounts[0].RW = true; }],
  ['extra secret mount', value => { value.Mounts.push({ Source: '/home' }); }],
  ['wrong mount source', value => { value.Mounts[0].Source = '/foreign'; }],
  ['host network', value => { value.HostConfig.NetworkMode = 'host'; }],
  ['host IPC', value => { value.HostConfig.IpcMode = 'host'; }],
  ['privileged', value => { value.HostConfig.Privileged = true; }],
  ['public endpoint', value => { value.NetworkSettings.Ports['3000/tcp'][0].HostIp = '0.0.0.0'; }],
  ['extra endpoint', value => { value.NetworkSettings.Ports['22/tcp'] = []; }],
]) {
  test(`${name} fails before owned cleanup`, () => {
    const value = own(); mutate(value);
    assert.throws(() => verifyContainer(value, 'own-uuid', '/private-driver', 'a'.repeat(64)), /browser_/);
  });
}

test('private umask staging stays readable by pwuser without touching the original', async () => {
  const { mkdtemp, mkdir, writeFile, stat, rm } = await import('node:fs/promises');
  const { tmpdir } = await import('node:os');
  const { join } = await import('node:path');
  const { copyDriver } = await import('./browser-server.mjs');
  const root = await mkdtemp(join(tmpdir(), 'ww-driver-guard-'));
  const previous = process.umask(0o077);
  try {
    await mkdir(join(root, 'source')); await writeFile(join(root, 'source', 'cli.js'), 'public driver');
    await copyDriver(join(root, 'source'), join(root, 'copy'));
    assert.equal((await stat(join(root, 'copy'))).mode & 0o777, 0o755);
    assert.equal((await stat(join(root, 'copy', 'cli.js'))).mode & 0o777, 0o644);
    assert.equal((await stat(join(root, 'source', 'cli.js'))).mode & 0o777, 0o600);
  } finally { process.umask(previous); await rm(root, { recursive: true }); }
});
test('driver copy refuses symlinks and byte overflow before copying', async () => {
  const { mkdtemp, writeFile, symlink, rm, access } = await import('node:fs/promises');
  const { tmpdir } = await import('node:os');
  const { join } = await import('node:path');
  const { copyDriver } = await import('./browser-server.mjs');
  const root = await mkdtemp(join(tmpdir(), 'ww-driver-guard-'));
  try {
    await writeFile(join(root, 'original'), 'public');
    await symlink(join(root, 'original'), join(root, 'link'));
    await assert.rejects(copyDriver(join(root, 'link'), join(root, 'copy')), /driver_symlink_forbidden/);
    await assert.rejects(copyDriver(join(root, 'original'), join(root, 'copy'), { bytes: 32 * 1024 * 1024 }), /driver_copy_limit/);
    await assert.rejects(access(join(root, 'copy')), /ENOENT/);
  } finally { await rm(root, { recursive: true }); }
});
