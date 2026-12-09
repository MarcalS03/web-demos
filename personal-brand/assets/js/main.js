/* Fernlight Studio - small progressive enhancements.
   Every page works without this file; it adds the mobile menu,
   gallery filters, the photo viewer and friendly form validation. */
(function () {
  'use strict';

  /* ---------- Mobile navigation ---------- */
  var toggle = document.querySelector('.nav-toggle');
  var nav = document.getElementById('site-nav');
  if (toggle && nav) {
    var setOpen = function (open) {
      toggle.setAttribute('aria-expanded', String(open));
      nav.classList.toggle('is-open', open);
    };
    toggle.addEventListener('click', function () {
      setOpen(toggle.getAttribute('aria-expanded') !== 'true');
    });
    nav.addEventListener('click', function (event) {
      if (event.target.closest('a')) setOpen(false);
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && toggle.getAttribute('aria-expanded') === 'true') {
        setOpen(false);
        toggle.focus();
      }
    });
    window.matchMedia('(min-width: 981px)').addEventListener('change', function (mq) {
      if (mq.matches) setOpen(false);
    });
  }

  /* ---------- Gallery filters ---------- */
  var gallery = document.getElementById('gallery');
  var filterButtons = document.querySelectorAll('.filter[data-filter]');
  filterButtons.forEach(function (button) {
    button.addEventListener('click', function () {
      var filter = button.getAttribute('data-filter');
      filterButtons.forEach(function (b) { b.setAttribute('aria-pressed', String(b === button)); });
      gallery.querySelectorAll('.gallery__item').forEach(function (item) {
        item.hidden = filter !== 'all' && item.getAttribute('data-cat') !== filter;
      });
    });
  });

  /* ---------- Photo viewer ---------- */
  var lightbox = document.getElementById('lightbox');
  if (gallery && lightbox && typeof lightbox.showModal === 'function') {
    // The viewer's <img> is created here rather than in the markup, because an <img>
    // needs a src and the viewer has no photo to show until one is opened.
    var lbImg = document.createElement('img');
    lbImg.alt = '';
    lightbox.querySelector('.lightbox__figure').appendChild(lbImg);
    var lbCaption = lightbox.querySelector('.lightbox__caption');
    var lbCount = lightbox.querySelector('.lightbox__count');
    var current = 0;
    var visible = [];

    var show = function (index) {
      current = (index + visible.length) % visible.length;
      var btn = visible[current];
      var thumb = btn.querySelector('img');
      lbImg.src = btn.getAttribute('data-full');
      lbImg.alt = thumb.alt;
      lbCaption.textContent = btn.getAttribute('data-caption') || '';
      lbCount.textContent = (current + 1) + ' of ' + visible.length;
    };

    gallery.addEventListener('click', function (event) {
      var btn = event.target.closest('.gallery__btn');
      if (!btn) return;
      visible = Array.prototype.filter.call(
        gallery.querySelectorAll('.gallery__btn'),
        function (b) { return !b.closest('.gallery__item').hidden; }
      );
      show(visible.indexOf(btn));
      lightbox.showModal();
    });

    lightbox.querySelector('.lb-close').addEventListener('click', function () { lightbox.close(); });
    lightbox.querySelector('.lb-prev').addEventListener('click', function () { show(current - 1); });
    lightbox.querySelector('.lb-next').addEventListener('click', function () { show(current + 1); });
    lightbox.addEventListener('keydown', function (event) {
      if (event.key === 'ArrowLeft') show(current - 1);
      if (event.key === 'ArrowRight') show(current + 1);
    });
    lightbox.addEventListener('click', function (event) {
      if (event.target === lightbox || event.target.classList.contains('lightbox__figure')) lightbox.close();
    });
    lightbox.addEventListener('close', function () { lbImg.removeAttribute('src'); });
  }

  /* ---------- Enquiry form ---------- */
  var form = document.getElementById('enquiry-form');
  if (!form) return;

  form.setAttribute('novalidate', '');
  var alertBox = document.getElementById('form-alert');
  var success = document.getElementById('form-success');

  // Pre-select the session type when arriving from a package button (?type=wedding).
  var typeParam = new URLSearchParams(window.location.search).get('type');
  if (typeParam) {
    var preset = form.querySelector('input[name="type"][value="' + typeParam.replace(/[^a-z]/g, '') + '"]');
    if (preset) preset.checked = true;
  }

  var messages = {
    name: 'Please tell me your name.',
    email: 'Please enter an email address like name@example.com.',
    type: 'Please choose what you are planning.',
    date: 'That date is in the past. Pick a future date, or leave it blank if you are not sure yet.',
    message: 'Please write a few words (at least 20 characters) so I can reply properly.',
    consent: 'Please tick this so I can reply to you by email.'
  };

  var today = new Date();
  today.setHours(0, 0, 0, 0);
  var dateInput = form.elements.date;
  var pad = function (n) { return String(n).padStart(2, '0'); };
  if (dateInput) dateInput.min = today.getFullYear() + '-' + pad(today.getMonth() + 1) + '-' + pad(today.getDate());

  function check(name) {
    var el = form.elements[name];
    if (!el) return true;
    var ok = true;
    if (name === 'type') {
      ok = !!form.querySelector('input[name="type"]:checked');
    } else if (name === 'email') {
      ok = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(el.value.trim());
    } else if (name === 'date') {
      ok = !el.value || new Date(el.value + 'T00:00:00') >= today;
    } else if (name === 'message') {
      ok = el.value.trim().length >= 20;
    } else if (name === 'consent') {
      ok = el.checked;
    } else {
      ok = el.value.trim().length > 0;
    }
    var target = name === 'type' ? form.querySelector('.chips') : el;
    var error = document.getElementById(name + '-error');
    target.setAttribute('aria-invalid', String(!ok));
    if (error) error.textContent = ok ? '' : messages[name];
    return ok;
  }

  var fields = ['name', 'email', 'type', 'date', 'message', 'consent'];

  // Re-check a field as soon as the visitor fixes it.
  form.addEventListener('input', function (event) {
    var name = event.target.name;
    if (fields.indexOf(name) === -1) return;
    var target = name === 'type' ? form.querySelector('.chips') : event.target;
    if (target.getAttribute('aria-invalid') === 'true') check(name);
  });
  form.addEventListener('focusout', function (event) {
    var name = event.target.name;
    if (fields.indexOf(name) !== -1 && name !== 'type' && event.target.type !== 'checkbox' && event.target.value) check(name);
  });

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    var firstInvalid = null;
    fields.forEach(function (name) {
      if (!check(name) && !firstInvalid) {
        firstInvalid = name === 'type' ? form.querySelector('input[name="type"]') : form.elements[name];
      }
    });

    if (firstInvalid) {
      var count = form.querySelectorAll('[aria-invalid="true"]').length;
      alertBox.textContent = count === 1
        ? 'One thing needs a second look before this can be sent.'
        : count + ' things need a second look before this can be sent.';
      alertBox.hidden = false;
      firstInvalid.focus();
      return;
    }

    // Demo only: nothing is sent anywhere. Show a friendly confirmation instead.
    alertBox.hidden = true;
    var data = new FormData(form);
    var typeLabel = form.querySelector('input[name="type"]:checked').parentElement.textContent.trim();
    var firstName = String(data.get('name')).trim().split(/\s+/)[0];
    success.querySelector('[data-out="name"]').textContent = firstName;
    success.querySelector('[data-out="type"]').textContent = typeLabel;
    success.querySelector('[data-out="date"]').textContent = data.get('date')
      ? new Date(data.get('date') + 'T00:00:00').toLocaleDateString('en-IE', { day: 'numeric', month: 'long', year: 'numeric' })
      : 'Not decided yet';
    success.querySelector('[data-out="email"]').textContent = String(data.get('email')).trim();
    form.hidden = true;
    success.hidden = false;
    success.focus();
    success.scrollIntoView({ block: 'start', behavior: 'smooth' });
  });

  var again = document.getElementById('form-again');
  if (again) {
    again.addEventListener('click', function () {
      form.reset();
      success.hidden = true;
      form.hidden = false;
      form.elements.name.focus();
    });
  }
})();
