/*
 * Takes the free-mockup form's answers from soterasdigital.com/book/, checks them with the
 * same rules as the form (hub/js/booking.js) and emails them as a brief. It keeps no copy.
 *
 * POST /book with JSON { answers, website, elapsed, kind }:
 *   answers  the form's answers, keyed by question id
 *   kind     omitted for the detailed form; "short" for the quick form on /book/ and the service
 *            pages, or "check" for the website check (booking.validateShort), where "check" also
 *            requires the website address
 *   website  the hidden trap field, empty for a person
 *   elapsed  milliseconds between opening the page and pressing Send
 *
 * A detailed request with photos is sent as multipart/form-data instead: a "payload" field holding
 * that same JSON, and one file part per photo, named for its slot (main, gallery, logo or menu).
 * Photos stay binary from the form to the email, so the Worker never decodes base64 itself. Its
 * processing time still grows with the photo bytes: 19 ms for 4.95 MB on the deployed Worker, with
 * the email sent (worker/README.md).
 */
import booking from '../../hub/js/booking.js';
import { buildMessage, buildStructuredMessage } from './message.js';

const PATH = '/book';
const MAX_BODY_BYTES = 32 * 1024;
// A multipart request holds every photo, the answers and the parts' own framing.
const MAX_MULTIPART_BYTES = booking.MAX_PHOTOS_BYTES + 256 * 1024;
// Nobody fills in even the quick form this fast; automated form fillers do.
const MIN_ELAPSED_MS = 5000;

function parseJson(text) {
  try {
    const value = JSON.parse(text);
    return value && typeof value === 'object' && !Array.isArray(value) ? value : null;
  } catch {
    return null;
  }
}

/*
 * Checks a detailed request's photos: no more of each slot than the form allows, each a real JPEG
 * or PNG by its first bytes (never by its name or declared type), each within the size limit and
 * all within the total. Returns { photos } ready to attach, or { fields } naming what is wrong.
 */
async function checkPhotos(files) {
  const fields = new Set();
  const count = {};
  const seen = {};
  const found = [];
  let total = 0;
  for (const { slot, file } of files) {
    count[slot] = (count[slot] || 0) + 1;
    if (typeof file === 'string') {
      fields.add(slot);
      continue;
    }
    total += file.size;
    if (count[slot] > booking.PHOTO_SLOTS[slot] || file.size > booking.MAX_PHOTO_BYTES) {
      fields.add(slot);
      continue;
    }
    const kind = booking.photoKind(new Uint8Array(await file.slice(0, 8).arrayBuffer()));
    if (!kind) fields.add(slot);
    else found.push({ slot, kind, file });
  }
  if (total > booking.MAX_PHOTOS_BYTES) fields.add('photos');
  if (fields.size) return { fields: [...fields] };

  const photos = [];
  for (const { slot, kind, file } of found) {
    const index = seen[slot] || 0;
    seen[slot] = index + 1;
    photos.push({
      slot,
      name: booking.photoName(slot, index, kind),
      type: kind === 'png' ? 'image/png' : 'image/jpeg',
      content: await file.arrayBuffer(),
    });
  }
  return { photos };
}

function reply(status, body, headers) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...headers },
  });
}

/*
 * env:  ALLOWED_ORIGIN, FROM_ADDRESS and TO_ADDRESS (see wrangler.jsonc).
 * deps: send(from, to, rawMessage), sendWithPhotos(message), now() and messageId(), passed
 *       in so tests can run without Cloudflare.
 */
export async function handleRequest(request, env, deps) {
  const origin = request.headers.get('Origin');
  const allowed = Boolean(origin) && origin === env.ALLOWED_ORIGIN;
  const cors = allowed ? { 'Access-Control-Allow-Origin': origin, Vary: 'Origin' } : { Vary: 'Origin' };

  if (new URL(request.url).pathname !== PATH) {
    return reply(404, { ok: false, error: 'not-found' }, cors);
  }

  if (request.method === 'OPTIONS') {
    if (!allowed) return new Response(null, { status: 403, headers: cors });
    return new Response(null, {
      status: 204,
      headers: {
        ...cors,
        'Access-Control-Allow-Methods': 'POST',
        'Access-Control-Allow-Headers': 'Content-Type',
        'Access-Control-Max-Age': '86400',
      },
    });
  }

  if (request.method !== 'POST') {
    return reply(405, { ok: false, error: 'method' }, { ...cors, Allow: 'POST, OPTIONS' });
  }
  if (!allowed) return reply(403, { ok: false, error: 'origin' }, cors);

  const length = Number(request.headers.get('Content-Length') || 0);
  const multipart = (request.headers.get('Content-Type') || '').toLowerCase().startsWith('multipart/form-data');
  let payload;
  const files = [];

  if (multipart) {
    // A length is required, so a body bigger than the photos allow is refused before it is read.
    if (!(length > 0) || length > MAX_MULTIPART_BYTES) {
      return reply(413, { ok: false, error: 'too-large' }, cors);
    }
    let form;
    try {
      form = await request.formData();
    } catch {
      return reply(400, { ok: false, error: 'json' }, cors);
    }
    const text = form.get('payload');
    if (typeof text !== 'string' || new TextEncoder().encode(text).length > MAX_BODY_BYTES) {
      return reply(400, { ok: false, error: 'json' }, cors);
    }
    payload = parseJson(text);
    for (const slot of Object.keys(booking.PHOTO_SLOTS)) {
      for (const file of form.getAll(slot)) files.push({ slot, file });
    }
  } else {
    if (length > MAX_BODY_BYTES) return reply(413, { ok: false, error: 'too-large' }, cors);
    const text = await request.text();
    if (new TextEncoder().encode(text).length > MAX_BODY_BYTES) {
      return reply(413, { ok: false, error: 'too-large' }, cors);
    }
    payload = parseJson(text);
  }
  if (!payload) return reply(400, { ok: false, error: 'json' }, cors);

  // A filled-in trap field, or a form sent within seconds of opening the page, is a bot.
  // It gets the same answer as a person, so it learns nothing, and no email goes out.
  const trapped = typeof payload.website === 'string' && payload.website.trim() !== '';
  const tooFast = !(Number(payload.elapsed) >= MIN_ELAPSED_MS);
  if (trapped || tooFast) return reply(200, { ok: true }, cors);

  const kind = payload.kind === undefined ? 'full' : payload.kind;
  if (kind !== 'full' && !booking.SHORT_KINDS.includes(kind)) {
    return reply(400, { ok: false, error: 'invalid', fields: ['kind'] }, cors);
  }
  const check = kind === 'full' ? booking.validate(payload.answers) : booking.validateShort(payload.answers, kind);
  if (!check.ok) {
    return reply(400, { ok: false, error: 'invalid', fields: Object.keys(check.errors) }, cors);
  }

  if (files.length && kind !== 'full') {
    return reply(400, { ok: false, error: 'invalid', fields: ['photos'] }, cors);
  }
  const checked = await checkPhotos(files);
  if (checked.fields) {
    return reply(400, { ok: false, error: 'invalid', fields: checked.fields }, cors);
  }

  const common = { answers: check.answers, from: env.FROM_ADDRESS, to: env.TO_ADDRESS, date: deps.now() };
  try {
    if (checked.photos.length) {
      // With photos, the structured message hands the bytes to Cloudflare's email binding; that send still counts toward the Worker's CPU time (see the top of this file).
      await deps.sendWithPhotos(buildStructuredMessage({ ...common, photos: checked.photos }));
    } else {
      const message = buildMessage({
        ...common,
        kind: kind === 'full' ? undefined : kind,
        messageId: deps.messageId(),
      });
      await deps.send(env.FROM_ADDRESS, env.TO_ADDRESS, message);
    }
  } catch (error) {
    // Log only the failure, never the visitor's answers.
    console.error('Sending the brief failed:', error && error.message);
    return reply(502, { ok: false, error: 'send' }, cors);
  }
  return reply(200, { ok: true }, cors);
}
