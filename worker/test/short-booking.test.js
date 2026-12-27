// Tests for the short request on the four service pages: its question list,
// the hidden src and landing answers, and the brief, all in hub/js/booking.js.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import booking from '../../hub/js/booking.js';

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

test('the short brief says Short request, lists what to ask by email and names the ad campaign', () => {
  const brief = booking.buildBrief({ ...SHORT, src: 'ads-a', landing: '/websites-for-trades/' }, { forOwner: true, received: '2026-12-14', kind: 'short' });
  assert.equal(brief, [
    '# Mockup brief: Tidewell Plumbing, Drogheda',
    'Received 2026-12-14 from the website form',
    'Ad campaign: ads-a (landed on /websites-for-trades/)',
    'Short request: a free mockup, sent from the short form',
    '',
    '## Contact',
    'Name: Aoife Byrne',
    'Email: aoife@example.com',
    '',
    '## To ask by email',
    'They were told to reply with their logo and photos.',
    'What they do, and the main thing visitors should do',
    'Pages wanted, and size: ' + booking.QUESTIONS.find((q) => q.id === 'size').options.join(', '),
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


test('a short request keeps the ad campaign code and landing page, and drops badly shaped ones', () => {
  const kept = booking.validateShort({ ...SHORT, src: 'ads-b', landing: '/fix-my-website/' }, 'short');
  assert.equal(kept.answers.src, 'ads-b');
  assert.equal(kept.answers.landing, '/fix-my-website/');
  const dropped = booking.validateShort({ ...SHORT, src: 'ads-b\nBcc: x@evil.example', landing: 'https://evil.example/' }, 'short');
  assert.equal(dropped.ok, true);
  assert.equal('src' in dropped.answers, false);
  assert.equal('landing' in dropped.answers, false);
});

test('the send-by-email fallback of a website check talks about a check, not a mockup', () => {
  const answers = { ...SHORT, online: 'https://www.example.ie' };
  const text = decodeURIComponent(booking.answersByEmail('hello@example.com', answers, 'check').href);
  assert.match(text, /subject=Free website check - Tidewell Plumbing/);
  assert.match(text, /I'd like a free website check\./);
  const mockup = decodeURIComponent(booking.answersByEmail('hello@example.com', SHORT).href);
  assert.match(mockup, /subject=Free mockup request - Tidewell Plumbing/);
  assert.match(mockup, /I'd like a free homepage mockup\./);
});
