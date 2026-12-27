// Tests for the short request on the four service pages (WED-15 part 1): its question list,
// the "came from" line built from UTM tags, and the brief, all in hub/js/booking.js.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import booking from '../../hub/js/booking.js';
import { SAMPLE } from './sample.js';

const SHORT = { biz: 'Tidewell Plumbing', town: 'Drogheda', online: '', name: 'Aoife Byrne', email: 'aoife@example.com' };

test('a short request asks five questions and needs only business, town, name and email', () => {
  assert.deepEqual(booking.SHORT_IDS, ['biz', 'town', 'online', 'name', 'email']);
  const result = booking.validateShort(SHORT, 'short');
  assert.equal(result.ok, true);
  assert.deepEqual(result.answers, { biz: 'Tidewell Plumbing', town: 'Drogheda', name: 'Aoife Byrne', email: 'aoife@example.com' });
  assert.deepEqual(booking.validateShort({}, 'short').errors, { biz: 'required', town: 'required', name: 'required', email: 'required' });
});

test('a short request ignores answers the short form does not ask', () => {
  const result = booking.validateShort({ ...SHORT, what: 'x'.repeat(5000), goal: 'Buy online' }, 'short');
  assert.equal(result.ok, true);
  assert.equal('what' in result.answers, false);
});

test('a website check also needs the website address, kept as typed', () => {
  assert.deepEqual(booking.validateShort(SHORT, 'check').errors, { online: 'required' });
  const result = booking.validateShort({ ...SHORT, online: ' https://www.example.ie ' }, 'check');
  assert.equal(result.ok, true);
  assert.equal(result.answers.online, 'https://www.example.ie');
});

test('the came-from line is page, source/medium, campaign, keyword, from the UTM tags', () => {
  const came = booking.cameFromAddress('/websites-for-trades/',
    '?utm_source=google&utm_medium=cpc&utm_campaign=trades&utm_term=plumber%20website&gclid=abc');
  assert.deepEqual(came, { page: '/websites-for-trades/', source: 'google', medium: 'cpc', campaign: 'trades', term: 'plumber website' });
  assert.equal(booking.cameFromLine(came), 'Came from: /websites-for-trades/ · google/cpc · trades · plumber website');
  assert.equal(booking.cameFromLine({ page: '/book/', source: 'google', medium: 'cpc' }), 'Came from: /book/ · google/cpc');
});

test('without UTM tags there is no came-from line', () => {
  assert.equal(booking.cameFromAddress('/websites-for-trades/', ''), null);
  assert.equal(booking.cameFromAddress('/websites-for-trades/', '?gclid=abc'), null);
  assert.equal(booking.cameFromLine(null), '');
  assert.equal(booking.cameFromLine({ page: '/book/' }), '');
});

test('a crafted tag cannot add lines or grow the brief', () => {
  const line = booking.cameFromLine({ page: '/book/', source: 'google\r\nBcc: x@evil.example', campaign: 'c'.repeat(500), extra: 'ignored' });
  assert.equal(line.includes('\n'), false);
  assert.equal(line.includes('\r'), false);
  assert.ok(line.length < 300);
  assert.equal(booking.cleanCame('text'), null);
  assert.equal(booking.cleanCame([1]), null);
  assert.equal(booking.cleanCame({ source: 5 }), null);
});

test('links to the full form carry the UTM tags, click id and landing page, which its brief then names', () => {
  assert.equal(booking.bookQuery('/fix-my-website/', '?utm_source=google&utm_medium=cpc&gclid=abc&other=1'),
    '?utm_source=google&utm_medium=cpc&gclid=abc&from=%2Ffix-my-website%2F');
  assert.equal(booking.bookQuery('/fix-my-website/', '?other=1'), '');
  const came = booking.cameFromAddress('/book/', '?utm_source=google&utm_medium=cpc&from=%2Ffix-my-website%2F');
  assert.equal(came.page, '/fix-my-website/');
});

test('the short brief says Short request, lists what to ask by email and gives the source', () => {
  const came = { page: '/websites-for-trades/', source: 'google', medium: 'cpc', campaign: 'trades', term: 'plumber website' };
  const brief = booking.buildBrief(SHORT, { forOwner: true, received: '2026-12-14', kind: 'short', came });
  assert.equal(brief, [
    '# Mockup brief: Tidewell Plumbing, Drogheda',
    'Received 2026-12-14 from the website form',
    'Came from: /websites-for-trades/ · google/cpc · trades · plumber website',
    'Short request: a free mockup, sent from the short form',
    '',
    '## Contact',
    'Name: Aoife Byrne',
    'Email: aoife@example.com',
    '',
    '## To ask by email',
    'They were told to reply with their logo and photos.',
    'What they do, and the main thing visitors should do',
    'Pages wanted and size (one page from €150, up to 5 pages from €250, up to 8 pages from €350)',
    'How it should feel, and any sites they like',
    'Logo and colours, and photos',
    'When they want it live, and whether they have a domain',
    '',
    '## For the mockup',
    'Keep it lean: 3 to 4 sections, plenty of white space.',
    '',
    'Privacy: sent with the notice at https://soterasdigital.com/privacy.html. Delete if no project within 12 months.',
  ].join('\n'));
});

test('the full brief gets the came-from line too, and is otherwise unchanged', () => {
  const plain = booking.buildBrief(SAMPLE, { forOwner: true, received: '2026-12-14' });
  const tagged = booking.buildBrief(SAMPLE, { forOwner: true, received: '2026-12-14', came: { page: '/book/', source: 'google', medium: 'cpc' } });
  assert.equal(tagged, plain.replace('from the website form\n', 'from the website form\nCame from: /book/ · google/cpc\n'));
});
