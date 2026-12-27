// Tests for the Worker's request handling and the email it builds, with a stand-in for Cloudflare's email binding.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import booking from '../../hub/js/booking.js';
import { handleRequest } from '../src/handler.js';
import { buildMessage, encodeHeader, irishDate } from '../src/message.js';
import { SAMPLE } from './sample.js';

const ENV = {
  ALLOWED_ORIGIN: 'https://soterasdigital.com',
  FROM_ADDRESS: 'website@forms.soterasdigital.com',
  TO_ADDRESS: 'hello@soterasdigital.com',
};
const NOW = new Date('2026-12-14T23:30:00Z');

function setup({ fail = false } = {}) {
  const sent = [];
  const deps = {
    send: async (from, to, raw) => {
      if (fail) throw new Error('binding refused');
      sent.push({ from, to, raw });
    },
    now: () => NOW,
    messageId: () => 'test-id',
  };
  return { sent, deps };
}

function post(body, { origin = ENV.ALLOWED_ORIGIN, path = '/book', raw } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (origin) headers.Origin = origin;
  return new Request(`https://forms.soterasdigital.com${path}`, {
    method: 'POST',
    headers,
    body: raw !== undefined ? raw : JSON.stringify(body),
  });
}

const GOOD = { answers: SAMPLE, website: '', elapsed: 90000 };

// The text of a raw message's base64 body.
function bodyOf(raw) {
  const encoded = raw.split('\r\n\r\n')[1].replace(/\r\n/g, '');
  return new TextDecoder().decode(Uint8Array.from(atob(encoded), (c) => c.charCodeAt(0)));
}

test('a good submission is emailed as the owner brief, with a reply going to the visitor', async () => {
  const { sent, deps } = setup();
  const response = await handleRequest(post(GOOD), ENV, deps);
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { ok: true });
  assert.equal(response.headers.get('Access-Control-Allow-Origin'), ENV.ALLOWED_ORIGIN);

  assert.equal(sent.length, 1);
  assert.equal(sent[0].from, ENV.FROM_ADDRESS);
  assert.equal(sent[0].to, ENV.TO_ADDRESS);
  const raw = sent[0].raw;
  assert.match(raw, /^From: Soteras Digital website <website@forms\.soterasdigital\.com>\r\n/);
  assert.match(raw, /\r\nTo: hello@soterasdigital\.com\r\n/);
  assert.match(raw, /\r\nReply-To: sean@example\.com\r\n/);
  assert.match(raw, /\r\nSubject: Mockup brief: Murphy's Barbers, Dundalk, Co\. Louth\r\n/);
  assert.match(raw, /\r\nDate: Mon, 14 Dec 2026 23:30:00 \+0000\r\n/);
  assert.match(raw, /\r\nMessage-ID: <test-id@forms\.soterasdigital\.com>\r\n/);
  assert.match(raw, /\r\nContent-Type: text\/plain; charset=utf-8\r\nContent-Transfer-Encoding: base64\r\n\r\n/);
  // 23:30 UTC on 14 December is still 14 December in Ireland (winter time).
  assert.equal(
    bodyOf(raw),
    booking.buildBrief(SAMPLE, { forOwner: true, received: '2026-12-14' }).replace(/\n/g, '\r\n'),
  );
});

test('a referral ends the subject and sits under the received line of the emailed brief', async () => {
  const { sent, deps } = setup();
  const response = await handleRequest(post({ ...GOOD, answers: { ...SAMPLE, ref: 'EXAMPLE' } }), ENV, deps);
  assert.equal(response.status, 200);
  const raw = sent[0].raw;
  assert.match(raw, /\r\nSubject: Mockup brief: Murphy's Barbers, Dundalk, Co\. Louth \(referred by EXAMPLE\)\r\n/);
  assert.match(bodyOf(raw), /\r\nReceived 2026-12-14 from the website form\r\nReferred by: EXAMPLE\r\n/);
});

test('answers are checked again: missing ones are refused and nothing is sent', async () => {
  const { sent, deps } = setup();
  const response = await handleRequest(post({ ...GOOD, answers: { ...SAMPLE, email: 'not-an-email', biz: '' } }), ENV, deps);
  assert.equal(response.status, 400);
  assert.deepEqual(await response.json(), { ok: false, error: 'invalid', fields: ['biz', 'email'] });
  assert.equal(sent.length, 0);
});

test('a filled-in trap field looks like success to the bot, but nothing is sent', async () => {
  const { sent, deps } = setup();
  const response = await handleRequest(post({ ...GOOD, website: 'http://spam.example' }), ENV, deps);
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { ok: true });
  assert.equal(sent.length, 0);
});

test('a form sent within seconds of opening, or with no timing, is treated as a bot', async () => {
  for (const elapsed of [1200, undefined, 'soon', -1]) {
    const { sent, deps } = setup();
    const response = await handleRequest(post({ ...GOOD, elapsed }), ENV, deps);
    assert.equal(response.status, 200, String(elapsed));
    assert.equal(sent.length, 0, String(elapsed));
  }
});

test('only the site itself may send answers', async () => {
  for (const origin of ['https://evil.example', null]) {
    const { sent, deps } = setup();
    const response = await handleRequest(post(GOOD, { origin }), ENV, deps);
    assert.equal(response.status, 403);
    assert.equal(response.headers.get('Access-Control-Allow-Origin'), null);
    assert.equal(sent.length, 0);
  }
});

test('the browser preflight is answered for the site and refused for others', async () => {
  const { deps } = setup();
  const preflight = (origin) => new Request('https://forms.soterasdigital.com/book', {
    method: 'OPTIONS',
    headers: { Origin: origin, 'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'content-type' },
  });
  const ok = await handleRequest(preflight(ENV.ALLOWED_ORIGIN), ENV, deps);
  assert.equal(ok.status, 204);
  assert.equal(ok.headers.get('Access-Control-Allow-Origin'), ENV.ALLOWED_ORIGIN);
  assert.equal(ok.headers.get('Access-Control-Allow-Methods'), 'POST');
  assert.equal(ok.headers.get('Access-Control-Allow-Headers'), 'Content-Type');
  const refused = await handleRequest(preflight('https://evil.example'), ENV, deps);
  assert.equal(refused.status, 403);
});

test('other paths, methods, broken JSON and oversized bodies are refused', async () => {
  const { sent, deps } = setup();
  assert.equal((await handleRequest(post(GOOD, { path: '/' }), ENV, deps)).status, 404);
  const get = await handleRequest(new Request('https://forms.soterasdigital.com/book', { headers: { Origin: ENV.ALLOWED_ORIGIN } }), ENV, deps);
  assert.equal(get.status, 405);
  assert.equal(get.headers.get('Allow'), 'POST, OPTIONS');
  assert.equal((await handleRequest(post(null, { raw: '{not json' }), ENV, deps)).status, 400);
  assert.equal((await handleRequest(post(null, { raw: '[1,2]' }), ENV, deps)).status, 400);
  const huge = { ...GOOD, answers: { ...SAMPLE, extra: 'x'.repeat(40 * 1024) } };
  assert.equal((await handleRequest(post(huge), ENV, deps)).status, 413);
  assert.equal(sent.length, 0);
});

test('a failed send is reported to the form, without logging the answers', async (t) => {
  const { deps } = setup({ fail: true });
  const logged = [];
  t.mock.method(console, 'error', (...args) => logged.push(args.join(' ')));
  const response = await handleRequest(post(GOOD), ENV, deps);
  assert.equal(response.status, 502);
  assert.deepEqual(await response.json(), { ok: false, error: 'send' });
  assert.equal(logged.length, 1);
  assert.doesNotMatch(logged[0], /Murphy|sean@example/);
});

test('subjects outside plain ASCII are encoded and folded within the header limits', () => {
  assert.equal(encodeHeader('Mockup brief: Bloom, Drogheda'), 'Mockup brief: Bloom, Drogheda');
  const encoded = encodeHeader('Mockup brief: Café Árainn, Baile Átha Cliath, Éire, Ó Súilleabháin Teoranta');
  const words = encoded.split('\r\n ');
  assert.ok(words.length > 1);
  for (const word of words) {
    assert.match(word, /^=\?UTF-8\?B\?[A-Za-z0-9+/=]+\?=$/);
    assert.ok(word.length <= 75, word);
  }
  const decoded = words.map((word) => new TextDecoder().decode(
    Uint8Array.from(atob(word.slice(10, -2)), (c) => c.charCodeAt(0)))).join('');
  assert.equal(decoded, 'Mockup brief: Café Árainn, Baile Átha Cliath, Éire, Ó Súilleabháin Teoranta');
});

test('the message body is base64 in lines of at most 76 characters, and the date is Irish', () => {
  const raw = buildMessage({
    answers: { ...SAMPLE, extra: 'é'.repeat(500) },
    from: ENV.FROM_ADDRESS,
    to: ENV.TO_ADDRESS,
    date: NOW,
    messageId: 'x',
  });
  const body = raw.split('\r\n\r\n')[1];
  for (const line of body.split('\r\n')) assert.ok(line.length <= 76);
  assert.equal(irishDate(new Date('2026-07-01T23:30:00Z')), '2026-07-02', 'summer time is an hour ahead of UTC');
  assert.equal(irishDate(new Date('2026-12-31T23:30:00Z')), '2026-12-31');
});

// Source: the captain's tracking choice - the owner's email shows which ad brought the request.
test('the emailed brief shows the ad campaign from the hidden answers', async () => {
  const { sent, deps } = setup();
  const answers = { ...SAMPLE, src: 'ads-a', landing: '/' };
  const response = await handleRequest(post({ ...GOOD, answers }), ENV, deps);
  assert.equal(response.status, 200);
  assert.match(bodyOf(sent[0].raw), /\r\nAd campaign: ads-a \(landed on \/\)\r\n/);
});

test('a doctored campaign code is dropped from the email without refusing the request', async () => {
  const { sent, deps } = setup();
  const answers = { ...SAMPLE, src: 'x\r\nBcc: spy@example.com' };
  const response = await handleRequest(post({ ...GOOD, answers }), ENV, deps);
  assert.equal(response.status, 200);
  assert.doesNotMatch(bodyOf(sent[0].raw), /Ad campaign|spy@example/);
  assert.doesNotMatch(sent[0].raw, /spy@example/);
});
