// Tests for the Worker taking the short request sent from the four service pages (WED-15 part 1).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { handleRequest } from '../src/handler.js';
import { SAMPLE } from './sample.js';

const ENV = {
  ALLOWED_ORIGIN: 'https://soterasdigital.com',
  FROM_ADDRESS: 'website@forms.soterasdigital.com',
  TO_ADDRESS: 'hello@soterasdigital.com',
};

function setup() {
  const sent = [];
  const deps = {
    send: async (from, to, raw) => { sent.push({ from, to, raw }); },
    now: () => new Date('2026-12-14T23:30:00Z'),
    messageId: () => 'test-id',
  };
  return { sent, deps };
}

function post(body) {
  return new Request('https://forms.soterasdigital.com/book', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Origin: ENV.ALLOWED_ORIGIN },
    body: JSON.stringify(body),
  });
}

function bodyOf(raw) {
  const encoded = raw.split('\r\n\r\n')[1].replace(/\r\n/g, '');
  return new TextDecoder().decode(Uint8Array.from(atob(encoded), (c) => c.charCodeAt(0)));
}

const ANSWERS = { biz: 'Tidewell Plumbing', town: 'Drogheda', online: '', name: 'Aoife Byrne', email: 'aoife@example.com' };
const CAME = { page: '/websites-for-trades/', source: 'google', medium: 'cpc', campaign: 'trades', term: 'plumber website' };
const SENT = { answers: ANSWERS, kind: 'short', came: CAME, website: '', elapsed: 20000 };

test('a short request is emailed as a short brief with the came-from line', async () => {
  const { sent, deps } = setup();
  const response = await handleRequest(post(SENT), ENV, deps);
  assert.equal(response.status, 200);
  assert.equal(sent.length, 1);
  const raw = sent[0].raw;
  assert.match(raw, /\r\nReply-To: aoife@example\.com\r\n/);
  assert.match(raw, /\r\nSubject: Short mockup request: Tidewell Plumbing, Drogheda\r\n/);
  const body = bodyOf(raw);
  assert.match(body, /\r\nCame from: \/websites-for-trades\/ · google\/cpc · trades · plumber website\r\nShort request: a free mockup/);
  assert.match(body, /## To ask by email/);
});

test('a website check needs the website address, and is labelled as a check', async () => {
  const { sent, deps } = setup();
  const refused = await handleRequest(post({ ...SENT, kind: 'check' }), ENV, deps);
  assert.equal(refused.status, 400);
  assert.deepEqual(await refused.json(), { ok: false, error: 'invalid', fields: ['online'] });
  assert.equal(sent.length, 0);

  const ok = await handleRequest(post({ ...SENT, kind: 'check', answers: { ...ANSWERS, online: 'https://www.example.ie' } }), ENV, deps);
  assert.equal(ok.status, 200);
  assert.match(sent[0].raw, /\r\nSubject: Website check request: Tidewell Plumbing, Drogheda\r\n/);
  assert.match(bodyOf(sent[0].raw), /Short request: a free website check/);
  assert.match(bodyOf(sent[0].raw), /Online now: https:\/\/www\.example\.ie/);
});

test('a short request keeps the trap field and the 5-second check', async () => {
  for (const extra of [{ website: 'http://spam.example' }, { elapsed: 1200 }]) {
    const { sent, deps } = setup();
    const response = await handleRequest(post({ ...SENT, ...extra }), ENV, deps);
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { ok: true });
    assert.equal(sent.length, 0);
  }
});

test('an unknown request kind is refused, and a short request cannot skip the short rules', async () => {
  const { sent, deps } = setup();
  const odd = await handleRequest(post({ ...SENT, kind: 'huge' }), ENV, deps);
  assert.equal(odd.status, 400);
  const empty = await handleRequest(post({ ...SENT, answers: { biz: 'Only a name' } }), ENV, deps);
  assert.equal(empty.status, 400);
  assert.deepEqual((await empty.json()).fields, ['town', 'name', 'email']);
  assert.equal(sent.length, 0);
});

test('came-from details are cleaned before they reach the email, and the full form accepts them too', async () => {
  const { sent, deps } = setup();
  const came = { page: '/book/', source: 'google\r\nBcc: x@evil.example', medium: 'cpc' };
  const response = await handleRequest(post({ answers: SAMPLE, website: '', elapsed: 90000, came }), ENV, deps);
  assert.equal(response.status, 200);
  const raw = sent[0].raw;
  assert.doesNotMatch(raw, /\r\nBcc:/);
  assert.match(raw, /\r\nSubject: Mockup brief: /);
  assert.match(bodyOf(raw), /\r\nCame from: \/book\/ · google Bcc: x@evil\.example\/cpc\r\n/);
});
