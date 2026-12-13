// Real CI entry control: positive browser/HTTP proof, then delivered SIGTERM.
// A cancellation must clean its exact container and exit nonzero, even when
// the callback itself returns normally. This runs only on existing Linux CI.
import { spawn } from 'node:child_process';
const child = spawn(process.execPath, ['scripts/browser-ci.mjs', '--smoke-cancel-control'], {
  stdio: ['ignore', 'pipe', 'pipe'], timeout: 240_000,
});
let output = '';
let failed;
child.on('error', error => { failed = error; });
for (const stream of [child.stdout, child.stderr]) {
  stream.on('data', data => {
    output += data.toString();
    if (output.length > 65536) { failed = new Error('cancel_control_output_limit'); child.kill(); }
  });
}
const code = await new Promise(resolve => child.once('close', resolve));
// Child already redacts endpoint paths; never print its environment/argv.
process.stdout.write(output.slice(0, 65536));
if (failed || code !== 1 || !output.includes('Browser smoke SUCCESS:') ||
    !output.includes('Browser controlled SIGTERM delivered before cleanup') ||
    !output.includes('Browser own container/driver cleanup CONFIRMED') ||
    !output.includes('browser_controller_cancelled') || output.includes('cleanup UNKNOWN')) {
  throw new Error('browser_real_entry_cancel_cleanup_control_failed');
}
console.log('Browser actual-entry cancellation control PASSED (nonzero + exact cleanup)');
