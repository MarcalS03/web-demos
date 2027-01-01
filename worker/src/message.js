/*
 * Builds the brief email as a raw MIME message: plain UTF-8 text, base64 encoded,
 * with the visitor's address as Reply-To so a reply goes straight to them.
 */
import booking from '../../hub/js/booking.js';

const SENDER_NAME = 'Soteras Digital website';

function base64(text) {
  let binary = '';
  for (const byte of new TextEncoder().encode(text)) binary += String.fromCharCode(byte);
  return btoa(binary);
}

// A header value as RFC 2047 encoded words when it is not plain ASCII, folded so
// each word stays within the 75-character limit.
export function encodeHeader(text) {
  if (/^[\x20-\x7e]*$/.test(text)) return text;
  const words = [];
  let chunk = '';
  for (const char of text) {
    if (new TextEncoder().encode(chunk + char).length > 45) {
      words.push(chunk);
      chunk = '';
    }
    chunk += char;
  }
  if (chunk) words.push(chunk);
  return words.map((word) => `=?UTF-8?B?${base64(word)}?=`).join('\r\n ');
}

// The date the brief arrived, as YYYY-MM-DD in Irish time.
export function irishDate(date) {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Europe/Dublin',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(date);
}

function subjectFor(answers, kind) {
  // The referral tag is added after the cut so a long business name never trims it away.
  const referred = answers.ref ? ` (referred by ${answers.ref})` : '';
  const label = kind === 'check' ? 'Website check request' : kind ? 'Short mockup request' : 'Mockup brief';
  return `${label}: ${answers.biz}, ${answers.town}`.replace(/[\r\n]+/g, ' ').slice(0, 150)
    + referred.replace(/[\r\n]+/g, ' ');
}

// A detailed request with photos, as the structured message Cloudflare's email binding builds the MIME from.
// The photos stay binary and the binding builds the MIME, but reading and handing over the bytes still
// counts against the Worker's CPU time: 19 ms for 4.95 MB of photos on the deployed Worker.
export function buildStructuredMessage({ answers, photos, from, to, date }) {
  const brief = booking.buildBrief(answers, { forOwner: true, received: irishDate(date), photos });
  return {
    from: { email: from, name: SENDER_NAME },
    to,
    replyTo: answers.email,
    subject: subjectFor(answers),
    text: brief,
    attachments: photos.map((photo) => ({
      content: photo.content,
      filename: photo.name,
      type: photo.type,
      disposition: 'attachment',
    })),
  };
}

export function buildMessage({ answers, kind, from, to, date, messageId }) {
  // A detailed request reaching here has no photos, so its sections say so.
  const brief = booking.buildBrief(answers, {
    forOwner: true, received: irishDate(date), kind, photos: kind ? undefined : [],
  });
  const subject = subjectFor(answers, kind);
  const domain = from.split('@')[1];
  const body = base64(brief.replace(/\r?\n/g, '\r\n')).replace(/.{76}(?=.)/g, '$&\r\n');

  return [
    `From: ${SENDER_NAME} <${from}>`,
    `To: ${to}`,
    `Reply-To: ${answers.email}`,
    `Subject: ${encodeHeader(subject)}`,
    `Date: ${date.toUTCString().replace('GMT', '+0000')}`,
    `Message-ID: <${messageId}@${domain}>`,
    'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=utf-8',
    'Content-Transfer-Encoding: base64',
    '',
    body,
    '',
  ].join('\r\n');
}
