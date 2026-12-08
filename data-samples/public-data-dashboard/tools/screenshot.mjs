// Take one PNG screenshot of a page with headless Chrome, over the Chrome DevTools Protocol.
// Needs Node.js 22+ (built-in fetch and WebSocket) and a Chrome or Chromium binary; nothing to install.
//
// node tools/screenshot.mjs --url <url> --out <file.png> [--width 1280] [--height 769]
//   [--scale 1] [--full] [--scroll-to <css selector> [--scroll-y <px of space kept above it>]]
//   [--scroll-y <px to scroll down>]
//
// Chrome is found from $CHROME, then from the usual install locations.

import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { join } from 'node:path';

function parseArgs(argv) {
  const args = { width: 1280, height: 769, scale: 1, full: false };
  for (let i = 0; i < argv.length; i++) {
    const key = argv[i].replace(/^--/, '');
    if (key === 'full') args.full = true;
    else args[key.replace(/-(\w)/g, (_, c) => c.toUpperCase())] = argv[++i];
  }
  if (!args.url || !args.out) throw new Error('--url and --out are required');
  return args;
}

function findChrome() {
  if (process.env.CHROME) return process.env.CHROME;
  const candidates = ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'];
  const puppeteer = join(homedir(), '.cache', 'puppeteer', 'chrome');
  if (existsSync(puppeteer)) {
    for (const version of readdirSync(puppeteer).sort().reverse()) {
      candidates.unshift(join(puppeteer, version, 'chrome-linux64', 'chrome'));
    }
  }
  const found = candidates.find((path) => existsSync(path));
  if (!found) throw new Error('Chrome not found: set CHROME to a Chrome or Chromium binary');
  return found;
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const width = Number(args.width);
  const height = Number(args.height);
  const scale = Number(args.scale);
  const profile = mkdtempSync(join(tmpdir(), 'screenshot-'));
  const chrome = spawn(findChrome(), ['--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars',
    '--no-first-run', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' });

  try {
    let port;
    for (let i = 0; i < 100 && !port; i++) {
      await sleep(100);
      const file = join(profile, 'DevToolsActivePort');
      if (existsSync(file)) port = readFileSync(file, 'utf8').split('\n')[0];
    }
    if (!port) throw new Error('Chrome did not start');

    const targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
    const socket = new WebSocket(targets.find((t) => t.type === 'page').webSocketDebuggerUrl);
    await new Promise((resolve) => socket.addEventListener('open', resolve));
    let nextId = 0;
    const waiting = new Map();
    const events = [];
    socket.addEventListener('message', (message) => {
      const data = JSON.parse(message.data);
      if (data.id && waiting.has(data.id)) {
        waiting.get(data.id)(data);
        waiting.delete(data.id);
      } else {
        events.push(data);
      }
    });
    const send = (method, params = {}) => new Promise((resolve) => {
      const id = ++nextId;
      waiting.set(id, resolve);
      socket.send(JSON.stringify({ id, method, params }));
    });
    const evaluate = async (expression) =>
      (await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })).result?.result?.value;
    const setViewport = (h) => send('Emulation.setDeviceMetricsOverride',
      { width, height: h, deviceScaleFactor: scale, mobile: width < 600 });

    await send('Page.enable');
    await send('Runtime.enable');
    await setViewport(height);
    await send('Page.navigate', { url: args.url });
    for (let i = 0; i < 150 && !events.some((e) => e.method === 'Page.loadEventFired'); i++) await sleep(100);
    await evaluate('document.fonts.ready.then(() => true)');
    await sleep(1200); // let the charts finish drawing

    const errors = events.filter((e) => e.method === 'Runtime.exceptionThrown');
    if (errors.length) throw new Error('page error: ' + errors[0].params.exceptionDetails.exception?.description);

    if (args.full) {
      const metrics = await send('Page.getLayoutMetrics');
      await setViewport(Math.ceil(metrics.result.cssContentSize.height));
      await sleep(800);
    }
    if (args.scrollTo) {
      const found = await evaluate(`(() => { const el = document.querySelector(${JSON.stringify(args.scrollTo)});
        if (!el) return false; window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - ${Number(args.scrollY || 0)}); return true; })()`);
      if (!found) throw new Error(`no element matches ${args.scrollTo}`);
      await sleep(400);
    } else if (args.scrollY) {
      await evaluate(`window.scrollTo(0, ${Number(args.scrollY)})`);
      await sleep(400);
    }

    const shot = await send('Page.captureScreenshot', { format: 'png' });
    writeFileSync(args.out, Buffer.from(shot.result.data, 'base64'));
    socket.close();
  } finally {
    chrome.kill();
    await sleep(200);
    rmSync(profile, { recursive: true, force: true });
  }
}

main().then(() => process.exit(0), (error) => {
  console.error(error.message);
  process.exit(1);
});
