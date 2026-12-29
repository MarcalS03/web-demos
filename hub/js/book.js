/*
 * The free-mockup form on /book/: four short steps built from the questions in
 * hub/js/booking.js. With booking.endpoint set in hub/js/content.js the answers go to
 * the form's Worker (worker/), which emails them as a brief; without an endpoint, or if
 * sending fails, the form opens the visitor's email app with their answers filled in.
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

  var answers = {};
  var step = 0;
  var sending = false;
  var startedAt = Date.now();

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

  function stepQuestions() {
    return QUESTIONS.filter(function (q) { return q.step === step; });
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

  function renderField(q) {
    var choice = isChoice(q);
    var box = el(choice ? 'fieldset' : 'div', 'fld');
    box.setAttribute('data-q', q.id);

    var title = el(choice ? 'legend' : 'label', null, q.label);
    if (!choice) title.htmlFor = fieldId(q.id);
    if (!q.required) {
      title.appendChild(document.createTextNode(' '));
      title.appendChild(el('span', 'opt', '(optional)'));
    }
    box.appendChild(title);

    var hintId = fieldId(q.id) + '-hint';
    if (q.hint) {
      var hint = el('span', 'hint', q.hint);
      hint.id = hintId;
      box.appendChild(hint);
    }

    if (choice) {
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
    } else {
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

  function restore() {
    stepQuestions().forEach(function (q) {
      var value = answers[q.id];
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

  function renderStep() {
    progress.replaceChildren.apply(progress, STEPS.map(function (name, i) {
      return el('i', i <= step ? 'on' : '');
    }));
    stepName.textContent = 'Step ' + (step + 1) + ' of ' + STEPS.length + ' · ' + STEPS[step];
    fieldsBox.replaceChildren.apply(fieldsBox, stepQuestions().map(renderField));
    back.classList.toggle('is-hidden', step === 0);
    next.textContent = step === STEPS.length - 1 ? 'Send' : 'Next';
    privacy.hidden = step !== STEPS.length - 1;
    problem.hidden = true;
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
    var target = isChoice(q) ? box : document.getElementById(fieldId(q.id));
    describedBy(target, note.id, Boolean(message));
    if (!isChoice(q)) {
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

  // Checks the questions on this step; marks each problem and focuses the first one.
  function checkStep() {
    var errors = booking.validate(answers).errors;
    var first = null;
    stepQuestions().forEach(function (q) {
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
    var owner = q || followParent[input.name];
    if (fieldsBox.querySelector('[data-q="' + owner.id + '"].err')) setError(owner, '');
  }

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

  // The last screen: "sent" after the Worker took the answers, "email" when the
  // visitor's email app was opened with them instead.
  function showDone(mode, final, mail) {
    progress.replaceChildren.apply(progress, STEPS.map(function () { return el('i', 'on'); }));
    stepName.textContent = mode === 'sent' ? 'Sent' : 'Last step: send the email';
    fieldsBox.replaceChildren();
    nav.hidden = true;
    privacy.hidden = true;
    problem.hidden = true;

    var first = (final.name || '').split(' ')[0];
    var tick = el('div', 'tick');
    tick.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M5 12l5 5 9-10"/></svg>';
    var heading = el('h2', null, mode === 'sent'
      ? 'Thanks' + (first ? ', ' + first : '') + ". That's everything I need."
      : 'Almost done' + (first ? ', ' + first : '') + '.');
    heading.tabIndex = -1;

    var actions = el('div', 'actions');
    var paragraphs;
    if (mode === 'sent') {
      paragraphs = [
        "I'll reply to " + final.email + ' within 2 working days with your free homepage mockup. I\'ll build it from what\'s already on your website, Facebook page or Google listing, so there\'s usually nothing else to send.',
        "Got a logo or photos you'd like me to use? You can reply to my email with them attached."
      ];
    } else {
      paragraphs = [
        mail.shortened
          ? 'Your email app should now open with your answers, but some long ones were shortened to fit. Add the rest where it says "shortened", then press Send there, and I\'ll reply within 2 working days with your free homepage mockup. I\'ll build it from what\'s already on your website, Facebook page or Google listing, so there\'s usually nothing else to send.'
          : 'Your email app should now open with your answers filled in. Press Send there, and I\'ll reply within 2 working days with your free homepage mockup. I\'ll build it from what\'s already on your website, Facebook page or Google listing, so there\'s usually nothing else to send.',
        'You can attach your logo or photos to that email too.'
      ];
      var again = button('Open the email again', 'btn--primary', mail.href);
      again.target = '_blank';
      again.rel = 'noopener noreferrer';
      actions.appendChild(again);
    }
    var home = button('Back to the homepage', mode === 'sent' ? 'btn--primary' : 'btn--light', '../');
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
    problem.appendChild(document.createTextNode('.'));
    problem.hidden = false;
  }

  function sendByEmail(final) {
    var actions = showDone('email', final, booking.answersByEmail(email, final));
    actions.querySelector('a').click();
  }

  function send() {
    var check = booking.validate(answers);
    if (!check.ok) {
      // Only possible if an earlier step was skipped somehow: go back to the first problem.
      var firstStep = Math.min.apply(null, Object.keys(check.errors).map(function (id) {
        return (byId[id] || followParent[id]).step;
      }));
      goToStep(firstStep);
      checkStep();
      return;
    }
    if (trap && trap.value) {
      // Only automated form fillers see the hidden field: thank them and send nothing.
      showDone('sent', check.answers);
      return;
    }
    if (!endpoint) {
      sendByEmail(check.answers);
      return;
    }

    sending = true;
    next.disabled = true;
    next.textContent = 'Sending…';
    problem.hidden = true;
    fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ answers: check.answers, website: '', elapsed: Date.now() - startedAt })
    })
      .then(function (response) {
        return response.json().catch(function () { return {}; }).then(function (body) {
          if (!response.ok || !body.ok) throw new Error('Not sent: ' + response.status);
        });
      })
      .then(function () {
        if (window.SOTERAS_ADS) window.SOTERAS_ADS.conversion();
        showDone('sent', check.answers);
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
    if (step < STEPS.length - 1) goToStep(step + 1);
    else send();
  });
  back.addEventListener('click', function () {
    if (step > 0 && !sending) goToStep(step - 1);
  });

  // A card's link, /book/?ref=CODE, fills the referral question. The visitor can still edit or clear it.
  var referral = (new URLSearchParams(window.location.search).get('ref') || '').trim().slice(0, booking.MAX_LENGTH.text);
  if (referral) answers.ref = referral;

  // An ad's campaign code and landing page arrive in the link as src and landing. They go
  // to the Worker as hidden answers and are never shown; booking.validate keeps only
  // well-formed ones.
  var params = new URLSearchParams(window.location.search);
  booking.HIDDEN.forEach(function (field) {
    var value = (params.get(field.id) || '').trim();
    if (field.pattern.test(value)) answers[field.id] = value;
  });
  if (!answers.src) delete answers.landing;

  renderStep();
  form.hidden = false;
})();
