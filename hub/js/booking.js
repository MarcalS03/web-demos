/*
 * The free-mockup booking questions, and the brief they turn into.
 *
 * This one list drives the /book/ form (hub/js/book.js), the "Book by email" links
 * and the form's Cloudflare Worker (worker/), so the page, the email and the Worker
 * always ask and check the same things. In the browser it is a classic script that sets
 * window.SOTERAS_BOOKING; the Worker and its tests import it as a CommonJS module.
 * After changing it, redeploy the Worker too (see worker/README.md).
 */
(function (root, factory) {
  var booking = factory();
  if (typeof module === 'object' && module.exports) {
    module.exports = booking;
  } else {
    root.SOTERAS_BOOKING = booking;
  }
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var PRIVACY_URL = 'https://soterasdigital.com/privacy.html';

  var STEPS = ['Your business', 'What the site needs', 'The look', 'Timing and contact'];

  /*
   * type:     text, long (several lines), url, email, one (pick one) or many (pick several).
   * max:      for "many", the most answers allowed.
   * follow:   a short text box under a choice; with "when" it shows only for that answer.
   * mail:     the numbered line in the "Book by email" template; leave it out to skip the question there.
   */
  var QUESTIONS = [
    { id: 'biz', step: 0, type: 'text', required: true, autocomplete: 'organization',
      label: "What's your business called?",
      mail: 'Business name' },
    { id: 'town', step: 0, type: 'text', required: true,
      label: 'Where are you based?',
      hint: 'The town or area you serve, e.g. Dundalk and Co. Louth.',
      mail: 'Town or area we serve' },
    { id: 'what', step: 0, type: 'long', required: true,
      label: 'What do you do, in a sentence or two?',
      hint: "Say it the way you'd explain it to a new customer.",
      mail: 'What we do, in a sentence or two' },
    { id: 'online', step: 0, type: 'url',
      label: 'Where can I see your business online now?',
      hint: 'Your website, Facebook, Instagram or Google Maps link. Leave it blank if there is nothing yet.',
      mail: 'Our current website, Facebook or Instagram link' },

    { id: 'goal', step: 1, type: 'one', required: true,
      label: "What's the main thing you want visitors to do?",
      options: ['Call or message me', 'Book an appointment', 'Ask for a quote', 'See the menu or prices', 'Visit in person', 'Buy online'],
      mail: 'The main thing visitors should do (call / book / ask for a quote / see the menu or prices / visit / buy online)' },
    { id: 'pages', step: 1, type: 'many',
      label: 'What should the site include?',
      hint: "Pick everything you'd like. Not sure? Leave it and I'll suggest.",
      options: ['About us', 'Services and prices', 'Menu', 'Photo gallery', 'Customer reviews', 'Online booking', 'Opening hours and map', 'Contact form', 'Questions and answers'],
      mail: 'What the site should include (about, services and prices, menu, gallery, reviews, booking, hours and map, contact form, questions and answers)' },
    { id: 'size', step: 1, type: 'one',
      label: 'How big a site are you thinking of?',
      options: ['One page (from €150)', 'Up to 5 pages (from €250)', 'Up to 8 pages (from €350)', 'Not sure yet'],
      mail: 'Size (one page from €150 / up to 5 pages from €250 / up to 8 pages from €350 / not sure)' },

    { id: 'feel', step: 2, type: 'many', max: 2, required: true,
      label: 'How should the site feel?',
      hint: 'Pick up to two.',
      options: ['Warm and friendly', 'Clean and modern', 'Premium', 'Bold', 'Traditional and trusted', 'Calm and natural'],
      mail: 'How it should feel, up to two (warm / clean and modern / premium / bold / traditional / calm)' },
    { id: 'likes', step: 2, type: 'long',
      label: 'Any websites you like the look of?',
      hint: "Paste up to 3 links and say what you like, e.g. 'the big photo at the top'. They don't need to be in your trade.",
      mail: 'Websites I like, and what I like about them' },
    { id: 'brand', step: 2, type: 'one',
      label: 'Do you have a logo or brand colours?',
      options: ['Logo and colours', 'Logo only', 'Neither yet'],
      follow: { id: 'colours', label: 'Colours, if you know them', example: 'e.g. navy and gold' },
      mail: 'Logo and colours (attach the logo if you have one)' },
    { id: 'photos', step: 2, type: 'one',
      label: 'What photos do you have?',
      options: ['Good photos of my work or place', 'A few phone photos', 'None yet, use stock for now'],
      mail: 'Photos we have (attach a few, or say none yet)' },

    { id: 'when', step: 3, type: 'one',
      label: 'When would you like it live?',
      options: ['As soon as possible', 'Within a month', 'In 2 to 3 months', 'No rush'],
      mail: "When I'd like it live" },
    { id: 'domain', step: 3, type: 'one',
      label: 'Do you have a web address (domain)?',
      options: ['Yes', 'No, I need one', 'Not sure'],
      follow: { id: 'domainname', label: 'Which one?', example: 'e.g. murphysbarbers.ie', when: 'Yes' },
      mail: 'Our web address (domain), if we have one' },
    { id: 'ref', step: 3, type: 'text',
      label: 'Did someone refer you?',
      hint: 'Their name, or the code on the card they gave you.',
      mail: 'Who referred me, if anyone' },
    { id: 'name', step: 3, type: 'text', required: true, autocomplete: 'name',
      label: 'Your name' },
    { id: 'email', step: 3, type: 'email', required: true, autocomplete: 'email',
      label: 'Your email',
      hint: "I'll send the mockup here." },
    { id: 'extra', step: 3, type: 'long',
      label: 'Anything else I should know?' }
  ];

  /*
   * Answers the form sends but never asks: where the visitor came from. Both are filled in
   * from the page's link (hub/js/hub.js, hub/js/book.js), never typed, and checked by shape,
   * so a doctored link is dropped rather than turned into text in the owner's email.
   *   src      the ad campaign code, such as ads-a
   *   landing  the page the visitor first landed on, such as /fix-my-website/
   */
  var HIDDEN = [
    { id: 'src', pattern: /^[A-Za-z0-9_-]{1,40}$/ },
    { id: 'landing', pattern: /^\/[A-Za-z0-9._\/-]{0,100}$/ }
  ];

  // The longest answer kept for each kind of field, in characters.
  var MAX_LENGTH = { text: 120, url: 300, email: 254, long: 2000, one: 120, many: 120 };

  // A plain address with no spaces or characters that could break an email header.
  var EMAIL_PATTERN = /^[^\s@<>()[\]\\,;:"]+@[^\s@<>()[\]\\,;:"]+\.[^\s@<>()[\]\\,;:"]+$/;

  // Every answer the form can send: the questions, plus their follow-up boxes.
  function fields() {
    var list = [];
    QUESTIONS.forEach(function (q) {
      list.push(q);
      if (q.follow) list.push({ id: q.follow.id, type: 'text', parent: q.id });
    });
    return list;
  }

  /*
   * The short request on the service pages asks only these questions, in this order.
   * A "check" request (the fix-my-website page) also requires the website address.
   */
  var SHORT_IDS = ['biz', 'town', 'online', 'name', 'email'];
  var SHORT_KINDS = ['short', 'check'];

  // Which ad brought a visitor: the page they landed on and the UTM tags on its address.
  var CAME_FIELDS = ['page', 'source', 'medium', 'campaign', 'term'];
  var CAME_MAX = 100;

  function oneLine(value) {
    return value.replace(/\s+/g, ' ').trim();
  }

  function isEmpty(value) {
    return value === undefined || value === '' || (Array.isArray(value) && !value.length);
  }

  /*
   * Checks a set of answers and returns { ok, answers, errors }.
   * answers holds the cleaned values (trimmed, one line where a field is one line);
   * errors maps a field id to "required", "invalid", "too-long" or "too-many".
   * Choice answers are not matched against the option lists, so a Worker deployed
   * before an option was reworded still accepts the new wording.
   */
  function validate(raw, only, requiredExtra) {
    var source = raw && typeof raw === 'object' ? raw : {};
    var answers = {};
    var errors = {};

    fields().forEach(function (field) {
      if (only && only.indexOf(field.id) === -1) return;
      var value = source[field.id];
      var limit = MAX_LENGTH[field.type];

      if (field.type === 'many') {
        if (value === undefined || value === null) value = [];
        if (!Array.isArray(value) || value.some(function (v) { return typeof v !== 'string'; })) {
          errors[field.id] = 'invalid';
          return;
        }
        value = value.map(oneLine).filter(Boolean);
        if (value.length > (field.max || field.options.length)) errors[field.id] = 'too-many';
        if (value.some(function (v) { return v.length > limit; })) errors[field.id] = 'too-long';
      } else {
        if (value === undefined || value === null) value = '';
        if (typeof value !== 'string') {
          errors[field.id] = 'invalid';
          return;
        }
        value = field.type === 'long' ? value.replace(/\r\n?/g, '\n').trim() : oneLine(value);
        if (value.length > limit) errors[field.id] = 'too-long';
        else if (field.type === 'email' && value && !EMAIL_PATTERN.test(value)) errors[field.id] = 'invalid';
      }

      var needed = field.required || (requiredExtra && requiredExtra.indexOf(field.id) !== -1);
      if (needed && isEmpty(value)) errors[field.id] = 'required';
      if (!isEmpty(value)) answers[field.id] = value;
    });

    // A hidden answer that is not the right shape is dropped, never an error: the visitor
    // can't fix it, and a bad link must not stop a real request.
    HIDDEN.forEach(function (field) {
      var value = source[field.id];
      if (typeof value === 'string' && field.pattern.test(value)) answers[field.id] = value;
    });

    return { ok: Object.keys(errors).length === 0, answers: answers, errors: errors };
  }

  function adLine(a) {
    return 'Ad campaign: ' + a.src + (a.landing ? ' (landed on ' + a.landing + ')' : '');
  }

  /*
   * Checks a short request with the same rules as validate(), for the SHORT_IDS questions
   * only. kind "check" makes the website address required.
   */
  function validateShort(raw, kind) {
    return validate(raw, SHORT_IDS, kind === 'check' ? ['online'] : null);
  }

  function cleanPart(value) {
    if (typeof value !== 'string') return '';
    // Control characters become spaces so a crafted tag can never add a line to the brief.
    return oneLine(value.replace(/[\u0000-\u001f\u007f]/g, ' ')).slice(0, CAME_MAX);
  }

  /*
   * Keeps only the known "came from" fields, each one line and at most CAME_MAX characters.
   * Returns null unless at least one UTM tag is left: the page alone says nothing about an ad.
   */
  function cleanCame(raw) {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null;
    var came = {};
    var tagged = false;
    CAME_FIELDS.forEach(function (key) {
      var value = cleanPart(raw[key]);
      if (!value) return;
      came[key] = value;
      if (key !== 'page') tagged = true;
    });
    return tagged ? came : null;
  }

  // "Came from: page · source/medium · campaign · keyword", leaving out what the tags did not say.
  function cameFromLine(came) {
    var c = cleanCame(came);
    if (!c) return '';
    var channel = [c.source, c.medium].filter(Boolean).join('/');
    return 'Came from: ' + [c.page, channel, c.campaign, c.term].filter(Boolean).join(' · ');
  }

  /*
   * The came-from details in a page address, or null when it carries no UTM tags. The
   * "from" parameter, added to the /book/ links below, keeps the original landing page.
   */
  function cameFromAddress(pathname, search) {
    var params;
    try { params = new URLSearchParams(search || ''); } catch (error) { return null; }
    return cleanCame({
      page: params.get('from') || pathname,
      source: params.get('utm_source'),
      medium: params.get('utm_medium'),
      campaign: params.get('utm_campaign'),
      term: params.get('utm_term')
    });
  }

  // The UTM tags and click id are handed on to /book/ so its brief can say where the visitor came from.
  var PASS_ALONG = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content', 'gclid'];

  function bookQuery(pathname, search) {
    var params;
    try { params = new URLSearchParams(search || ''); } catch (error) { return ''; }
    var out = new URLSearchParams();
    PASS_ALONG.forEach(function (key) {
      var value = cleanPart(params.get(key) || '');
      if (value) out.set(key, value);
    });
    if (!out.toString()) return '';
    out.set('from', pathname);
    return '?' + out.toString();
  }

  // The size question's options carry the website prices, so a price change there reaches the short brief too.
  function sizeOptions() {
    return QUESTIONS.filter(function (q) { return q.id === 'size'; })[0].options.join(', ');
  }

  /*
   * The brief, as Markdown. forOwner adds what only the owner needs: the date it
   * arrived, a suggested homepage outline and the retention reminder.
   */
  function buildBrief(a, options) {
    var opts = options || {};
    var lines = ['# Mockup brief: ' + [a.biz, a.town].filter(Boolean).join(', ')];
    if (opts.received) lines.push('Received ' + opts.received + ' from the website form');
    if (a.ref) lines.push('Referred by: ' + a.ref);
    if (a.src) lines.push(adLine(a));
    // opts.kind marks a short request: "short" or "check" (a free website check).
    if (opts.kind) {
      lines.push(opts.kind === 'check'
        ? 'Short request: a free website check, sent from the short form'
        : 'Short request: a free mockup, sent from the short form');
    }

    function list(value) {
      return Array.isArray(value) ? value.join(', ') : value;
    }

    function section(title, rows) {
      var filled = rows.filter(function (row) { return !isEmpty(row[1]); });
      if (!filled.length) return;
      lines.push('', '## ' + title);
      filled.forEach(function (row) { lines.push(row[0] + ': ' + row[1]); });
    }

    section('Contact', [['Name', a.name], ['Email', a.email]]);
    section('Business', [['What they do', a.what], ['Online now', a.online], ['Main goal for visitors', a.goal]]);
    section('Look', [
      ['Feel', list(a.feel)],
      ['Sites they like', a.likes],
      ['Logo and colours', [a.brand, a.colours].filter(Boolean).join('; ')],
      ['Photos', a.photos]
    ]);
    section('Site', [
      ['Wants on the site', list(a.pages)],
      ['Size', a.size],
      ['Wanted by', a.when],
      ['Domain', [a.domain, a.domain === 'Yes' ? a.domainname : ''].filter(Boolean).join(', ')]
    ]);
    if (a.extra) lines.push('', '## Notes', a.extra);

    if (opts.kind) {
      lines.push('', '## To ask by email',
        'They were told to reply with their logo and photos.',
        'What they do, and the main thing visitors should do',
        'Pages wanted, and size: ' + sizeOptions(),
        'How it should feel, and any sites they like',
        'Logo and colours, and photos',
        'When they want it live, and whether they have a domain');
    }

    if (opts.forOwner && opts.kind) {
      lines.push('', '## For the mockup',
        'Keep it lean: 3 to 4 sections, plenty of white space.',
        '',
        'Privacy: sent with the notice at ' + PRIVACY_URL + '. Delete if no project within 12 months.');
    } else if (opts.forOwner) {
      // The hero carries the main-goal button, then up to three of the picked sections, then contact.
      var picked = (a.pages || []).filter(function (page) { return page !== 'Contact form'; }).slice(0, 3);
      var outline = ['Hero with "' + a.goal + '" button']
        .concat(picked.length ? picked : ['(pick up to 3 sections that suit the business)'])
        .concat('Contact');
      lines.push('', '## For the mockup',
        'Homepage sections: ' + outline.join(' > '),
        'Keep it lean: 3 to 4 sections, plenty of white space.',
        '',
        'Privacy: sent with the notice at ' + PRIVACY_URL + '. Delete if no project within 12 months.');
    }
    return lines.join('\n');
  }

  var PRIVACY_LINE = '(I only use your answers to reply and prepare your mockup and quote. Privacy notice: ' + PRIVACY_URL + ')';

  // Browsers send ' in a mailto link as %27, so encode it here too: the link is measured as it will be sent.
  function encode(text) {
    return encodeURIComponent(text).replace(/'/g, '%27');
  }

  function mailto(to, subject, body) {
    return 'mailto:' + to + '?subject=' + encode(subject) + '&body=' + encode(body);
  }

  // "Book by email": the questions as a numbered email to fill in, so a logo and photos can be attached.
  // With ad (the visit's validated src and landing), the draft starts with the campaign line,
  // which the visitor can see and leave in.
  function bookByEmailHref(to, ad) {
    var asked = QUESTIONS.filter(function (q) { return q.mail; });
    var body = ['Hi Marcal,', '', "I'd like a free homepage mockup. My answers are below. Skip anything you're not sure about.", '']
      .concat(asked.map(function (q, i) { return (i + 1) + '. ' + q.mail + ':\n'; }))
      .concat([(asked.length + 1) + '. Anything else:\n', 'My name:', '']);
    if (ad && ad.src && HIDDEN[0].pattern.test(ad.src)) body.push(adLine(ad), '');
    body.push(PRIVACY_LINE);
    return mailto(to, 'Free mockup request - [your business name]', body.join('\n'));
  }

  // The longest mailto link built, in encoded characters: some email apps (classic Outlook
  // on Windows among them) drop or cut links much past 2,000 characters without a word.
  var MAILTO_LIMIT = 1900;
  var LONG_ANSWERS = ['what', 'likes', 'extra'];
  var SHORTENED = '[shortened - please add the rest here]';

  function shorten(text, keep) {
    if (text.length <= keep) return text;
    var cut = text.slice(0, keep);
    // Never split an emoji or other two-part character, which encodeURIComponent refuses.
    if (/[\uD800-\uDBFF]$/.test(cut)) cut = cut.slice(0, -1);
    return (cut.trim() + ' ' + SHORTENED).trim();
  }

  /*
   * The filled-in form as an email from the visitor, for when the form cannot send it itself.
   * Returns { href, shortened }. When the whole brief would make the link longer than
   * MAILTO_LIMIT, the longest free-text answers are cut to one shared length, the most
   * that still fits, each ending with a marker so the visitor can add the rest.
   */
  function answersByEmail(to, answers, extra) {
    var came = extra && extra.came;
    function build(keep) {
      var a = {};
      Object.keys(answers).forEach(function (id) { a[id] = answers[id]; });
      LONG_ANSWERS.forEach(function (id) { if (a[id]) a[id] = shorten(a[id], keep); });
      var body = ['Hi Marcal,', '', "I'd like a free homepage mockup. Here are my answers from your website form.", '',
        buildBrief(a, { came: came }), '', PRIVACY_LINE];
      return mailto(to, 'Free mockup request - ' + a.biz, body.join('\n'));
    }

    var full = build(Infinity);
    if (full.length <= MAILTO_LIMIT) return { href: full, shortened: false };

    var low = 0;
    var high = Math.max.apply(null, LONG_ANSWERS.map(function (id) { return (answers[id] || '').length; }));
    while (low < high) {
      var mid = Math.ceil((low + high) / 2);
      if (build(mid).length <= MAILTO_LIMIT) low = mid;
      else high = mid - 1;
    }
    return { href: build(low), shortened: true };
  }

  return {
    PRIVACY_URL: PRIVACY_URL,
    STEPS: STEPS,
    QUESTIONS: QUESTIONS,
    MAX_LENGTH: MAX_LENGTH,
    HIDDEN: HIDDEN,
    validate: validate,
    SHORT_IDS: SHORT_IDS,
    SHORT_KINDS: SHORT_KINDS,
    validateShort: validateShort,
    cleanCame: cleanCame,
    cameFromLine: cameFromLine,
    cameFromAddress: cameFromAddress,
    bookQuery: bookQuery,
    buildBrief: buildBrief,
    bookByEmailHref: bookByEmailHref,
    MAILTO_LIMIT: MAILTO_LIMIT,
    answersByEmail: answersByEmail
  };
});
