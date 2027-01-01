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

  var STEPS = ['Your business', 'What the site needs', 'About you', 'Your sections', 'The look', 'Timing and contact'];

  /*
   * type:     text, long (several lines), url, email, one (pick one), many (pick several)
   *           or upload (photos, which travel beside the answers, not in them: see PHOTO_SLOTS).
   * max:      for "many", the most answers allowed; for "upload", the most photos.
   * slot:     for "upload", the kind of photo: main, gallery, logo or menu.
   * follow:   a short text box under a choice; with "when" it shows only for that answer.
   * showWhen: the question is asked only when an earlier answer is one of these: { id, any: [values] }.
   *           Step 4's content boxes use it, so a customer never sees a box for a section they did not pick.
   * mail:     the numbered line in the "Book by email" template; leave it out to skip the question there.
   */
  var QUESTIONS = [
    { id: 'biz', step: 0, type: 'text', required: true, autocomplete: 'organization',
      label: "What's your business called?",
      mail: 'Business name' },
    { id: 'town', step: 0, type: 'text', required: true,
      label: 'Where are you based?',
      hint: 'The town or area you serve, e.g. Dundalk and Co. Louth.',
      mail: 'Town or area' },
    { id: 'what', step: 0, type: 'long', required: true,
      label: 'What do you do, in a sentence or two?',
      hint: "Say it the way you'd explain it to a new customer.",
      mail: 'What we do, in a sentence or two' },
    { id: 'online', step: 0, type: 'url',
      label: 'Where can I see your business online now?',
      hint: 'Your website, Facebook, Instagram or Google Maps link. Leave it blank if there is nothing yet.',
      mail: 'Current website or Facebook link' },

    { id: 'goal', step: 1, type: 'one', required: true,
      label: "What's the main thing you want visitors to do?",
      options: ['Call or message me', 'Book an appointment', 'Ask for a quote', 'See the menu or prices', 'Visit in person', 'Buy online'],
      mail: 'Main thing visitors should do (call, book, quote, menu or prices, visit, buy)' },
    { id: 'pages', step: 1, type: 'many',
      label: 'What should the site include?',
      hint: "Pick everything you'd like. Not sure? Leave it and I'll suggest.",
      options: ['About us', 'Services and prices', 'Food or drinks menu', 'Photo gallery', 'Customer reviews', 'Online booking', 'Opening hours and map', 'Contact form'],
      mail: 'What the site should include (about, services, menu, gallery, reviews, booking, hours and map, contact)' },
    { id: 'size', step: 1, type: 'one',
      label: 'How big a site are you thinking of?',
      options: ['One page (from €150)', 'Up to 5 pages (from €250)', 'Up to 8 pages (from €350)', 'Not sure yet'],
      mail: 'Size (1 page from €150, 5 from €250, 8 from €350, not sure)' },

    { id: 'about', step: 2, type: 'long',
      label: 'A few lines about you',
      hint: "How you started, what you're trained in, what customers like about you. Skip it and I'll write a short one for you to check.",
      mail: 'A few lines about you' },
    { id: 'years', step: 2, type: 'text',
      label: 'How long have you been doing this?',
      hint: 'For example, 12 years, or since 2014.' },
    { id: 'quals', step: 2, type: 'text',
      label: 'Any qualifications or memberships to show?',
      hint: 'For example, accredited member of the IACP, or RECI registered.' },
    { id: 'mainphoto', step: 2, type: 'upload', slot: 'main', max: 1,
      label: 'A photo for the top of the page',
      hint: 'You, your place or your best work, in daylight. Without one, I use a sample photo.' },
    { id: 'faq', step: 2, type: 'long',
      label: 'Questions customers often ask you, with your answers',
      hint: 'Two to four is plenty. Skip it and the site has no questions section.',
      mail: 'Common questions, with answers' },

    { id: 'services', step: 3, type: 'long', showWhen: { id: 'pages', any: ['Services and prices'] },
      label: 'Your services, one per line',
      hint: 'Name, what it includes, how long it takes and the price, for example: First session, 60 minutes, €70. Without prices, I show the names only.',
      mail: 'Services and prices, one per line' },
    { id: 'menu', step: 3, type: 'long', showWhen: { id: 'pages', any: ['Food or drinks menu'] },
      label: 'Your menu, with prices',
      hint: 'Paste it in, or add a photo of it.' },
    { id: 'menuphoto', step: 3, type: 'upload', slot: 'menu', max: 1, showWhen: { id: 'pages', any: ['Food or drinks menu'] },
      label: 'A photo of your menu',
      hint: 'A clear, straight-on photo of the printed menu works.' },
    { id: 'gallery', step: 3, type: 'upload', slot: 'gallery', max: 6, showWhen: { id: 'pages', any: ['Photo gallery'] },
      label: 'Photos for the gallery',
      hint: 'Up to 6 of your work or your place. Phone photos in daylight are fine.' },
    { id: 'reviews', step: 3, type: 'long', showWhen: { id: 'pages', any: ['Customer reviews'] },
      label: 'Two or three reviews to show',
      hint: "Each with the customer's first name and county, or paste the link to your Google or Facebook reviews.",
      mail: 'Two or three reviews to show' },
    { id: 'booklink', step: 3, type: 'url', showWhen: { id: 'pages', any: ['Online booking'] },
      label: 'Your booking link, if you have one',
      hint: 'For example, your Fresha, Setmore or Calendly page. Without one, the Book button goes to your contact details.' },
    { id: 'hours', step: 3, type: 'long', showWhen: { id: 'pages', any: ['Opening hours and map'] },
      label: 'Your opening hours',
      hint: 'For example, Mon to Fri 10am to 6pm, Sat by appointment.',
      mail: 'Opening hours and address for the map' },
    { id: 'address', step: 3, type: 'text', showWhen: { id: 'pages', any: ['Opening hours and map'] },
      label: 'The address for the map',
      hint: 'Leave it blank to show your town only.' },

    { id: 'feel', step: 4, type: 'many', max: 2, required: true,
      label: 'How should the site feel?',
      hint: 'Pick up to two.',
      options: ['Warm and friendly', 'Clean and modern', 'Premium', 'Bold', 'Traditional and trusted', 'Calm and natural'],
      mail: 'How it should feel, up to two (warm, clean, premium, bold, traditional, calm)' },
    { id: 'likes', step: 4, type: 'long',
      label: 'Any websites you like the look of?',
      hint: "Paste up to 3 links and say what you like, e.g. 'the big photo at the top'. They don't need to be in your trade.",
      mail: 'Websites I like, and why' },
    { id: 'brand', step: 4, type: 'one',
      label: 'Do you have a logo or brand colours?',
      options: ['Logo and colours', 'Logo only', 'Neither yet'],
      follow: { id: 'colours', label: 'Colours, if you know them', example: 'e.g. navy and gold' },
      mail: 'Logo and colours' },
    { id: 'logo', step: 4, type: 'upload', slot: 'logo', max: 1, showWhen: { id: 'brand', any: ['Logo and colours', 'Logo only'] },
      label: 'Add your logo',
      hint: 'A PNG or JPEG. Without it, I set your business name in a matching font.' },

    { id: 'when', step: 5, type: 'one',
      label: 'When would you like it live?',
      options: ['As soon as possible', 'Within a month', 'In 2 to 3 months', 'No rush'],
      mail: "When I'd like it live" },
    { id: 'domain', step: 5, type: 'one',
      label: 'Do you have a web address (domain)?',
      options: ['Yes', 'No, I need one', 'Not sure'],
      follow: { id: 'domainname', label: 'Which one?', example: 'e.g. murphysbarbers.ie', when: 'Yes' },
      mail: 'Our web address, if we have one' },
    { id: 'ref', step: 5, type: 'text',
      label: 'Did someone refer you?',
      hint: 'Their name, or the code on the card they gave you.',
      mail: 'Who referred me, if anyone' },
    { id: 'name', step: 5, type: 'text', required: true, autocomplete: 'name',
      label: 'Your name' },
    { id: 'email', step: 5, type: 'email', required: true, autocomplete: 'email',
      label: 'Your email',
      hint: "I'll send the mockup here." },
    { id: 'phone', step: 5, type: 'text', autocomplete: 'tel',
      label: 'Phone number to show on the site',
      hint: 'Leave it blank to keep it off the site.',
      mail: 'Phone to show on the site' },
    { id: 'emailshow', step: 5, type: 'email',
      label: 'Email to show on the site',
      hint: 'Leave it blank and visitors reach you through a contact form.' },
    { id: 'extra', step: 5, type: 'long',
      label: 'Anything else I should know?' }
  ];

  /*
   * The photos a request can carry: how many of each kind of photo, and the limits the page and
   * the Worker both enforce. The page shrinks each photo to fit; the Worker checks them again.
   */
  var PHOTO_SLOTS = { main: 1, gallery: 6, logo: 1, menu: 1 };
  var MAX_PHOTO_BYTES = 1.5 * 1024 * 1024;
  var MAX_PHOTOS_BYTES = 10 * 1024 * 1024;

  // What a photo is by its first bytes, "jpg", "png" or null; never by the name or type a device gave it.
  function photoKind(bytes) {
    if (bytes.length >= 3 && bytes[0] === 0xFF && bytes[1] === 0xD8 && bytes[2] === 0xFF) return 'jpg';
    var png = [0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A];
    if (bytes.length >= 8 && png.every(function (byte, i) { return bytes[i] === byte; })) return 'png';
    return null;
  }

  // The attachment's name, such as main-photo.jpg or gallery-2.jpg, from its slot and position (counting from 0).
  function photoName(slot, index, kind) {
    var stem = slot === 'main' ? 'main-photo' : slot === 'gallery' ? 'gallery-' + (index + 1) : slot === 'menu' ? 'menu-photo' : 'logo';
    return stem + '.' + kind;
  }

  // Whether the answers so far let this question show.
  function isShown(q, answers) {
    if (!q.showWhen) return true;
    var given = [].concat(answers[q.showWhen.id] || []);
    return q.showWhen.any.some(function (value) { return given.indexOf(value) !== -1; });
  }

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

  // Every answer the form can send: the questions, plus their follow-up boxes. Photos are not answers.
  function fields() {
    var list = [];
    QUESTIONS.forEach(function (q) {
      if (q.type === 'upload') return;
      list.push(q);
      if (q.follow) list.push({ id: q.follow.id, type: 'text', parent: q.id });
    });
    return list;
  }

  /*
   * The short request asks only these questions, in this order: the service pages' form and the
   * quick form on /book/. A "check" request (the fix-my-website page) also requires the website address.
   */
  var SHORT_IDS = ['biz', 'town', 'online', 'name', 'email'];
  var SHORT_KINDS = ['short', 'check'];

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
   * and the optional referral a /book/?ref= link carries. kind "check" makes the website
   * address required.
   */
  function validateShort(raw, kind) {
    return validate(raw, SHORT_IDS.concat('ref'), kind === 'check' ? ['online'] : null);
  }

  // The sections a customer can pick that have a box in step 4, and whether each box was filled in.
  function sectionStatus(a, photos) {
    // photos is the list of attached names, or undefined where photos cannot be known (an email fallback).
    function attached(slot) {
      return photos ? photos.some(function (photo) { return photo.slot === slot; }) : undefined;
    }
    return [
      ['Services and prices', Boolean(a.services), 'no services given'],
      ['Food or drinks menu', Boolean(a.menu) || attached('menu'), 'no menu given'],
      ['Photo gallery', attached('gallery'), 'no photos sent'],
      ['Customer reviews', Boolean(a.reviews), 'no reviews given'],
      ['Online booking', Boolean(a.booklink), 'no booking link given'],
      ['Opening hours and map', Boolean(a.hours), 'no opening hours given']
    ];
  }

  /*
   * The brief, as Markdown. forOwner adds what only the owner needs: the date it
   * arrived, a suggested homepage outline and the retention reminder.
   * options.kind marks a short request ("short" or "check"); without it the brief is a detailed
   * one, with options.photos listing the attached photos as { slot, name }.
   */
  function buildBrief(a, options) {
    var opts = options || {};
    var detailed = !opts.kind;
    var photos = opts.photos;
    var lines = ['# Mockup brief: ' + [a.biz, a.town].filter(Boolean).join(', ')];
    if (opts.received) lines.push('Received ' + opts.received + ' from the website form');
    if (a.ref) lines.push('Referred by: ' + a.ref);
    if (a.src) lines.push(adLine(a));
    if (opts.kind) {
      lines.push(opts.kind === 'check'
        ? 'Short request: a free website check, sent from the short form'
        : 'Short request: a free mockup, sent from the short form');
    } else if (opts.forOwner) {
      lines.push('Detailed request: a free mockup, sent from the detailed form');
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

    function names(slot) {
      return (photos || []).filter(function (photo) { return photo.slot === slot; }).map(function (photo) { return photo.name; });
    }

    section('Contact', [['Name', a.name], ['Email', a.email]]);
    section('Business', [['What they do', a.what], ['Online now', a.online], ['Main goal for visitors', a.goal]]);
    section('About', [['A few lines', a.about], ['Years doing this', a.years], ['Qualifications', a.quals]]);
    section('Look', [
      ['Feel', list(a.feel)],
      ['Sites they like', a.likes],
      ['Logo and colours', [a.brand, a.colours].filter(Boolean).join('; ')]
    ]);
    section('Site', [
      ['Wants on the site', list(a.pages)],
      ['Size', a.size],
      ['Wanted by', a.when],
      ['Domain', [a.domain, a.domain === 'Yes' ? a.domainname : ''].filter(Boolean).join(', ')]
    ]);
    section('Sections', [
      ['Services and prices', a.services],
      ['Food or drinks menu', a.menu],
      ['Reviews', a.reviews],
      ['Common questions', a.faq],
      ['Booking link', a.booklink],
      ['Opening hours', a.hours],
      ['Address for the map', a.address]
    ]);
    section('Show on the site', [['Phone', a.phone], ['Email', a.emailshow]]);
    section('Photos', [
      ['Main photo', names('main').join(', ')],
      ['Gallery', names('gallery').join(', ')],
      ['Logo', names('logo').join(', ')],
      ['Menu photo', names('menu').join(', ')]
    ]);
    if (a.extra) lines.push('', '## Notes', a.extra);

    // What the mockup still lacks: each picked section whose box was left blank.
    var missing = [];
    if (detailed && opts.forOwner) {
      var picked = [].concat(a.pages || []);
      sectionStatus(a, photos).forEach(function (row) {
        if (picked.indexOf(row[0]) !== -1 && row[1] === false) missing.push(row[0] + ': picked, ' + row[2]);
      });
      lines.push('', '## Still missing');
      if (missing.length) missing.forEach(function (line) { lines.push(line); });
      else lines.push('Nothing: build from the answers.');
    }

    // Lookup first: a customer is asked nothing before the mockup unless what they do is unclear.
    if (opts.kind) {
      lines.push('', '## Before the mockup',
        'Look up their website, Facebook page and Google listing (their link, or search the name and town) for services, prices, hours, address, phone, logo, colours and photos.',
        'Ask by email first only if what they do is unclear.',
        'Everything else goes on the checklist after they like the mockup.');
    } else if (opts.forOwner) {
      lines.push('', '## Before the mockup',
        "Build from their answers and photos. Look up their website, Facebook page and Google listing only for what's still missing. Ask nothing before the mockup.");
    }

    var closing = [
      'Keep it lean: 3 to 4 sections, plenty of white space.',
      '',
      'Privacy: sent with the notice at ' + PRIVACY_URL + '. Delete if no project within 12 months.'
    ];
    if (opts.forOwner && opts.kind) {
      lines.push('', '## For the mockup',
        'Build from the lookup. Leave out what you could not find. Use their own photos from their site or Facebook, and photos tagged "Sample photo" where there are none.');
      closing.forEach(function (line) { lines.push(line); });
    } else if (opts.forOwner) {
      // The hero carries the main-goal button, then up to three of the picked sections, then contact.
      // Sections with content come first, so the mockup shows what the customer actually sent.
      var hasContent = {};
      sectionStatus(a, photos).forEach(function (row) { hasContent[row[0]] = row[1] === true; });
      hasContent['About us'] = Boolean(a.about);
      var chosen = [].concat(a.pages || []).filter(function (page) { return page !== 'Contact form'; });
      chosen = chosen.filter(function (page) { return hasContent[page]; })
        .concat(chosen.filter(function (page) { return !hasContent[page]; })).slice(0, 3);
      var outline = ['Hero with "' + a.goal + '" button']
        .concat(chosen.length ? chosen : ['(pick up to 3 sections that suit the business)'])
        .concat('Contact');
      lines.push('', '## For the mockup', 'Homepage sections: ' + outline.join(' > '),
        'Use their own words and photos. Leave out what they did not give. Where a photo is missing, use one tagged "Sample photo".');
      closing.forEach(function (line) { lines.push(line); });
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
    var body = ['Hi Marcal,', '', "I'd like a free homepage mockup. Answers are below, and my photos and logo are attached. Skip anything you're unsure of.", '']
      .concat(asked.map(function (q, i) { return (i + 1) + '. ' + q.mail + ':\n'; }))
      .concat([(asked.length + 1) + '. Anything else:\n', 'My name:', '']);
    if (ad && ad.src && HIDDEN[0].pattern.test(ad.src)) body.push(adLine(ad), '');
    body.push(PRIVACY_LINE);
    return mailto(to, 'Free mockup request - [your business name]', body.join('\n'));
  }

  // The longest mailto link built, in encoded characters: some email apps (classic Outlook
  // on Windows among them) drop or cut links much past 2,000 characters without a word.
  var MAILTO_LIMIT = 1900;
  // The shortest a cut answer may get before whole answers are left out instead.
  var MIN_KEPT = 20;
  // How the email names an answer it left out.
  var LEFT_OUT_NAMES = {
    about: 'about you', years: 'years', quals: 'qualifications', faq: 'common questions',
    services: 'services', menu: 'menu', reviews: 'reviews', hours: 'hours', address: 'address',
    phone: 'phone', likes: 'sites I like', extra: 'anything else',
    colours: 'colours', domainname: 'web address'
  };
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
   * MAILTO_LIMIT, the free-text answers are cut to one shared length, the most that still
   * fits, each ending with a marker so the visitor can add the rest; when even that is too
   * long, the longest optional answers are left out whole and named on a line of their own.
   */
  function answersByEmail(to, answers, kind) {
    var what = kind === 'check' ? 'website check' : 'homepage mockup';
    // The long answers and the optional one-line ones can be cut (never the business, town, name,
    // email or referral): a full detailed fill has too many one-line answers for the long ones alone
    // to bring the link under the limit.
    var cuttable = fields().filter(function (f) {
      return f.type === 'long' || (!f.required && f.type === 'text' && f.id !== 'ref');
    });
      function build(keep, left) {
      var a = {};
      Object.keys(answers).forEach(function (id) { a[id] = answers[id]; });
      cuttable.forEach(function (f) {
        if (!a[f.id]) return;
        if (left.indexOf(f.id) !== -1) delete a[f.id];
        else a[f.id] = shorten(a[f.id], keep);
      });
      var body = ['Hi Marcal,', '', "I'd like a free " + what + ". Here are my answers from your website form.", '',
        buildBrief(a)];
      if (left.length) {
        body.push('', 'Left out to fit this email (please add them here): ' + left.map(function (id) {
          return LEFT_OUT_NAMES[id] || id;
        }).join(', ') + '.');
      }
      body.push('', PRIVACY_LINE);
      return mailto(to, (kind === 'check' ? 'Free website check - ' : 'Free mockup request - ') + a.biz, body.join('\n'));
    }

    var full = build(Infinity, []);
    if (full.length <= MAILTO_LIMIT) return { href: full, shortened: false };

    // First cut the answers to one shared length, each ending with a marker. When even a short
    // stub of every answer does not fit, leave out the longest answers whole and name them.
    // The most of the answers' length that fits, with the given answers left out.
    function longestFit(from, left) {
      var low = from;
      var high = Math.max.apply(null, cuttable.map(function (f) { return (answers[f.id] || '').length; }));
      while (low < high) {
        var mid = Math.ceil((low + high) / 2);
        if (build(mid, left).length <= MAILTO_LIMIT) low = mid;
        else high = mid - 1;
      }
      return low;
    }
    if (build(MIN_KEPT, []).length <= MAILTO_LIMIT) return { href: build(longestFit(MIN_KEPT, []), []), shortened: true };

    var byLength = cuttable.filter(function (f) { return answers[f.id] && !f.required; }).map(function (f) { return f.id; })
      .sort(function (x, y) { return answers[y].length - answers[x].length; });
    var left = [];
    while (build(Infinity, left).length > MAILTO_LIMIT && left.length < byLength.length) left.push(byLength[left.length]);
    // Only required answers are left to cut now.
    return { href: build(longestFit(0, left), left), shortened: true };
  }

  return {
    PRIVACY_URL: PRIVACY_URL,
    STEPS: STEPS,
    QUESTIONS: QUESTIONS,
    MAX_LENGTH: MAX_LENGTH,
    HIDDEN: HIDDEN,
    PHOTO_SLOTS: PHOTO_SLOTS,
    MAX_PHOTO_BYTES: MAX_PHOTO_BYTES,
    MAX_PHOTOS_BYTES: MAX_PHOTOS_BYTES,
    photoKind: photoKind,
    photoName: photoName,
    isShown: isShown,
    validate: validate,
    SHORT_IDS: SHORT_IDS,
    SHORT_KINDS: SHORT_KINDS,
    validateShort: validateShort,
    buildBrief: buildBrief,
    bookByEmailHref: bookByEmailHref,
    MAILTO_LIMIT: MAILTO_LIMIT,
    answersByEmail: answersByEmail
  };
});
