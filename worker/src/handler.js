/*
 * Takes the free-mockup form's answers from soterasdigital.com/book/, checks them with the
 * same rules as the form (hub/js/booking.js) and emails them as a brief. It keeps no copy.
 *
 * POST /book with JSON { answers, website, elapsed, kind, came }:
 *   answers  the form's answers, keyed by question id
 *   kind     omitted for the full form; "short" or "check" for the service pages' short form
 *            (booking.validateShort), where "check" also requires the website address
 *   came     optional { page, source, medium, campaign, term } from the visitor's UTM tags
 *   website  the hidden trap field, empty for a person
 *   elapsed  milliseconds between opening the page and pressing Send
 */
import booking from '../../hub/js/booking.js';
import { buildMessage } from './message.js';

const PATH = '/book';
const MAX_BODY_BYTES = 32 * 1024;
// Nobody answers four steps of questions this fast; automated form fillers do.
const MIN_ELAPSED_MS = 5000;

function reply(status, body, headers) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...headers },
  });
}

/*
 * env:  ALLOWED_ORIGIN, FROM_ADDRESS and TO_ADDRESS (see wrangler.jsonc).
 * deps: send(from, to, rawMessage), now() and messageId(), passed in so tests
 *       can run without Cloudflare.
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

  if (Number(request.headers.get('Content-Length') || 0) > MAX_BODY_BYTES) {
    return reply(413, { ok: false, error: 'too-large' }, cors);
  }
  const text = await request.text();
  if (new TextEncoder().encode(text).length > MAX_BODY_BYTES) {
    return reply(413, { ok: false, error: 'too-large' }, cors);
  }

  let payload;
  try {
    payload = JSON.parse(text);
  } catch {
    return reply(400, { ok: false, error: 'json' }, cors);
  }
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    return reply(400, { ok: false, error: 'json' }, cors);
  }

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

  const message = buildMessage({
    answers: check.answers,
    kind: kind === 'full' ? undefined : kind,
    came: booking.cleanCame(payload.came),
    from: env.FROM_ADDRESS,
    to: env.TO_ADDRESS,
    date: deps.now(),
    messageId: deps.messageId(),
  });
  try {
    await deps.send(env.FROM_ADDRESS, env.TO_ADDRESS, message);
  } catch (error) {
    // Log only the failure, never the visitor's answers.
    console.error('Sending the brief failed:', error && error.message);
    return reply(502, { ok: false, error: 'send' }, cors);
  }
  return reply(200, { ok: true }, cors);
}
