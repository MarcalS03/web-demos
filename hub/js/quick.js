/*
 * The short mockup form in the hero of the four service pages (#quick). It checks the answers
 * with the short list in hub/js/booking.js and sends them to the booking Worker, which emails
 * them as a "Short request" brief. After sending, the card becomes the thank-you.
 *
 * On a visit from an ad (?src=ads-a, see hub/js/hub.js) it sends the campaign code and the
 * landing page as the hidden answers src and landing, and puts them on the thank-you link to
 * /book/, which hub.js could not rewrite because the link is built after the page loads.
 * It also shows the slim bar (the same words as the header button) on phones while the form is out of view.
 * Nothing is stored in the browser: the code is read from the address each time.
 */
(function () {
  'use strict';

  var booking = window.SOTERAS_BOOKING;
  var content = window.HUB_CONTENT || {};
  var form = document.getElementById('quick');
  if (!booking || !form) return;

  var endpoint = (content.booking && content.booking.endpoint) || '';
  var email = (content.contact && content.contact.email) || 'hello@soterasdigital.com';
  var kind = form.getAttribute('data-kind') === 'check' ? 'check' : 'short';

  // The same shape checks as hub/js/hub.js, which sets src and landing on the links of a page opened from an ad.
  var params = new URLSearchParams(window.location.search);
  var hidden = {};
  booking.HIDDEN.forEach(function (field) {
    var value = (params.get(field.id) || '').trim();
    if (field.pattern.test(value)) hidden[field.id] = value;
  });
  if (hidden.src && !hidden.landing) hidden.landing = window.location.pathname;
  if (!hidden.src) hidden = {};
  var startedAt = Date.now();
  // The Worker treats a form sent sooner than this after the page opened as a bot, so a person
  // who autofills and presses Send at once is made to wait the few seconds instead of being dropped.
  var MIN_WAIT_MS = 5200;
  var sending = false;

  var problem = document.getElementById('quick-problem');
  var button = document.getElementById('quick-send');
  var trap = document.getElementById('quick-website');
  var names = booking.SHORT_IDS;

  function input(id) {
    return document.getElementById('quick-' + id);
  }

  function setError(id, message) {
    var box = form.querySelector('[data-q="' + id + '"]');
    var field = input(id);
    var note = document.getElementById('quick-' + id + '-error');
    box.classList.toggle('err', Boolean(message));
    note.textContent = message || '';
    if (message) {
      field.setAttribute('aria-invalid', 'true');
      field.setAttribute('aria-describedby', note.id);
    } else {
      field.removeAttribute('aria-invalid');
      field.removeAttribute('aria-describedby');
    }
  }

  function messageFor(id, code) {
    if (!code) return '';
    if (id === 'email') return 'Please enter an email I can reply to.';
    if (id === 'online' && code === 'required') return 'Please add your website address.';
    if (code === 'required') return 'Please fill this in.';
    return 'Please keep this shorter.';
  }

  function answers() {
    var values = {};
    names.forEach(function (id) { values[id] = input(id).value; });
    Object.keys(hidden).forEach(function (id) { values[id] = hidden[id]; });
    return values;
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  // The card becomes the thank-you, with the way on to the detailed form.
  function showDone(final) {
    var first = (final.name || '').split(' ')[0];
    var done = el('div', 'quick__done');
    var tick = el('div', 'tick');
    tick.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M5 12l5 5 9-10"/></svg>';
    var heading = el('h2', null, 'Thanks' + (first ? ', ' + first : '') + ". I've got it.");
    heading.tabIndex = -1;
    var what = kind === 'check' ? 'your free website check' : 'your free homepage mockup';
    var actions = el('div', 'actions');
    var more = el('a', 'btn btn--light', kind === 'check' ? 'Answer the full questions' : 'Add more detail');
    // The website check keeps its old link to the mockup form; a short mockup request goes straight to the detailed one.
    var tags = new URLSearchParams(hidden);
    if (kind !== 'check') tags.set('form', 'detailed');
    more.href = '../book/' + (tags.toString() ? '?' + tags.toString() : '');
    more.target = '_blank';
    more.rel = 'noopener noreferrer';
    actions.appendChild(more);
    done.appendChild(tick);
    done.appendChild(heading);
    done.appendChild(el('p', null, "I'll reply to " + final.email + ' within 2 working days with ' + what + '.'));
    done.appendChild(el('p', null, (kind === 'check' ? "I'll work from" : "I'll build it from") + " what's already on your website, Facebook page or Google listing, so there's usually nothing else to send."));
    done.appendChild(el('p', null, "Got a logo or photos you'd like me to use? You can reply to my email with them attached."));
    done.appendChild(el('p', null, kind === 'check'
      ? 'Want a more exact result? The full questions take about 5 minutes and are optional.'
      : 'Want a mockup closer to what you have in mind? The detailed form takes about 15 minutes and is optional.'));
    done.appendChild(actions);
    form.replaceChildren(done);
    form.removeAttribute('aria-labelledby');
    form.setAttribute('aria-label', 'Request sent');
    heading.focus();
    hideBar();
  }

  function showProblem(final) {
    problem.replaceChildren(document.createTextNode("Sorry, that didn't send. Please try again, or "));
    var link = el('a', null, 'send it by email');
    link.href = booking.answersByEmail(email, final, kind).href;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    problem.appendChild(link);
    problem.appendChild(document.createTextNode('.'));
    problem.hidden = false;
  }

  function submit(event) {
    event.preventDefault();
    if (sending) return;
    var check = booking.validateShort(answers(), kind);
    var first = null;
    names.forEach(function (id) {
      var message = messageFor(id, check.errors[id]);
      setError(id, message);
      if (message && !first) first = id;
    });
    problem.hidden = true;
    if (first) {
      input(first).focus();
      return;
    }

    sending = true;
    button.disabled = true;
    button.textContent = 'Sending…';

    function finish() {
      sending = false;
      button.disabled = false;
      button.textContent = kind === 'check' ? 'Send for a free check' : 'Send me my free mockup';
    }

    if (trap.value) {
      // Only automated form fillers see the hidden field: thank them and send nothing.
      showDone(check.answers);
      return;
    }
    if (!endpoint) {
      showProblem(check.answers);
      finish();
      return;
    }
    var wait = new Promise(function (resolve) {
      setTimeout(resolve, Math.max(0, MIN_WAIT_MS - (Date.now() - startedAt)));
    });
    wait
      .then(function () {
        return fetch(endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ answers: check.answers, kind: kind, website: '', elapsed: Date.now() - startedAt })
        });
      })
      .then(function (response) {
        return response.json().catch(function () { return {}; }).then(function (body) {
          if (!response.ok || !body.ok) throw new Error('Not sent: ' + response.status);
        });
      })
      .then(function () {
        if (window.SOTERAS_ADS) window.SOTERAS_ADS.conversion();
        showDone(check.answers);
      }, function () {
        showProblem(check.answers);
        finish();
      });
  }

  form.addEventListener('submit', submit);
  // Disabled in the markup so that, without this script, Send cannot reload the page and put the answers in the address.
  button.disabled = false;
  form.addEventListener('input', function (event) {
    var box = event.target.closest && event.target.closest('[data-q]');
    if (box && box.classList.contains('err')) setError(box.getAttribute('data-q'), '');
  });

  // The header and closing buttons jump to the form in place; the cursor then lands in its first field.
  document.querySelectorAll('a[href="#quick"]').forEach(function (link) {
    link.addEventListener('click', function () {
      setTimeout(function () {
        var first = input(names[0]);
        if (first) first.focus({ preventScroll: true });
      }, 0);
    });
  });

  // The pinned phone bar shows only while the form is out of view.
  var bar = document.getElementById('quickbar');
  var observer = null;
  function hideBar() {
    if (observer) observer.disconnect();
    if (bar) bar.hidden = true;
    document.body.classList.remove('has-quickbar');
  }
  if (bar && 'IntersectionObserver' in window) {
    observer = new IntersectionObserver(function (entries) {
      var visible = entries[entries.length - 1].isIntersecting;
      bar.hidden = visible;
      document.body.classList.toggle('has-quickbar', !visible);
    });
    observer.observe(form);
  }
})();
