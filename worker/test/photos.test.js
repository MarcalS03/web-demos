// Tests for a detailed request that carries photos: sent as multipart/form-data, checked by content and
// size, and attached to the brief email. Stand-ins replace Cloudflare's email binding only.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { handleRequest } from '../src/handler.js';
import { DETAILED } from './sample.js';
import { multipartRequest, photo, JPEG_HEADER, PNG_HEADER } from './multipart.js';

const ENV = {
  ALLOWED_ORIGIN: 'https://soterasdigital.com',
  FROM_ADDRESS: 'website@forms.soterasdigital.com',
  TO_ADDRESS: 'hello@soterasdigital.com',
};
const MB = 1024 * 1024;

function setup() {
  const plain = [];
  const withPhotos = [];
  const deps = {
    send: async (from, to, raw) => { plain.push({ from, to, raw }); },
    sendWithPhotos: async (message) => { withPhotos.push(message); },
    now: () => new Date('2027-01-02T10:00:00Z'),
    messageId: () => 'test-id',
  };
  return { plain, withPhotos, deps };
}

const PAYLOAD = { answers: DETAILED, website: '', elapsed: 900000 };

// Source: the approved plan, "With uploads, the Worker accepts a files list ... It attaches them to the brief email."
test('photos are attached to the brief by slot, named for what they are, with their bytes unchanged', async () => {
  const { plain, withPhotos, deps } = setup();
  const main = photo(JPEG_HEADER, 40000, 1);
  const gallery = [photo(JPEG_HEADER, 50000, 2), photo(PNG_HEADER, 30000, 3)];
  const logo = photo(PNG_HEADER, 20000, 4);
  const response = await handleRequest(await multipartRequest(PAYLOAD, { main: [main], gallery, logo: [logo] }), ENV, deps);

  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { ok: true });
  assert.equal(plain.length, 0, 'the plain message is only for requests without photos');
  assert.equal(withPhotos.length, 1);
  const message = withPhotos[0];
  assert.deepEqual(message.from, { email: ENV.FROM_ADDRESS, name: 'Soteras Digital website' });
  assert.equal(message.to, ENV.TO_ADDRESS);
  assert.equal(message.replyTo, 'carmel@example.com');
  assert.equal(message.subject, 'Mockup brief: Harbour Counselling, Carlingford, Co. Louth');
  assert.deepEqual(
    message.attachments.map((a) => [a.filename, a.type, a.disposition]),
    [
      ['main-photo.jpg', 'image/jpeg', 'attachment'],
      ['gallery-1.jpg', 'image/jpeg', 'attachment'],
      ['gallery-2.png', 'image/png', 'attachment'],
      ['logo.png', 'image/png', 'attachment'],
    ],
  );
  const bytes = (attachment) => new Uint8Array(attachment.content);
  assert.deepEqual(bytes(message.attachments[0]), main);
  assert.deepEqual(bytes(message.attachments[2]), gallery[1]);
  assert.match(message.text, /\n## Photos\nMain photo: main-photo\.jpg\nGallery: gallery-1\.jpg, gallery-2\.png\nLogo: logo\.png\n/);
  assert.match(message.text, /\n## Still missing\nNothing: build from the answers\.\n/);
});

test('a picked gallery with no photos sent is listed as missing in a detailed request without photos', async () => {
  const { plain, withPhotos, deps } = setup();
  const response = await handleRequest(await multipartRequest(PAYLOAD, {}), ENV, deps);
  assert.equal(response.status, 200);
  assert.equal(withPhotos.length, 0);
  assert.equal(plain.length, 1);
  const text = new TextDecoder().decode(Uint8Array.from(atob(plain[0].raw.split('\r\n\r\n')[1].replace(/\r\n/g, '')), (c) => c.charCodeAt(0)));
  assert.match(text, /\r\n## Still missing\r\nPhoto gallery: picked, no photos sent\r\n/);
});

test('a photo is judged by its content: a GIF named photo.jpg is refused and nothing is sent', async () => {
  const { plain, withPhotos, deps } = setup();
  const gif = photo(new TextEncoder().encode('GIF89a'), 5000, 5);
  const response = await handleRequest(await multipartRequest(PAYLOAD, { main: [gif] }, { name: 'photo.jpg', type: 'image/jpeg' }), ENV, deps);
  assert.equal(response.status, 400);
  assert.deepEqual(await response.json(), { ok: false, error: 'invalid', fields: ['main'] });
  assert.equal(plain.length + withPhotos.length, 0);
});

test('a photo over 1.5 MB is refused, one at exactly 1.5 MB is kept', async () => {
  const over = setup();
  const refused = await handleRequest(await multipartRequest(PAYLOAD, { main: [photo(JPEG_HEADER, 1.5 * MB + 1, 6)] }), ENV, over.deps);
  assert.equal(refused.status, 400);
  assert.deepEqual((await refused.json()).fields, ['main']);
  assert.equal(over.withPhotos.length, 0);

  const exact = setup();
  const kept = await handleRequest(await multipartRequest(PAYLOAD, { main: [photo(JPEG_HEADER, 1.5 * MB, 7)] }), ENV, exact.deps);
  assert.equal(kept.status, 200);
  assert.equal(exact.withPhotos.length, 1);
});

test('photos totalling over 10 MB are refused even when each is within its limit', async () => {
  const { withPhotos, deps } = setup();
  // Seven photos of 1.45 MB are 10.15 MB in all: over the total, but not so large the body is refused unread.
  const big = () => photo(JPEG_HEADER, 1.45 * MB, 8);
  const response = await handleRequest(await multipartRequest(PAYLOAD, { main: [big()], gallery: [big(), big(), big(), big(), big()], logo: [big()] }), ENV, deps);
  assert.equal(response.status, 400);
  assert.deepEqual((await response.json()).fields, ['photos']);
  assert.equal(withPhotos.length, 0);
});

test('more photos than a box allows are refused: a seventh gallery photo, a second logo', async () => {
  const gallery = Array.from({ length: 7 }, (_, i) => photo(JPEG_HEADER, 3000, 10 + i));
  const a = setup();
  const tooMany = await handleRequest(await multipartRequest(PAYLOAD, { gallery }), ENV, a.deps);
  assert.deepEqual((await tooMany.json()).fields, ['gallery']);

  const b = setup();
  const twoLogos = await handleRequest(await multipartRequest(PAYLOAD, { logo: [photo(PNG_HEADER, 3000, 20), photo(PNG_HEADER, 3000, 21)] }), ENV, b.deps);
  assert.deepEqual((await twoLogos.json()).fields, ['logo']);
  assert.equal(a.withPhotos.length + b.withPhotos.length, 0);
});

test('a short request with photos is refused, and a bot still gets a normal answer with no email', async () => {
  const short = setup();
  const refused = await handleRequest(await multipartRequest({ ...PAYLOAD, kind: 'short', answers: { biz: 'Bloom', town: 'Drogheda', name: 'Aoife', email: 'aoife@example.com' } }, { main: [photo(JPEG_HEADER, 3000, 30)] }), ENV, short.deps);
  assert.equal(refused.status, 400);
  assert.deepEqual((await refused.json()).fields, ['photos']);

  const bot = setup();
  const trapped = await handleRequest(await multipartRequest({ ...PAYLOAD, website: 'http://spam.example' }, { main: [photo(JPEG_HEADER, 3000, 31)] }), ENV, bot.deps);
  assert.equal(trapped.status, 200);
  assert.equal(bot.plain.length + bot.withPhotos.length + short.plain.length + short.withPhotos.length, 0);
});

test('a multipart body with no length, or one far over the photo limit, is refused before it is read', async () => {
  const { deps } = setup();
  const noLength = await handleRequest(await multipartRequest(PAYLOAD, {}, { length: false }), ENV, deps);
  assert.equal(noLength.status, 413);
  const huge = new Request('https://forms.soterasdigital.com/book', {
    method: 'POST',
    headers: { 'Content-Type': 'multipart/form-data; boundary=x', 'Content-Length': String(11 * MB), Origin: ENV.ALLOWED_ORIGIN },
    body: 'x',
  });
  assert.equal((await handleRequest(huge, ENV, deps)).status, 413);
});

test('a multipart request still needs the site as its origin and a payload field', async () => {
  const { withPhotos, deps } = setup();
  const wrongOrigin = await handleRequest(await multipartRequest(PAYLOAD, { main: [photo(JPEG_HEADER, 3000, 40)] }, { origin: 'https://evil.example' }), ENV, deps);
  assert.equal(wrongOrigin.status, 403);
  const noPayload = await handleRequest(await multipartRequest(null, {}), ENV, deps);
  assert.equal(noPayload.status, 400);
  assert.equal(withPhotos.length, 0);
});
