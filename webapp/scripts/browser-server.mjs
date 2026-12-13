// CI-only browser server. The API, Node22 driver and data services stay on host.
import { execFile, spawn } from 'node:child_process';
import { promisify } from 'node:util';
import { randomBytes, randomUUID } from 'node:crypto';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { chmod, copyFile, lstat, mkdir, mkdtemp, readFile, readdir, realpath, rm, writeFile } from 'node:fs/promises';
import { setTimeout as delay } from 'node:timers/promises';

export const IMAGE = 'mcr.microsoft.com/playwright:v1.66.0-noble@sha256:53d5d5e3cd8179ce4918b00797931f5bc2c4ea4963349bef423e6d43628308e9';
const require = createRequire(import.meta.url);
const exec = promisify(execFile);

export function verifyContainer(value, owner, driver, expectedId) {
  const bindings = value.NetworkSettings?.Ports;
  const mounts = value.Mounts;
  if (!/^[a-f0-9]{64}$/.test(value.Id ?? '') || value.Id !== expectedId ||
      typeof value.State?.Running !== 'boolean' || value.Config?.Labels?.['ww.e2e.owner'] !== owner ||
      value.Config?.Image !== IMAGE || value.Config?.User !== 'pwuser' ||
      value.HostConfig?.Privileged !== false || value.HostConfig?.NetworkMode !== 'bridge' ||
      value.HostConfig?.IpcMode !== 'private' || value.HostConfig?.NanoCpus !== 1_000_000_000 ||
      value.HostConfig?.Memory !== 1_073_741_824 || value.HostConfig?.PidsLimit !== 256 ||
      !Array.isArray(mounts) || mounts.length !== 1 || mounts[0].Source !== driver ||
      mounts[0].Destination !== '/driver' || mounts[0].RW !== false || mounts[0].Type !== 'bind') {
    throw new Error('browser_container_ownership_or_profile_mismatch');
  }
  if (value.State?.Running) {
    if (Object.keys(bindings ?? {}).length !== 1 || !Array.isArray(bindings['3000/tcp']) ||
        bindings['3000/tcp'].length !== 1 || bindings['3000/tcp'][0].HostIp !== '127.0.0.1' ||
        !/^[1-9]\d{0,4}$/.test(bindings['3000/tcp'][0].HostPort)) {
      throw new Error('browser_endpoint_not_loopback');
    }
  }
  return value;
}

export async function copyDriver(source, target, total = { bytes: 0 }) {
  const stat = await lstat(source);
  if (stat.isSymbolicLink()) throw new Error('driver_symlink_forbidden');
  if (stat.isDirectory()) {
    await mkdir(target, { mode: 0o755 });
    await chmod(target, 0o755);
    for (const name of await readdir(source)) await copyDriver(join(source, name), join(target, name), total);
  } else if (stat.isFile()) {
    total.bytes += stat.size;
    if (total.bytes > 32 * 1024 * 1024) throw new Error('driver_copy_limit');
    await copyFile(source, target);
    await chmod(target, 0o644);
  } else throw new Error('driver_regular_files_only');
}

export async function withBrowserServer(run) {
  if (process.platform !== 'linux' || process.arch !== 'x64') throw new Error('native_linux_amd64_browser_ci_required');
  const owner = randomUUID(), secret = randomBytes(32).toString('hex');
  const folder = await realpath(await mkdtemp(join(process.env.RUNNER_TEMP || tmpdir(), 'ww-e2e-server-')));
  const driver = join(folder, 'driver'), cidfile = join(folder, 'container.cid');
  const aborted = new AbortController();
  const signals = new Map(['SIGINT', 'SIGTERM'].map(name => [name, () => aborted.abort()]));
  for (const [name, handler] of signals) process.on(name, handler);
  const redact = text => String(text).replaceAll(secret, '<private-ws-path>');
  const docker = async (args, timeout = 15_000, signal = aborted.signal) => {
    const started = performance.now();
    try { return (await exec('docker', args, { timeout, maxBuffer: 65536, signal: signal || undefined })).stdout.trim(); }
    catch (error) {
      console.error('Browser Docker command failure:', JSON.stringify({
        operation: args[0], elapsedSeconds: Number(((performance.now() - started) / 1000).toFixed(3)),
        code: error.code, signal: error.signal, killed: error.killed,
        category: error.name === 'AbortError' ? 'cancelled' : error.killed ? 'timeout' : 'command',
      }));
      throw new Error(redact(error.message));
    }
  };
  let createAttempted = false, cleaned = false;
  try {
    const daemon = JSON.parse(await docker(['info', '--format', '{{json .}}']));
    if (daemon.OSType !== 'linux' || !['x86_64', 'amd64'].includes(daemon.Architecture)) throw new Error('native_amd64_docker_required');
    console.log(`Browser existing Docker: ${daemon.ServerVersion}, ${daemon.OSType}/${daemon.Architecture}`);
    const source = dirname(require.resolve('playwright-core/package.json'));
    const lock = JSON.parse(await readFile(resolve('package-lock.json'), 'utf8'));
    if (JSON.parse(await readFile(join(source, 'package.json'), 'utf8')).version !== '1.66.0' ||
        lock.packages['node_modules/playwright-core'].version !== '1.66.0' ||
        lock.packages['node_modules/@playwright/test'].version !== '1.66.0') throw new Error('driver_lock_version_mismatch');
    await mkdir(driver, { mode: 0o755 });
    await chmod(driver, 0o755);
    const total = { bytes: 0 };
    for (const name of ['cli.js', 'package.json', 'browsers.json', 'lib']) {
      await copyDriver(join(source, name), join(driver, name), total);
    }
    console.log('Browser stage: pinned linux/amd64 image pull');
    const pullStarted = performance.now();
    await docker(['pull', '--platform', 'linux/amd64', IMAGE], 180_000);
    console.log(`Browser image pull request completed in ${((performance.now() - pullStarted) / 1000).toFixed(2)}s (may use existing layers)`);
    const [image] = JSON.parse(await docker(['image', 'inspect', IMAGE]));
    if (image.Os !== 'linux' || image.Architecture !== 'amd64') throw new Error('browser_image_platform_mismatch');
    console.log('Browser stage: create own nonroot server; CPU1 / memory1GiB / pids256');
    await writeFile(join(folder, 'owner.json'), JSON.stringify({ owner, image: IMAGE }), { mode: 0o600 });
    createAttempted = true;
    await docker(['create', '--cidfile', cidfile, '--platform', 'linux/amd64', '--pull', 'never',
      '--user', 'pwuser', '--workdir', '/driver', '--network', 'bridge', '--ipc', 'private', '--cpus', '1',
      '--memory', '1g', '--pids-limit', '256', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
      '--label', `ww.e2e.owner=${owner}`, '--mount', `type=bind,src=${driver},dst=/driver,readonly`,
      '--publish', '127.0.0.1::3000', IMAGE, 'node', '/driver/cli.js', 'run-server',
      '--host', '0.0.0.0', '--port', '3000', '--path', '/' + secret,
      '--allowed-hosts', '127.0.0.1:3000', '--max-clients', '2']);
    const id = (await readFile(cidfile, 'utf8')).trim();
    if (!/^[a-f0-9]{64}$/.test(id)) throw new Error('invalid_own_container_id');
    await docker(['start', id]);
    const observed = JSON.parse(await docker(['inspect', id]))[0];
    console.log('Browser runtime profile:', JSON.stringify({
      user: observed.Config?.User, running: observed.State?.Running, imageMatches: observed.Image === image.Id,
      nanoCpus: observed.HostConfig?.NanoCpus, memory: observed.HostConfig?.Memory,
      pids: observed.HostConfig?.PidsLimit, privileged: observed.HostConfig?.Privileged,
      network: observed.HostConfig?.NetworkMode, ipc: observed.HostConfig?.IpcMode,
      mountCount: observed.Mounts?.length, bindings: observed.NetworkSettings?.Ports,
    }));
    let profile = verifyContainer(observed, owner, driver, id);
    if (!profile.State.Running || profile.Image !== image.Id) throw new Error('browser_image_not_running');
    const uid = await docker(['exec', id, 'id', '-u']);
    if (!/^\d+$/.test(uid) || Number(uid) === 0) throw new Error('browser_nonroot_required');
    const port = profile.NetworkSettings.Ports['3000/tcp'][0].HostPort;
    const endpoint = `ws://127.0.0.1:${port}/${secret}`;
    const { chromium } = await import('playwright-core');
    const deadline = performance.now() + 30_000;
    let available = false;
    while (performance.now() < deadline && !aborted.signal.aborted) {
      try {
        const browser = await chromium.connect(endpoint, { timeout: 1000, exposeNetwork: '<loopback>', headers: { Host: '127.0.0.1:3000' } });
        await browser.close(); available = true; break;
      } catch { await delay(250, undefined, { signal: aborted.signal }); }
    }
    if (!available) throw new Error('browser_server_not_ready');
    profile = verifyContainer(JSON.parse(await docker(['inspect', id]))[0], owner, driver, id);
    if (!profile.State.Running) throw new Error('browser_server_exited');
    console.log(`Browser server verified: linux/amd64, user=${uid}, NanoCpus=${profile.HostConfig.NanoCpus}, memory=${profile.HostConfig.Memory}, pids=${profile.HostConfig.PidsLimit}, loopback endpoint (path private)`);
    await run({ endpoint, signal: aborted.signal, redact });
  } catch (error) { throw new Error(redact(error.message)); }
  finally {
    // Never use names, broad labels, scans or force-remove to infer ownership.
    try {
      if (createAttempted) {
        const id = (await readFile(cidfile, 'utf8')).trim();
        if (!/^[a-f0-9]{64}$/.test(id)) throw new Error('own_container_record_unknown');
        const profile = verifyContainer(JSON.parse(await docker(['inspect', id], 15_000, null))[0], owner, driver, id);
        if (profile.State.Running) await docker(['stop', '--time', '10', id], 20_000, null);
        const stopped = verifyContainer(JSON.parse(await docker(['inspect', id], 15_000, null))[0], owner, driver, id);
        if (stopped.State.Running) throw new Error('own_browser_still_running');
        await docker(['rm', id], 15_000, null);
      }
      cleaned = true;
      await rm(folder, { recursive: true });
      console.log('Browser own container/driver cleanup CONFIRMED');
    } catch (error) {
      console.error('Browser cleanup UNKNOWN; own record retained:', folder, redact(error.message));
      process.exitCode = 1;
    } finally {
      for (const [name, handler] of signals) process.off(name, handler);
      if (!cleaned) process.exitCode = 1;
    }
  }
  if (aborted.signal.aborted) throw new Error('browser_controller_cancelled');
}

// Keep endpoint paths out of public stdout/stderr, including connect failures.
export async function runTests({ endpoint, signal, redact }) {
  const cli = join(dirname(require.resolve('playwright/package.json')), 'cli.js');
  const child = spawn(process.execPath, [cli, 'test'], {
    env: { ...process.env, WW_E2E_WS_ENDPOINT: endpoint }, stdio: ['ignore', 'pipe', 'pipe'], signal, timeout: 600_000,
  });
  let error;
  child.on('error', value => { error = value; });
  for (const [stream, output] of [[child.stdout, process.stdout], [child.stderr, process.stderr]]) {
    let pending = '';
    stream.on('data', data => {
      pending += data.toString();
      if (pending.length > 65536) { error = new Error('browser_output_line_limit'); pending = ''; child.kill(); return; }
      const lines = pending.split('\n'); pending = lines.pop();
      for (const line of lines) output.write(redact(line) + '\n');
    });
    stream.on('end', () => { if (pending) output.write(redact(pending)); });
  }
  const code = await new Promise(resolve => child.once('close', resolve));
  if (error || code !== 0) throw new Error('browser_scenarios_failed');
}
