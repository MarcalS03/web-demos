// Tests for the shared question list and brief (hub/js/booking.js), which the /book/ form and the Worker both use.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import booking from '../../hub/js/booking.js';
import { SAMPLE } from './sample.js';

test('the approved question set: 17 questions over 4 steps, 7 of them required', () => {
  assert.equal(booking.QUESTIONS.length, 17);
  assert.deepEqual(booking.STEPS, ['Your business', 'What the site needs', 'The look', 'Timing and contact']);
  assert.deepEqual(
    booking.QUESTIONS.filter((q) => q.required).map((q) => q.id),
    ['biz', 'town', 'what', 'goal', 'feel', 'name', 'email'],
  );
  assert.equal(booking.QUESTIONS.some((q) => /phone/i.test(q.label)), false, 'the phone question was removed');
  // Contact details come last.
  assert.deepEqual(booking.QUESTIONS.filter((q) => q.step === 3).map((q) => q.id), ['when', 'domain', 'ref', 'name', 'email', 'extra']);
});

test('validate accepts the sample answers unchanged', () => {
  const result = booking.validate(SAMPLE);
  assert.equal(result.ok, true);
  assert.deepEqual(result.errors, {});
  assert.deepEqual(result.answers, SAMPLE);
});

test('validate names every missing required answer', () => {
  const result = booking.validate({ biz: '  ', pages: [] });
  assert.equal(result.ok, false);
  assert.deepEqual(result.errors, {
    biz: 'required', town: 'required', what: 'required', goal: 'required',
    feel: 'required', name: 'required', email: 'required',
  });
});

test('validate rejects a bad email, too many feelings, over-long text and wrong types', () => {
  const result = booking.validate({
    ...SAMPLE,
    email: 'sean@example',
    feel: ['Premium', 'Bold', 'Calm and natural'],
    biz: 'x'.repeat(121),
    pages: 'About us',
    town: 42,
  });
  assert.deepEqual(result.errors, {
    email: 'invalid', feel: 'too-many', biz: 'too-long', pages: 'invalid', town: 'invalid',
  });
});

test('validate refuses addresses that could break an email header', () => {
  for (const email of ['a@b.ie\r\nBcc: x@y.ie', 'Sean <sean@example.com>', 'a,b@example.com', 'a@b@c.ie']) {
    assert.equal(booking.validate({ ...SAMPLE, email }).errors.email, 'invalid', email);
  }
});

test('validate tidies whitespace: one line where a field is one line, kept lines in long answers', () => {
  const result = booking.validate({
    ...SAMPLE,
    biz: "  Murphy's \n Barbers ",
    what: 'Line one\r\nLine two\r\n',
    feel: [' Bold ', ''],
    unknown: 'ignored',
  });
  assert.equal(result.answers.biz, "Murphy's Barbers");
  assert.equal(result.answers.what, 'Line one\nLine two');
  assert.deepEqual(result.answers.feel, ['Bold']);
  assert.equal('unknown' in result.answers, false);
});

test('validate leaves out optional answers that are empty', () => {
  const { answers } = booking.validate({ ...SAMPLE, likes: '', pages: [], colours: '   ' });
  assert.equal('likes' in answers, false);
  assert.equal('pages' in answers, false);
  assert.equal('colours' in answers, false);
});

test('the owner brief matches the approved example', () => {
  const expected = [
    "# Mockup brief: Murphy's Barbers, Dundalk, Co. Louth",
    'Received 2026-12-11 from the website form',
    '',
    '## Contact',
    'Name: Sean Murphy',
    'Email: sean@example.com',
    '',
    '## Business',
    'What they do: Traditional barber shop on Clanbrassil Street. Walk-ins and appointments, hot towel shaves, kids cuts.',
    'Online now: https://www.facebook.com/murphysbarbers',
    'Main goal for visitors: Book an appointment',
    '',
    '## Look',
    'Feel: Traditional and trusted, Warm and friendly',
    'Sites they like: https://example.com - I like the big photo at the top and the price list.',
    'Logo and colours: Logo only; Dark green and cream',
    'Photos: A few phone photos',
    '',
    '## Site',
    'Wants on the site: Services and prices, Photo gallery, Customer reviews, Online booking, Opening hours and map',
    'Size: Up to 5 pages (from €250)',
    'Wanted by: Within a month',
    'Domain: Yes, murphysbarbers.ie',
    '',
    '## Notes',
    'Closed Mondays.',
    '',
    '## For the mockup',
    'Homepage sections: Hero with "Book an appointment" button > Services and prices > Photo gallery > Customer reviews > Contact',
    'Build from the lookup. Leave out what you could not find. Use their own photos from their site or Facebook, and photos tagged "Sample photo" where there are none.',
    'Keep it lean: 3 to 4 sections, plenty of white space.',
    '',
    'Privacy: sent with the notice at https://soterasdigital.com/privacy.html. Delete if no project within 12 months.',
  ].join('\n');
  assert.equal(booking.buildBrief(SAMPLE, { forOwner: true, received: '2026-12-11' }), expected);
});

test('a brief with only the required answers skips empty lines and sections', () => {
  const brief = booking.buildBrief({
    biz: 'Bloom', town: 'Drogheda', what: 'Florist.', goal: 'Call or message me',
    feel: ['Calm and natural'], name: 'Aoife', email: 'aoife@example.com',
    domain: 'No, I need one', domainname: 'ignored.ie',
  }, { forOwner: true });
  assert.match(brief, /^# Mockup brief: Bloom, Drogheda\n\n## Contact/);
  assert.doesNotMatch(brief, /Online now|Sites they like|## Notes|ignored\.ie/);
  assert.match(brief, /## Site\nDomain: No, I need one\n/);
  assert.match(brief, /Hero with "Call or message me" button > \(pick up to 3 sections that suit the business\) > Contact/);
});

test('the visitor copy of the brief leaves out the owner notes', () => {
  const brief = booking.buildBrief(SAMPLE);
  assert.doesNotMatch(brief, /Received|For the mockup|Delete if no project/);
  assert.match(brief, /## Notes\nClosed Mondays\.$/);
});

function decodeMailto(href) {
  const url = new URL(href);
  return {
    to: url.pathname,
    subject: decodeURIComponent(url.search.match(/subject=([^&]*)/)[1]),
    body: decodeURIComponent(url.search.match(/body=([^&]*)/)[1]),
  };
}

test('"Book by email" is the approved numbered template, short enough for every email app', () => {
  const href = booking.bookByEmailHref('hello@soterasdigital.com');
  assert.ok(href.length < 2000, `${href.length} characters`);
  const mail = decodeMailto(href);
  assert.equal(mail.to, 'hello@soterasdigital.com');
  assert.equal(mail.subject, 'Free mockup request - [your business name]');
  assert.ok(mail.body.startsWith("Hi Marcal,\n\nI'd like a free homepage mockup. My answers are below. Skip anything you're not sure about.\n\n1. Business name:\n\n2. Town or area we serve:\n\n"));
  assert.match(mail.body, /\n13\. Our web address \(domain\), if we have one:\n\n14\. Who referred me, if anyone:\n\n15\. Anything else:\n\nMy name:\n\n\(I only use your answers/);
});

test('the filled-in form as an email carries the brief', () => {
  const { href, shortened } = booking.answersByEmail('hello@soterasdigital.com', SAMPLE);
  assert.equal(shortened, false);
  const mail = decodeMailto(href);
  assert.equal(mail.subject, "Free mockup request - Murphy's Barbers");
  assert.ok(mail.body.includes(booking.buildBrief(SAMPLE)));
  assert.ok(mail.body.endsWith('Privacy notice: https://soterasdigital.com/privacy.html)'));
});

const MARKER = '[shortened - please add the rest here]';

test('long answers are shortened in the email, with a marker, so the link stays short enough', () => {
  const answers = { ...SAMPLE, what: 'w'.repeat(2000), likes: 'l'.repeat(2000), extra: 'e'.repeat(300) };
  const { href, shortened } = booking.answersByEmail('hello@soterasdigital.com', answers);
  assert.equal(shortened, true);
  assert.ok(href.length <= booking.MAILTO_LIMIT, `${href.length} characters`);
  assert.ok(href.length > booking.MAILTO_LIMIT - 100, 'keeps as much of the answers as fits');
  const { body } = decodeMailto(href);
  assert.match(body, new RegExp(`What they do: w+ \\${MARKER.slice(0, -1)}\\]`));
  assert.match(body, new RegExp(`Sites they like: l+ \\${MARKER.slice(0, -1)}\\]`));
  // The shorter answer is cut less, or not at all: the longest ones give way first.
  const kept = (letter) => body.match(new RegExp(`${letter}{20,}`))[0].length;
  assert.ok(kept('e') >= kept('w'));
  // Everything else is untouched.
  assert.ok(body.includes('Name: Sean Murphy\nEmail: sean@example.com'));
});

test('non-ASCII answers are measured encoded, and emoji are never split', () => {
  const answers = { ...SAMPLE, what: 'Peluquería en Dundalk, ¡cortes clásicos! 💈'.repeat(45), extra: 'Fáilte 😀'.repeat(200) };
  const { href, shortened } = booking.answersByEmail('hello@soterasdigital.com', answers);
  assert.equal(shortened, true);
  assert.ok(href.length <= booking.MAILTO_LIMIT, `${href.length} characters`);
  const { body } = decodeMailto(href);
  assert.ok(body.includes('What they do: Peluquería en Dundalk'));
  assert.equal(body.split(MARKER).length - 1, 2);
  assert.doesNotMatch(body, /\uFFFD/);
});

test('apostrophes are counted as the browser sends them, so the link stays short enough', () => {
  // Browsers send ' in a mailto link as %27, so the link must already carry it that way to be measured right.
  const answers = { ...SAMPLE, what: "We're O'Neill's, Dundalk's barbers. ".repeat(60), extra: "'".repeat(1990) };
  const { href, shortened } = booking.answersByEmail('hello@soterasdigital.com', answers);
  assert.equal(shortened, true);
  assert.doesNotMatch(href, /'/);
  assert.ok(href.length <= booking.MAILTO_LIMIT, `${href.length} characters`);
  assert.ok(decodeMailto(href).body.includes("What they do: We're O'Neill's"));
});

test('the referral question is optional, sits before the name and is kept as one tidy line', () => {
  const ref = booking.QUESTIONS.find((q) => q.id === 'ref');
  assert.equal(ref.step, 3);
  assert.equal(ref.type, 'text');
  assert.equal(Boolean(ref.required), false);
  assert.equal(ref.label, 'Did someone refer you?');
  assert.equal(ref.hint, 'Their name, or the code on the card they gave you.');
  const ids = booking.QUESTIONS.map((q) => q.id);
  assert.ok(ids.indexOf('ref') < ids.indexOf('name'));
  const result = booking.validate({ ...SAMPLE, ref: '  EXAMPLE \n' });
  assert.equal(result.ok, true);
  assert.equal(result.answers.ref, 'EXAMPLE');
  assert.equal(booking.validate({ ...SAMPLE, ref: 'x'.repeat(121) }).errors.ref, 'too-long');
  assert.equal('ref' in booking.validate(SAMPLE).answers, false);
});

test('the brief says who referred the visitor right under the received line, and in the email fallback', () => {
  const owner = booking.buildBrief({ ...SAMPLE, ref: 'EXAMPLE' }, { forOwner: true, received: '2026-12-11' }).split('\n');
  assert.deepEqual(owner.slice(0, 3), [
    "# Mockup brief: Murphy's Barbers, Dundalk, Co. Louth",
    'Received 2026-12-11 from the website form',
    'Referred by: EXAMPLE',
  ]);
  const { href } = booking.answersByEmail('hello@soterasdigital.com', { ...SAMPLE, ref: 'EXAMPLE' });
  assert.ok(decodeMailto(href).body.includes('\nReferred by: EXAMPLE\n'));
  assert.equal(booking.buildBrief(SAMPLE).includes('Referred by'), false);
});

// Source: the captain's tracking choice - each request says which ad campaign brought it.
test('validate keeps a well-formed campaign code and landing page, and drops anything else', () => {
  const good = booking.validate({ ...SAMPLE, src: 'ads-b', landing: '/fix-my-website/' });
  assert.equal(good.ok, true);
  assert.equal(good.answers.src, 'ads-b');
  assert.equal(good.answers.landing, '/fix-my-website/');

  const bad = booking.validate({ ...SAMPLE, src: 'ads b\nBcc: x@example.com', landing: 'https://evil.example/' });
  assert.equal(bad.ok, true, 'a doctored link never stops a real request');
  assert.equal('src' in bad.answers, false);
  assert.equal('landing' in bad.answers, false);
  assert.equal('src' in booking.validate(SAMPLE).answers, false);
});

test('the brief names the ad campaign under the received line, and leaves the referral question alone', () => {
  const brief = booking.buildBrief({ ...SAMPLE, ref: 'CARD1', src: 'ads-c', landing: '/websites-for-trades/' }, { forOwner: true, received: '2026-12-27' }).split('\n');
  assert.equal(brief[2], 'Referred by: CARD1');
  assert.equal(brief[3], 'Ad campaign: ads-c (landed on /websites-for-trades/)');
  assert.equal(booking.buildBrief(SAMPLE).includes('Ad campaign'), false);
});

test('the form never asks about the campaign: no question carries it', () => {
  assert.equal(booking.QUESTIONS.some((q) => q.id === 'src' || q.id === 'landing'), false);
  assert.deepEqual(booking.HIDDEN.map((f) => f.id), ['src', 'landing']);
});

// Source: the captain's choice that "Book by email" drafts carry the campaign too.
test('the Book by email draft names the ad campaign on an ad visit, and only a well-formed one', () => {
  const plain = decodeMailto(booking.bookByEmailHref('hello@soterasdigital.com'));
  assert.equal(plain.body.includes('Ad campaign'), false);
  const ad = decodeMailto(booking.bookByEmailHref('hello@soterasdigital.com', { src: 'ads-a', landing: '/' }));
  assert.match(ad.body, /My name:\n\nAd campaign: ads-a \(landed on \/\)\n\n\(I only use your answers/);
  const forged = decodeMailto(booking.bookByEmailHref('hello@soterasdigital.com', { src: 'x y\nBcc: z', landing: '/' }));
  assert.equal(forged.body.includes('Ad campaign'), false);
});

// The longest real ad draft: ads-c landing on the longest page path. Plain drafts are held under 2,000 characters.
test('the longest ad draft of Book by email stays under the 2,000-character link bound', () => {
  const href = booking.bookByEmailHref('hello@soterasdigital.com', { src: 'ads-c', landing: '/websites-for-cafes-and-restaurants/' });
  assert.ok(href.length < 2000, `${href.length} characters`);
});
