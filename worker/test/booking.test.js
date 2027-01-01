// Tests for the shared question list and brief (hub/js/booking.js), which the /book/ form and the Worker both use.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import booking from '../../hub/js/booking.js';
import { SAMPLE, DETAILED } from './sample.js';

// Source: the approved plan for the two forms: the detailed form's six steps and its 15 new optional questions.
test('the approved question set: six steps, the same 7 required questions and 15 new optional ones', () => {
  assert.deepEqual(booking.STEPS, ['Your business', 'What the site needs', 'About you', 'Your sections', 'The look', 'Timing and contact']);
  assert.deepEqual(
    booking.QUESTIONS.filter((q) => q.required).map((q) => q.id),
    ['biz', 'town', 'what', 'goal', 'feel', 'name', 'email'],
  );
  const NEW = ['about', 'years', 'quals', 'mainphoto', 'faq', 'services', 'menu', 'gallery', 'reviews', 'booklink', 'hours', 'address', 'logo', 'phone', 'emailshow'];
  for (const id of NEW) {
    const q = booking.QUESTIONS.find((item) => item.id === id);
    assert.ok(q, id);
    assert.equal(Boolean(q.required), false, `${id} is optional`);
  }
  // Today's 17 questions, minus the dropped photos question, plus the 15 new ones and the menu box's photo upload.
  assert.equal(booking.QUESTIONS.length, 17 - 1 + NEW.length + 1);
  assert.equal(booking.QUESTIONS.some((q) => q.id === 'photos'), false, 'the photos question was dropped: uploads replace it');
  const steps = (n) => booking.QUESTIONS.filter((q) => q.step === n).map((q) => q.id);
  assert.deepEqual(steps(2), ['about', 'years', 'quals', 'mainphoto', 'faq']);
  assert.deepEqual(steps(3), ['services', 'menu', 'menuphoto', 'gallery', 'reviews', 'booklink', 'hours', 'address']);
  assert.deepEqual(steps(4), ['feel', 'likes', 'brand', 'logo']);
  // Contact details come last.
  assert.deepEqual(steps(5), ['when', 'domain', 'ref', 'name', 'email', 'phone', 'emailshow', 'extra']);
});

test('step 2 renames Menu to Food or drinks menu and drops Questions and answers', () => {
  const pages = booking.QUESTIONS.find((q) => q.id === 'pages').options;
  assert.deepEqual(pages, ['About us', 'Services and prices', 'Food or drinks menu', 'Photo gallery', 'Customer reviews', 'Online booking', 'Opening hours and map', 'Contact form']);
});

test('each step 4 box shows only for the section it belongs to, and the logo box only for a logo', () => {
  const shown = (pages, brand) => booking.QUESTIONS.filter((item) => item.showWhen && booking.isShown(item, { pages, brand })).map((item) => item.id);
  assert.deepEqual(shown(['Services and prices', 'Opening hours and map'], 'Neither yet'), ['services', 'hours', 'address']);
  assert.deepEqual(shown(['Food or drinks menu', 'Photo gallery', 'Customer reviews', 'Online booking'], 'Logo only'), ['menu', 'menuphoto', 'gallery', 'reviews', 'booklink', 'logo']);
  assert.deepEqual(shown([], undefined), []);
  assert.equal(booking.isShown(booking.QUESTIONS.find((item) => item.id === 'about'), {}), true);
});

test('photos are not answers: validate leaves them out and checks the new boxes like the others', () => {
  const result = booking.validate({ ...DETAILED, mainphoto: 'x.jpg', gallery: ['a.jpg'], logo: 'y.png' });
  assert.equal(result.ok, true);
  assert.deepEqual(result.answers, DETAILED);
  const over = booking.validate({ ...DETAILED, services: 's'.repeat(2001), years: 'y'.repeat(121), emailshow: 'not-an-email' });
  assert.deepEqual(over.errors, { services: 'too-long', years: 'too-long', emailshow: 'invalid' });
  assert.equal(booking.validate({ ...SAMPLE, about: '', services: '  ' }).ok, true, 'a blank new box never fails a request');
});

test('a photo is a JPEG or PNG by its first bytes, whatever its name says', () => {
  assert.equal(booking.photoKind(Uint8Array.from([0xFF, 0xD8, 0xFF, 0xE0, 0, 0x10])), 'jpg');
  assert.equal(booking.photoKind(Uint8Array.from([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0])), 'png');
  assert.equal(booking.photoKind(new TextEncoder().encode('GIF89a......')), null);
  assert.equal(booking.photoKind(new TextEncoder().encode('<svg xmlns=')), null);
  assert.equal(booking.photoKind(Uint8Array.from([0x89, 0x50, 0x4E])), null);
});

test('attachments are named by slot and position, within the stated limits', () => {
  assert.deepEqual(booking.PHOTO_SLOTS, { main: 1, gallery: 6, logo: 1, menu: 1 });
  assert.equal(booking.MAX_PHOTO_BYTES, 1.5 * 1024 * 1024);
  assert.equal(booking.MAX_PHOTOS_BYTES, 10 * 1024 * 1024);
  assert.deepEqual(
    [['main', 0, 'jpg'], ['gallery', 0, 'jpg'], ['gallery', 2, 'png'], ['logo', 0, 'png'], ['menu', 0, 'jpg']].map((args) => booking.photoName(...args)),
    ['main-photo.jpg', 'gallery-1.jpg', 'gallery-3.png', 'logo.png', 'menu-photo.jpg'],
  );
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
    'Detailed request: a free mockup, sent from the detailed form',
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
    '## Still missing',
    'Services and prices: picked, no services given',
    'Photo gallery: picked, no photos sent',
    'Customer reviews: picked, no reviews given',
    'Online booking: picked, no booking link given',
    'Opening hours and map: picked, no opening hours given',
    '',
    '## Before the mockup',
    "Build from their answers and photos. Look up their website, Facebook page and Google listing only for what's still missing. Ask nothing before the mockup.",
    '',
    '## For the mockup',
    'Homepage sections: Hero with "Book an appointment" button > Services and prices > Photo gallery > Customer reviews > Contact',
    'Use their own words and photos. Leave out what they did not give. Where a photo is missing, use one tagged "Sample photo".',
    'Keep it lean: 3 to 4 sections, plenty of white space.',
    '',
    'Privacy: sent with the notice at https://soterasdigital.com/privacy.html. Delete if no project within 12 months.',
  ].join('\n');
  assert.equal(booking.buildBrief(SAMPLE, { forOwner: true, received: '2026-12-11', photos: [] }), expected);
});

// Source: the approved plan, "How each form turns into the brief I build from".
test('a filled-in detailed brief has About, Sections, Show on the site and Photos, and lists nothing as missing', () => {
  const photos = [
    { slot: 'main', name: 'main-photo.jpg' },
    { slot: 'gallery', name: 'gallery-1.jpg' },
    { slot: 'gallery', name: 'gallery-2.png' },
    { slot: 'logo', name: 'logo.png' },
  ];
  const brief = booking.buildBrief(DETAILED, { forOwner: true, received: '2027-01-02', photos });
  assert.match(brief, /\n## About\nA few lines: I trained in Dublin .*\nYears doing this: 12 years\nQualifications: Accredited member of the IACP\n/);
  assert.match(brief, /\n## Sections\nServices and prices: First session, 60 minutes, €70\nFollow-up session, 50 minutes, €60\nReviews: Anne, Louth: a calm, careful listener\.\nCommon questions: Do you offer online sessions\? Yes, by video\.\nOpening hours: Mon to Thu 10am to 6pm\nAddress for the map: 4 Main Street, Carlingford, Co\. Louth\n/);
  assert.match(brief, /\n## Show on the site\nPhone: 087 123 4567\nEmail: hello@harbourcounselling\.example\n/);
  assert.match(brief, /\n## Photos\nMain photo: main-photo\.jpg\nGallery: gallery-1\.jpg, gallery-2\.png\nLogo: logo\.png\n/);
  assert.match(brief, /\n## Still missing\nNothing: build from the answers\.\n/);
  // Sections with content come first in the homepage outline, kept to three.
  assert.match(brief, /Homepage sections: Hero with "Book an appointment" button > About us > Services and prices > Photo gallery > Contact\n/);
});

test('a picked section left blank is listed as still missing, and a section not picked never is', () => {
  const blank = { ...DETAILED, services: '', reviews: '', hours: '', pages: ['Services and prices', 'Customer reviews', 'Food or drinks menu', 'Online booking'] };
  const brief = booking.buildBrief(blank, { forOwner: true, photos: [] });
  assert.match(brief, /\n## Still missing\nServices and prices: picked, no services given\nFood or drinks menu: picked, no menu given\nCustomer reviews: picked, no reviews given\nOnline booking: picked, no booking link given\n\n/);
  assert.doesNotMatch(brief, /picked, no opening hours|Photo gallery: picked/);
  // A menu photo counts as the menu.
  const withPhoto = booking.buildBrief({ ...blank, menu: '' }, { forOwner: true, photos: [{ slot: 'menu', name: 'menu-photo.jpg' }] });
  assert.doesNotMatch(withPhoto, /Food or drinks menu: picked/);
  assert.match(withPhoto, /Menu photo: menu-photo\.jpg/);
});

test('a brief with only the required answers skips empty lines and sections', () => {
  const brief = booking.buildBrief({
    biz: 'Bloom', town: 'Drogheda', what: 'Florist.', goal: 'Call or message me',
    feel: ['Calm and natural'], name: 'Aoife', email: 'aoife@example.com',
    domain: 'No, I need one', domainname: 'ignored.ie',
  }, { forOwner: true });
  assert.match(brief, /^# Mockup brief: Bloom, Drogheda\nDetailed request: a free mockup, sent from the detailed form\n\n## Contact/);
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
  assert.ok(href.length <= booking.MAILTO_LIMIT, `${href.length} characters`);
  const mail = decodeMailto(href);
  assert.equal(mail.to, 'hello@soterasdigital.com');
  assert.equal(mail.subject, 'Free mockup request - [your business name]');
  assert.ok(mail.body.startsWith("Hi Marcal,\n\nI'd like a free homepage mockup. Answers are below, and my photos and logo are attached. Skip anything you're unsure of.\n\n1. Business name:\n\n2. Town or area:\n\n"));
  // The content boxes of the detailed form are in the email too, ahead of the closing lines.
  for (const line of ['A few lines about you', 'Services and prices, one per line', 'Two or three reviews to show', 'Opening hours and address for the map', 'Phone to show on the site']) {
    assert.ok(mail.body.includes(`. ${line}:\n\n`), line);
  }
  assert.match(mail.body, /\n19\. Phone to show on the site:\n\n20\. Anything else:\n\nMy name:\n\n\(I only use your answers/);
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
  assert.equal(ref.step, 5);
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

// The longest real ad draft: ads-c landing on the longest page path.
test('the longest ad draft of Book by email stays under the 1,900-character link cap', () => {
  const href = booking.bookByEmailHref('hello@soterasdigital.com', { src: 'ads-c', landing: '/websites-for-cafes-and-restaurants/' });
  assert.ok(href.length <= 1900, `${href.length} characters`);
  assert.equal(booking.MAILTO_LIMIT, 1900);
});

// Source: the review of the two forms: a full detailed fill must still fit the fallback link's limit.
test('the email fallback for a detailed fill with every box answered stays within the link limit', () => {
  const full = { ...DETAILED };
  for (const q of booking.QUESTIONS) {
    if (q.type === 'upload' || full[q.id]) continue;
    if (q.type === 'many') full[q.id] = q.options.slice(0, q.max || 2);
    else if (q.type === 'one') full[q.id] = q.options[0];
    else if (q.type === 'url') full[q.id] = 'https://example.com/page';
    else if (q.type === 'email') full[q.id] = 'someone@example.com';
    else full[q.id] = 'Peluquería ¡clásica! '.repeat(q.type === 'long' ? 14 : 3);
  }
  full.services = 'Primera sesión, 60 minutos, €70\n'.repeat(12);
  const { href, shortened } = booking.answersByEmail('hello@soterasdigital.com', booking.validate(full).answers);
  assert.equal(shortened, true);
  assert.ok(href.length <= booking.MAILTO_LIMIT, `${href.length} characters`);
  const { body } = decodeMailto(href);
  assert.ok(body.includes('Harbour Counselling'));
  // Every answered free-text box is either still there (whole or marked as shortened) or named as left out.
  const [, named = ''] = body.match(/Left out to fit this email \(please add them here\): (.*)\./) || [];
  assert.ok(named, 'names the boxes that did not fit');
  const boxes = ['about', 'quals', 'faq', 'services', 'menu', 'reviews', 'hours', 'address', 'phone'];
  const labels = { about: 'about you', quals: 'qualifications', faq: 'common questions', services: 'services', menu: 'menu', reviews: 'reviews', hours: 'hours', address: 'address', phone: 'phone' };
  for (const id of boxes) {
    const kept = body.includes(String(full[id]).slice(0, 15));
    assert.ok(kept || named.includes(labels[id]), `${id} is neither in the email nor named`);
  }
});

// Source: the review: /book/?ref=CODE must survive the quick form, as it did on main's full form.
test('a quick request keeps the referral, so the brief says who referred the visitor', () => {
  const quick = { biz: 'Harbour Counselling', town: 'Carlingford', online: '', name: 'Aoife', email: 'aoife@example.com', ref: 'CARD1', about: 'dropped' };
  const { ok, answers } = booking.validateShort(quick, 'short');
  assert.equal(ok, true);
  assert.equal(answers.ref, 'CARD1');
  assert.equal(answers.about, undefined);
});
