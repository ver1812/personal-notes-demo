// Start a temporary headless Chrome on port 9223; run this with Node 24.
import { lookup } from 'node:dns/promises';
import { writeFile } from 'node:fs/promises';
const host = (await lookup(process.env.CDP_HOST ?? 'localhost')).address;
const pages = await (await fetch(`http://${host}:9223/json`)).json();
const socket = new WebSocket(pages[0].webSocketDebuggerUrl.replace('127.0.0.1', host).replace('localhost', host));
await new Promise(resolve => socket.addEventListener('open', resolve, { once: true }));
let sequence = 0;
const pending = new Map();
socket.addEventListener('message', event => {
  const message = JSON.parse(event.data);
  if (message.id) {
    pending.get(message.id)?.(message);
    pending.delete(message.id);
  }
});
async function cdp(method, params = {}) {
  const message = await new Promise(resolve => {
    const id = ++sequence;
    pending.set(id, resolve);
    socket.send(JSON.stringify({ id, method, params }));
  });
  if (message.error) throw new Error(JSON.stringify(message.error));
  return message.result;
}
for (const [name, width, height] of [['desktop', 1440, 900], ['mobile', 390, 844]]) {
  await cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: name === 'mobile' });
  await cdp('Page.navigate', { url: 'http://localhost:8000/workspace/notes' });
  let ready = false;
  for (let attempt = 0; attempt < 50; attempt++) {
    const result = await cdp('Runtime.evaluate', { expression: `document.readyState === 'complete' && !!document.querySelector('.workspace-grid')`, returnByValue: true });
    if (result.result.value) { ready = true; break; }
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  if (!ready) throw new Error('Shell failed to render');
  const layout = await cdp('Runtime.evaluate', { expression: `JSON.stringify({width: innerWidth, height: innerHeight, contentWidth: document.documentElement.scrollWidth, title: document.querySelector('h1').textContent, placeholderDisabled: document.querySelector('.new-note').disabled})`, returnByValue: true });
  const metrics = JSON.parse(layout.result.value);
  if (metrics.width !== width || metrics.contentWidth > width || !metrics.placeholderDisabled) throw new Error(JSON.stringify(metrics));
  const shot = await cdp('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
  await writeFile(`docs/verification/1a/${name}.png`, Buffer.from(shot.data, 'base64'));
  console.log(`PASS ${name}:`, metrics);
}
socket.close();
