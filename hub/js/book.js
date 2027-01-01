/*
 * The free-mockup forms on /book/, built from the questions in hub/js/booking.js.
 * /book/ opens on a choice between two forms (or straight to one with ?form=quick or
 * ?form=detailed):
 *   quick     the five short questions on one screen, sent as a "short" request;
 *   detailed  six steps with the content of each section the visitor picked, and photos.
 * Both share one set of answers, so switching from quick to detailed keeps what was typed.
 * With booking.endpoint set in hub/js/content.js the answers go to the form's Worker
 * (worker/), which emails them as a brief; without an endpoint, or if sending fails, the
 * form opens the visitor's email app with their answers filled in (photos cannot travel that way).
 * It also gives the page's "Back to the homepage" links their way back.
 */
(function () {
  'use strict';

  // /book/ opens in a new tab from the homepage, which stays open behind it. When the visitor
  // came that way, "Back to the homepage" closes this tab and so returns them to it, rather
  // than opening a second copy. Otherwise, or if the browser keeps the tab open, the link
  // simply goes to the homepage.
  function openedFromHomepageInNewTab() {
    if (window.history.length !== 1 || !document.referrer) return false;
    try {
      var from = new URL(document.referrer);
      var home = new URL('../', window.location.href);
      return from.origin === home.origin &&
        (from.pathname === home.pathname || from.pathname === home.pathname + 'index.html');
    } catch (error) {
      return false;
    }
  }

  document.addEventListener('click', function (event) {
    var link = event.target.closest && event.target.closest('a[data-back-home]');
    if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if (!openedFromHomepageInNewTab()) return;
    event.preventDefault();
    window.close();
    setTimeout(function () { window.location.href = link.href; }, 300);
  });

  var booking = window.SOTERAS_BOOKING;
  var content = window.HUB_CONTENT || {};
  var form = document.getElementById('bk');
  if (!booking || !form) return;

  var STEPS = booking.STEPS;
  var QUESTIONS = booking.QUESTIONS;
  var email = (content.contact && content.contact.email) || 'hello@soterasdigital.com';
  var endpoint = (content.booking && content.booking.endpoint) || '';

  var choice = document.getElementById('bk-choice');
  var lede = document.getElementById('book-lede');
  var progress = document.getElementById('bk-progress');
  var stepName = document.getElementById('bk-stepname');
  var fieldsBox = document.getElementById('bk-fields');
  var problem = document.getElementById('bk-problem');
  var nav = document.getElementById('bk-nav');
  var back = document.getElementById('bk-back');
  var next = document.getElementById('bk-next');
  var privacy = document.getElementById('bk-privacy');
  var done = document.getElementById('bk-done');
  var trap = document.getElementById('bk-website');
  var switchBox = document.getElementById('bk-switch');
  var switchText = document.getElementById('bk-switch-text');
  var switchButton = document.getElementById('bk-switch-button');

  var LEDE = {
    choice: document.getElementById('book-lede').textContent,
    quick: "Five quick questions and I'll mock up your new homepage for free. I build it from what's already online about your business, and I reply within 2 working days.",
    detailed: "Tell me what goes on your site and I'll build your free mockup from it. It takes about 15 minutes, and I reply within 2 working days."
  };

  var answers = {};
  // Photos added so far, by slot: [{ blob, name, url }].
  var photos = { main: [], gallery: [], logo: [], menu: [] };
  var mode = 'choice';
  var step = 0;
  var sending = false;
  // Until the visitor has picked their sections (on step 2), step 4 is counted, so the form says "of 6" from the start.
  var sectionsKnown = false;
  var startedAt = Date.now();
  // The Worker treats a form sent sooner than this after the page opened as a bot, so a person
  // who autofills and presses Send at once is made to wait the few seconds instead of being dropped.
  var MIN_WAIT_MS = 5200;

  var byId = {};
  var followParent = {};
  QUESTIONS.forEach(function (q) {
    byId[q.id] = q;
    if (q.follow) followParent[q.follow.id] = q;
  });

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function fieldId(id) {
    return 'bk-' + id;
  }

  function isChoice(q) {
    return q.type === 'one' || q.type === 'many';
  }

  function isUpload(q) {
    return q.type === 'upload';
  }

  var referred = false;

  // The questions of the screen in view: the five short ones, or the ones on the current step.
  function screenQuestions() {
    if (mode === 'quick') {
      // A /book/?ref= link keeps its referral box on the quick screen, prefilled and editable.
      var ids = referred ? booking.SHORT_IDS.concat('ref') : booking.SHORT_IDS;
      return ids.map(function (id) { return byId[id]; });
    }
    return QUESTIONS.filter(function (q) { return q.step === step; });
  }

  // The steps with something to ask, given the answers so far: step 4 drops out when no picked section needs a box.
  function visibleSteps() {
    return STEPS.map(function (name, i) { return i; }).filter(function (i) {
      if (i === 3 && !sectionsKnown) return true;
      return QUESTIONS.some(function (q) { return q.step === i && booking.isShown(q, answers); });
    });
  }

  function renderFollow(follow) {
    var box = el('div', 'follow');
    box.setAttribute('data-follow', follow.id);
    box.hidden = Boolean(follow.when);
    var input = el('input');
    input.type = 'text';
    input.id = fieldId(follow.id);
    input.name = follow.id;
    input.maxLength = booking.MAX_LENGTH.text;
    input.autocomplete = 'off';
    input.placeholder = follow.label + ', ' + follow.example;
    input.setAttribute('aria-label', follow.label);
    box.appendChild(input);
    return box;
  }

  function renderUpload(q, box) {
    var hintId = fieldId(q.id) + '-hint';
    if (q.hint) {
      var hint = el('span', 'hint', q.hint);
      hint.id = hintId;
      box.appendChild(hint);
      box.setAttribute('aria-describedby', hintId);
    }
    var input = el('input');
    input.type = 'file';
    input.id = fieldId(q.id);
    input.accept = 'image/jpeg,image/png';
    input.multiple = q.max > 1;
    input.setAttribute('data-slot', q.slot);
    input.setAttribute('aria-label', q.label);
    box.appendChild(input);
    var list = el('ul', 'thumbs');
    list.id = fieldId(q.id) + '-list';
    box.appendChild(list);
    box.appendChild(el('span', 'photo-note', "Only add photos you're happy for me to use on your site."));
    renderThumbs(q);
  }

  // Shows the photos added to a box, each with a Remove button.
  function renderThumbs(q) {
    var list = document.getElementById(fieldId(q.id) + '-list');
    if (!list) return;
    list.replaceChildren.apply(list, photos[q.slot].map(function (photo, index) {
      var item = el('li');
      var image = el('img');
      image.src = photo.url;
      image.alt = '';
      var remove = el('button', null, 'Remove');
      remove.type = 'button';
      remove.setAttribute('aria-label', 'Remove photo ' + (index + 1) + ': ' + photo.name);
      remove.addEventListener('click', function () {
        URL.revokeObjectURL(photo.url);
        photos[q.slot].splice(index, 1);
        renderThumbs(q);
        setError(q, '');
      });
      item.appendChild(image);
      item.appendChild(remove);
      return item;
    }));
  }

  function renderField(q) {
    var choicey = isChoice(q);
    var box = el(choicey || isUpload(q) ? 'fieldset' : 'div', 'fld');
    box.setAttribute('data-q', q.id);
    box.hidden = !booking.isShown(q, answers);

    var title = el(choicey || isUpload(q) ? 'legend' : 'label', null, q.label);
    if (!choicey && !isUpload(q)) title.htmlFor = fieldId(q.id);
    if (!q.required) {
      title.appendChild(document.createTextNode(' '));
      title.appendChild(el('span', 'opt', '(optional)'));
    }
    box.appendChild(title);

    var hintId = fieldId(q.id) + '-hint';
    if (isUpload(q)) {
      renderUpload(q, box);
    } else if (q.hint) {
      var hint = el('span', 'hint', q.hint);
      hint.id = hintId;
      box.appendChild(hint);
    }

    if (choicey) {
      if (q.hint) box.setAttribute('aria-describedby', hintId);
      var chips = el('div', 'chips');
      q.options.forEach(function (option) {
        var chip = el('label', 'chip');
        var input = el('input');
        input.type = q.type === 'one' ? 'radio' : 'checkbox';
        input.name = q.id;
        input.value = option;
        chip.appendChild(input);
        chip.appendChild(el('span', null, option));
        chips.appendChild(chip);
      });
      box.appendChild(chips);
      if (q.follow) box.appendChild(renderFollow(q.follow));
    } else if (!isUpload(q)) {
      var input = el(q.type === 'long' ? 'textarea' : 'input');
      if (q.type !== 'long') {
        input.type = q.type;
        input.autocomplete = q.autocomplete || 'off';
      }
      if (q.type === 'email' || q.type === 'url') input.spellcheck = false;
      input.id = fieldId(q.id);
      input.name = q.id;
      input.maxLength = booking.MAX_LENGTH[q.type];
      if (q.required) input.setAttribute('aria-required', 'true');
      if (q.hint) input.setAttribute('aria-describedby', hintId);
      box.appendChild(input);
    }

    var message = el('span', 'errmsg');
    message.id = fieldId(q.id) + '-error';
    box.appendChild(message);
    return box;
  }

  function syncFollow(q) {
    if (!q.follow || !q.follow.when) return;
    var box = fieldsBox.querySelector('[data-follow="' + q.follow.id + '"]');
    if (box) box.hidden = answers[q.id] !== q.follow.when;
  }

  // Shows or hides the boxes on this screen that depend on an answer given on it (the logo box under the logo question).
  function syncShown() {
    screenQuestions().forEach(function (q) {
      if (!q.showWhen) return;
      var box = fieldsBox.querySelector('[data-q="' + q.id + '"]');
      if (box) box.hidden = !booking.isShown(q, answers);
    });
  }

  function restore() {
    screenQuestions().forEach(function (q) {
      var value = answers[q.id];
      if (isUpload(q)) return;
      if (isChoice(q)) {
        var picked = [].concat(value || []);
        form.querySelectorAll('input[name="' + q.id + '"]').forEach(function (input) {
          input.checked = picked.indexOf(input.value) !== -1;
        });
        if (q.follow) {
          document.getElementById(fieldId(q.follow.id)).value = answers[q.follow.id] || '';
          syncFollow(q);
        }
      } else {
        document.getElementById(fieldId(q.id)).value = value || '';
      }
    });
  }

  function renderSwitch() {
    switchBox.hidden = false;
    if (mode === 'quick') {
      switchText.textContent = 'Want a mockup closer to what you have in mind?';
      switchButton.textContent = 'Use the detailed form (about 15 minutes). Your answers stay.';
    } else {
      switchText.textContent = 'In a hurry?';
      switchButton.textContent = 'Use the quick form instead. It sends only the five quick answers.';
    }
  }

  function renderStep() {
    var steps = visibleSteps();
    var position = steps.indexOf(step);
    progress.hidden = mode === 'quick';
    if (mode === 'quick') {
      stepName.textContent = 'Quick form · about 1 minute';
    } else {
      progress.replaceChildren.apply(progress, steps.map(function (i, n) {
        return el('i', n <= position ? 'on' : '');
      }));
      stepName.textContent = 'Step ' + (position + 1) + ' of ' + steps.length + ' · ' + STEPS[step];
    }
    fieldsBox.replaceChildren.apply(fieldsBox, screenQuestions().map(renderField));
    var last = mode === 'quick' || position === steps.length - 1;
    back.classList.toggle('is-hidden', mode === 'quick' || position === 0);
    next.textContent = last ? 'Send' : 'Next';
    privacy.hidden = !last;
    problem.hidden = true;
    renderSwitch();
    restore();
  }

  // Adds or removes one id in an element's aria-describedby list.
  function describedBy(node, id, on) {
    var ids = (node.getAttribute('aria-describedby') || '').split(' ').filter(function (x) {
      return x && x !== id;
    });
    if (on) ids.push(id);
    if (ids.length) node.setAttribute('aria-describedby', ids.join(' '));
    else node.removeAttribute('aria-describedby');
  }

  function setError(q, message) {
    var box = fieldsBox.querySelector('[data-q="' + q.id + '"]');
    if (!box) return;
    var note = document.getElementById(fieldId(q.id) + '-error');
    box.classList.toggle('err', Boolean(message));
    note.textContent = message || '';
    var grouped = isChoice(q) || isUpload(q);
    var target = grouped ? box : document.getElementById(fieldId(q.id));
    describedBy(target, note.id, Boolean(message));
    if (!grouped) {
      if (message) target.setAttribute('aria-invalid', 'true');
      else target.removeAttribute('aria-invalid');
    }
  }

  function messageFor(q, code) {
    if (!code) return '';
    if (q.type === 'email') return 'Please enter an email I can reply to.';
    if (code === 'required') return isChoice(q) ? 'Please pick one.' : 'Please fill this in.';
    if (code === 'too-many') return 'Please pick up to ' + q.max + '.';
    return 'Please keep this shorter.';
  }

  // Checks the questions on this screen; marks each problem and focuses the first one.
  function checkStep() {
    var errors = (mode === 'quick' ? booking.validateShort(answers, 'short') : booking.validate(answers)).errors;
    var first = null;
    screenQuestions().forEach(function (q) {
      var message = messageFor(q, errors[q.id]);
      setError(q, message);
      if (message && !first) first = q;
    });
    if (first) {
      var box = fieldsBox.querySelector('[data-q="' + first.id + '"]');
      box.querySelector('input, textarea').focus();
    }
    return !first;
  }

  function capture(event) {
    var input = event.target;
    var q = byId[input.name];
    if (q && q.type === 'many') {
      var picked = Array.prototype.map.call(
        form.querySelectorAll('input[name="' + q.id + '"]:checked'),
        function (box) { return box.value; });
      if (q.max && picked.length > q.max) {
        input.checked = false;
        picked = picked.filter(function (value) { return value !== input.value; });
      }
      answers[q.id] = picked;
    } else if (q && q.type === 'one') {
      answers[q.id] = input.value;
      syncFollow(q);
    } else if (q || followParent[input.name]) {
      answers[input.name] = input.value;
    } else {
      return;
    }
    syncShown();
    var owner = q || followParent[input.name];
    if (fieldsBox.querySelector('[data-q="' + owner.id + '"].err')) setError(owner, '');
  }

  // ---- Photos ------------------------------------------------------------------------------

  var LONGEST_EDGE = 1600;
  // Each photo is shrunk to fit its share of the total, so a request with every photo slot filled still fits.
  var PHOTO_TARGET = Math.min(
    booking.MAX_PHOTO_BYTES,
    Math.floor(booking.MAX_PHOTOS_BYTES / Object.keys(booking.PHOTO_SLOTS).reduce(function (sum, slot) {
      return sum + booking.PHOTO_SLOTS[slot];
    }, 0)));

  function loadImage(file) {
    return new Promise(function (resolve, reject) {
      var url = URL.createObjectURL(file);
      var image = new Image();
      image.onload = function () { URL.revokeObjectURL(url); resolve(image); };
      image.onerror = function () { URL.revokeObjectURL(url); reject(new Error('unreadable')); };
      image.src = url;
    });
  }

  function toBlob(canvas, type, quality) {
    return new Promise(function (resolve) { canvas.toBlob(resolve, type, quality); });
  }

  // Redraws the photo at most LONGEST_EDGE px on its long side and saves it as small as PHOTO_TARGET allows.
  // A PNG stays a PNG (a logo keeps its transparency) unless that is too big, when it becomes a JPEG.
  function shrink(file) {
    return loadImage(file).then(function (image) {
      var scale = Math.min(1, LONGEST_EDGE / Math.max(image.naturalWidth, image.naturalHeight));
      var wasPng = file.type === 'image/png';

      function attempt(factor) {
        var canvas = document.createElement('canvas');
        canvas.width = Math.max(1, Math.round(image.naturalWidth * scale * factor));
        canvas.height = Math.max(1, Math.round(image.naturalHeight * scale * factor));
        var context = canvas.getContext('2d');
        context.drawImage(image, 0, 0, canvas.width, canvas.height);
        var qualities = [0.85, 0.75, 0.65, 0.55];

        function tryQuality(i) {
          return toBlob(canvas, 'image/jpeg', qualities[i]).then(function (blob) {
            if (blob && blob.size <= PHOTO_TARGET) return blob;
            if (i + 1 < qualities.length) return tryQuality(i + 1);
            return factor > 0.3 ? attempt(factor * 0.8) : blob;
          });
        }

        return (wasPng ? toBlob(canvas, 'image/png') : Promise.resolve(null)).then(function (pngBlob) {
          if (pngBlob && pngBlob.size <= PHOTO_TARGET) return pngBlob;
          // A JPEG has no transparency: put the picture on white first.
          context.globalCompositeOperation = 'destination-over';
          context.fillStyle = '#fff';
          context.fillRect(0, 0, canvas.width, canvas.height);
          return tryQuality(0);
        });
      }
      return attempt(1);
    });
  }

  var pending = Promise.resolve();

  function addPhotos(q, input) {
    var files = Array.prototype.slice.call(input.files || []);
    input.value = '';
    var room = q.max - photos[q.slot].length;
    if (!files.length) return;
    setError(q, '');
    if (files.length > room) {
      setError(q, room > 0 ? 'You can add ' + room + ' more here.' : 'You can add up to ' + q.max + ' here. Remove one first.');
      files = files.slice(0, Math.max(room, 0));
    }
    // One chain for every pick, so shrinking never overlaps and send() can wait for it.
    files.forEach(function (file) {
      pending = pending.then(function () {
        return shrink(file).then(function (blob) {
          if (!blob || blob.size > booking.MAX_PHOTO_BYTES) throw new Error('too big');
          // The room was worked out before shrinking; another pick may have filled it since.
          if (photos[q.slot].length >= q.max) {
            setError(q, 'You can add up to ' + q.max + ' here. Remove one first.');
            return;
          }
          photos[q.slot].push({ blob: blob, name: file.name, url: URL.createObjectURL(blob) });
          renderThumbs(q);
        }).catch(function (error) {
          setError(q, error.message === 'too big'
            ? file.name + ' is too big even after shrinking. Please try a smaller photo.'
            : "I couldn't read " + file.name + '. Please use a JPEG or PNG photo.');
        });
      });
    });
  }

  fieldsBox.addEventListener('change', function (event) {
    var input = event.target;
    var slot = input.getAttribute && input.getAttribute('data-slot');
    if (!slot) return;
    var q = QUESTIONS.filter(function (item) { return item.slot === slot; })[0];
    addPhotos(q, input);
  });

  // ---- Screens -----------------------------------------------------------------------------

  function goToStep(index) {
    step = index;
    renderStep();
    stepName.focus();
  }

  function button(text, className, href) {
    var link = el('a', 'btn ' + className, text);
    link.href = href;
    return link;
  }

  // The link to a form, keeping the visit's other tags (ref, src, landing) in the address.
  function formUrl(name) {
    var params = new URLSearchParams(window.location.search);
    if (name) params.set('form', name);
    else params.delete('form');
    var query = params.toString();
    return window.location.pathname + (query ? '?' + query : '');
  }

  // Shows the choice, or one form. The answers and photos stay in memory across switches.
  function setMode(next, options) {
    mode = next;
    done.hidden = true;
    choice.hidden = mode !== 'choice';
    form.hidden = mode === 'choice';
    nav.hidden = false;
    lede.textContent = LEDE[mode];
    if (mode === 'choice') {
      switchBox.hidden = true;
    } else {
      step = mode === 'quick' ? 0 : visibleSteps()[0];
      renderStep();
    }
    if (options && options.focus) {
      (mode === 'choice' ? document.getElementById('book-title') : stepName).focus({ preventScroll: true });
    }
  }

  function modeFromAddress() {
    var name = new URLSearchParams(window.location.search).get('form');
    return name === 'quick' || name === 'detailed' ? name : 'choice';
  }

  function chooseMode(name) {
    // replaceState: a second history entry would stop "Back to the homepage" closing this tab.
    window.history.replaceState({}, '', formUrl(name === 'choice' ? '' : name));
    setMode(name, { focus: true });
    window.scrollTo(0, 0);
  }

  // The last screen: "sent" after the Worker took the answers, "email" when the
  // visitor's email app was opened with them instead.
  function showDone(how, final, mail, kind) {
    progress.hidden = false;
    progress.replaceChildren.apply(progress, STEPS.map(function () { return el('i', 'on'); }));
    stepName.textContent = how === 'sent' ? 'Sent' : 'Last step: send the email';
    fieldsBox.replaceChildren();
    nav.hidden = true;
    privacy.hidden = true;
    problem.hidden = true;
    switchBox.hidden = true;

    var first = (final.name || '').split(' ')[0];
    var tick = el('div', 'tick');
    tick.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M5 12l5 5 9-10"/></svg>';
    var quick = kind === 'quick';
    var heading = el('h2', null, how === 'sent'
      ? 'Thanks' + (first ? ', ' + first : '') + (quick ? ". I've got it." : ". That's everything I need.")
      : 'Almost done' + (first ? ', ' + first : '') + '.');
    heading.tabIndex = -1;

    var actions = el('div', 'actions');
    var paragraphs;
    if (how === 'sent' && quick) {
      paragraphs = [
        "I'll reply to " + final.email + " within 2 working days with your free homepage mockup. I'll build it from what's already on your website, Facebook page or Google listing, so there's usually nothing else to send.",
        "Got a logo or photos you'd like me to use? You can reply to my email with them attached.",
        'Want a mockup closer to what you have in mind? The detailed form takes about 15 minutes and is optional.'
      ];
      var more = el('button', 'btn btn--light', 'Add more detail');
      more.type = 'button';
      more.addEventListener('click', function () { chooseMode('detailed'); });
      actions.appendChild(more);
    } else if (how === 'sent') {
      paragraphs = [
        "I'll reply to " + final.email + ' within 2 working days with your free homepage mockup, built from your answers and photos.'
      ];
    } else {
      paragraphs = [
        mail.shortened
          ? 'Your email app should now open with your answers, but some long ones were shortened to fit. Add the rest where it says "shortened", then press Send there, and I\'ll reply within 2 working days with your free homepage mockup.'
          : 'Your email app should now open with your answers filled in. Press Send there, and I\'ll reply within 2 working days with your free homepage mockup.',
        quick
          ? 'You can attach your logo or photos to that email too.'
          : 'Please attach your photos and logo to that email: the form cannot send them this way.'
      ];
      var again = button('Open the email again', 'btn--primary', mail.href);
      again.target = '_blank';
      again.rel = 'noopener noreferrer';
      actions.appendChild(again);
    }
    var home = button('Back to the homepage', how === 'sent' && !quick ? 'btn--primary' : 'btn--light', '../');
    home.setAttribute('data-back-home', '');
    actions.appendChild(home);

    done.replaceChildren(tick, heading);
    paragraphs.forEach(function (text) { done.appendChild(el('p', null, text)); });
    done.appendChild(actions);
    done.hidden = false;
    heading.focus();
    return actions;
  }

  function showProblem(final) {
    problem.replaceChildren(
      document.createTextNode("Sorry, your answers didn't send. Please try again, or "));
    var link = el('a', null, 'send them by email');
    link.href = booking.answersByEmail(email, final).href;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    problem.appendChild(link);
    problem.appendChild(document.createTextNode(photoCount() ? '. Your photos can go in that email as attachments.' : '.'));
    problem.hidden = false;
  }

  function photoCount() {
    return Object.keys(photos).reduce(function (sum, slot) { return sum + photos[slot].length; }, 0);
  }

  // The answers to send: those typed, minus the boxes of sections the visitor un-picked after
  // filling them in. validate() and validateShort() then keep what each form accepts.
  function cleaned() {
    var shown = {};
    Object.keys(answers).forEach(function (id) {
      var q = byId[id] || followParent[id];
      if (q && booking.isShown(q, answers)) shown[id] = answers[id];
    });
    HIDDEN_KEYS.forEach(function (id) { if (answers[id]) shown[id] = answers[id]; });
    return shown;
  }

  function sendByEmail(final, kind) {
    var actions = showDone('email', final, booking.answersByEmail(email, final), kind);
    actions.querySelector('a').click();
  }

  function send() {
    var kind = mode;
    var check = kind === 'quick' ? booking.validateShort(cleaned(), 'short') : booking.validate(cleaned());
    if (!check.ok) {
      // Only possible if an earlier step was skipped somehow: go back to the first problem.
      if (kind === 'quick') {
        checkStep();
        return;
      }
      var firstStep = Math.min.apply(null, Object.keys(check.errors).map(function (id) {
        return (byId[id] || followParent[id]).step;
      }));
      goToStep(firstStep);
      checkStep();
      return;
    }
    if (trap && trap.value) {
      // Only automated form fillers see the hidden field: thank them and send nothing.
      showDone('sent', check.answers, null, kind);
      return;
    }
    if (!endpoint) {
      sendByEmail(check.answers, kind);
      return;
    }

    sending = true;
    next.disabled = true;
    next.textContent = 'Sending…';
    problem.hidden = true;

    var wait = Promise.all([new Promise(function (resolve) {
      setTimeout(resolve, Math.max(0, MIN_WAIT_MS - (Date.now() - startedAt)));
    }), pending]);
    wait
      .then(function () {
        var payload = { answers: check.answers, website: '', elapsed: Date.now() - startedAt };
        if (kind === 'quick') payload.kind = 'short';
        var slots = Object.keys(photos);
        var files = kind === 'quick' ? [] : slots.filter(function (slot) {
          // Photos of a box the visitor can no longer see (the logo after choosing "Neither yet") stay home.
          return QUESTIONS.some(function (q) { return q.slot === slot && booking.isShown(q, answers); });
        });
        var hasPhotos = files.some(function (slot) { return photos[slot].length; });
        if (!hasPhotos) {
          return fetch(endpoint, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
        }
        // Photos travel as files beside the answers; the browser sets the multipart Content-Type itself.
        var data = new FormData();
        data.append('payload', JSON.stringify(payload));
        files.forEach(function (slot) {
          photos[slot].forEach(function (photo) { data.append(slot, photo.blob, photo.name); });
        });
        return fetch(endpoint, { method: 'POST', body: data });
      })
      .then(function (response) {
        return response.json().catch(function () { return {}; }).then(function (body) {
          if (!response.ok || !body.ok) throw new Error('Not sent: ' + response.status);
        });
      })
      .then(function () {
        if (window.SOTERAS_ADS) window.SOTERAS_ADS.conversion();
        showDone('sent', check.answers, null, kind);
      }, function () {
        showProblem(check.answers);
      })
      .then(function () {
        sending = false;
        next.disabled = false;
        next.textContent = 'Send';
      });
  }

  form.addEventListener('input', capture);
  form.addEventListener('change', capture);
  form.addEventListener('submit', function (event) {
    event.preventDefault();
    if (sending || !checkStep()) return;
    if (mode === 'detailed' && step === 1) sectionsKnown = true;
    var steps = visibleSteps();
    var position = steps.indexOf(step);
    if (mode === 'detailed' && position < steps.length - 1) goToStep(steps[position + 1]);
    else send();
  });
  back.addEventListener('click', function () {
    var steps = visibleSteps();
    var position = steps.indexOf(step);
    if (mode === 'detailed' && position > 0 && !sending) goToStep(steps[position - 1]);
  });
  switchButton.addEventListener('click', function () {
    if (!sending) chooseMode(mode === 'quick' ? 'detailed' : 'quick');
  });

  choice.addEventListener('click', function (event) {
    var link = event.target.closest && event.target.closest('a[data-form]');
    if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    chooseMode(link.getAttribute('data-form'));
  });
  window.addEventListener('popstate', function () { setMode(modeFromAddress(), { focus: true }); });

  // A card's link, /book/?ref=CODE, fills the referral question. The visitor can still edit or clear it.
  var params = new URLSearchParams(window.location.search);
  var referral = (params.get('ref') || '').trim().slice(0, booking.MAX_LENGTH.text);
  if (referral) {
    answers.ref = referral;
    referred = true;
  }

  // An ad's campaign code and landing page arrive in the link as src and landing. They go
  // to the Worker as hidden answers and are never shown; booking.validate keeps only
  // well-formed ones.
  var HIDDEN_KEYS = booking.HIDDEN.map(function (field) { return field.id; });
  booking.HIDDEN.forEach(function (field) {
    var value = (params.get(field.id) || '').trim();
    if (field.pattern.test(value)) answers[field.id] = value;
  });
  if (!answers.src) delete answers.landing;

  // The choice links keep the visit's other tags, so an ad's code survives the pick.
  choice.querySelectorAll('a[data-form]').forEach(function (link) {
    link.href = formUrl(link.getAttribute('data-form'));
  });

  setMode(modeFromAddress());
})();
