/*
 * Renders the Websites and Data analysis carousels from hub/js/content.js, wires the contact
 * and "Book by email" links, runs the small-screen menu and, on a visit from an ad, adds the
 * campaign code to links to other pages and to the "Book by email" draft. Content lives in content.js; this file turns it into markup.
 */
(function () {
  'use strict';

  // Small-screen menu. The toggle stays hidden without JavaScript, when the links show inline.
  var header = document.querySelector('.site-header');
  var toggle = document.querySelector('.nav-toggle');
  if (header && toggle) {
    var setOpen = function (open) {
      header.classList.toggle('is-open', open);
      toggle.setAttribute('aria-expanded', String(open));
    };
    toggle.hidden = false;
    toggle.addEventListener('click', function () {
      setOpen(toggle.getAttribute('aria-expanded') !== 'true');
    });
    header.querySelectorAll('.nav a').forEach(function (link) {
      link.addEventListener('click', function () { setOpen(false); });
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && header.classList.contains('is-open')) {
        setOpen(false);
        toggle.focus();
      }
    });
  }

  // A visit from an ad lands with ?src=ads-a (or ads-b, ads-c). Carry that code, and the first
  // page landed on, into links to the booking form and to the site's other pages, and into
  // the "Book by email" draft, so a request can say which ad brought it however the visitor
  // gets to book. Nothing is stored: the code lives only in the links of the page that is open.
  // The patterns repeat booking.HIDDEN's so this works on pages that don't load booking.js.
  var query = new URLSearchParams(window.location.search);
  var adSrc = query.get('src');
  var adLanding = query.get('landing');
  var ad = null;
  if (adSrc && /^[A-Za-z0-9_-]{1,40}$/.test(adSrc)) {
    ad = {
      src: adSrc,
      landing: adLanding && /^\/[A-Za-z0-9._\/-]{0,100}$/.test(adLanding) ? adLanding : window.location.pathname
    };
  }
  if (ad && !/^\/book\//.test(window.location.pathname)) {
    document.querySelectorAll('a[href]').forEach(function (link) {
      var url = new URL(link.href, window.location.href);
      var page = /\/$|\.html$/.test(url.pathname);
      if (url.origin !== window.location.origin || !page || url.pathname === window.location.pathname) return;
      url.searchParams.set('src', ad.src);
      url.searchParams.set('landing', ad.landing);
      link.href = url.pathname + url.search + url.hash;
    });
  }

  var content = window.HUB_CONTENT;
  if (!content) return;

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  // A drawn mini website used until a real screenshot exists.
  function placeholderThumb(label) {
    var thumb = el('div', 'thumb thumb--placeholder');
    thumb.setAttribute('aria-hidden', 'true');
    var page = el('div', 'thumb__page');
    page.appendChild(el('span', 'thumb__nav'));
    page.appendChild(el('span', 'thumb__hero'));
    page.appendChild(el('span', 'thumb__line'));
    page.appendChild(el('span', 'thumb__line thumb__line--short'));
    var cols = el('span', 'thumb__cols');
    for (var i = 0; i < 3; i++) cols.appendChild(el('span'));
    page.appendChild(cols);
    thumb.appendChild(page);
    thumb.appendChild(el('span', 'thumb__note', label));
    return thumb;
  }

  // A screenshot in a small browser frame, shared by both carousels.
  function browserFrame(thumbnail, alt) {
    var frame = el('div', 'browser');
    var bar = el('div', 'browser__bar');
    bar.setAttribute('aria-hidden', 'true');
    bar.appendChild(el('i'));
    bar.appendChild(el('i'));
    bar.appendChild(el('i'));
    frame.appendChild(bar);

    if (thumbnail) {
      var img = el('img', 'thumb');
      img.src = thumbnail;
      img.alt = alt;
      img.width = 960;
      img.height = 600;
      img.loading = 'lazy';
      img.decoding = 'async';
      frame.appendChild(img);
    } else {
      frame.appendChild(placeholderThumb('Screenshot coming soon'));
    }
    return frame;
  }

  // Every link that leaves the current page opens in a new tab, so the
  // homepage stays open behind demos, samples and other pages. Only in-page
  // anchors (#contact, #work) keep navigating in place.
  function openInNewTabIfLeavingPage(link) {
    var samePage = /^https?:$/.test(link.protocol) &&
      link.origin === location.origin &&
      link.pathname === location.pathname &&
      link.search === location.search;
    if (samePage) return;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
  }

  function cardLink(text, href, title, className) {
    var link = el('a', 'card__link' + (className ? ' ' + className : ''), text);
    link.href = href;
    openInNewTabIfLeavingPage(link);
    link.appendChild(el('span', 'sr-only', ': ' + title));
    link.appendChild(el('span', 'arrow', '→')).setAttribute('aria-hidden', 'true');
    return link;
  }

  // A project's testimonial, shown under its card. No quote, no element at all.
  function testimonial(project) {
    var t = project.testimonial;
    if (!t || !t.quote) return null;
    var figure = el('figure', 'quote');
    figure.insertAdjacentHTML('beforeend', '<svg class="quote__mark" viewBox="0 0 27 20" width="27" height="20" aria-hidden="true" focusable="false"><path fill="currentColor" d="M0 20v-8.5C0 5.2 3.6 1.3 10 0l1.4 2.7C7.6 4 5.9 6.3 5.7 9.6h4.8V20H0zm15.5 0v-8.5c0-6.3 3.6-10.2 10-11.5l1.4 2.7c-3.8 1.3-5.5 3.6-5.7 6.9H26V20H15.5z"/></svg>');
    var quote = el('blockquote');
    quote.appendChild(el('p', null, t.quote));
    figure.appendChild(quote);
    if (t.name || t.role) {
      var caption = el('figcaption');
      if (t.name) caption.appendChild(el('strong', null, t.name));
      if (t.role) caption.appendChild(el('span', null, t.role));
      figure.appendChild(caption);
    }
    return figure;
  }

  function websiteCard(site) {
    var isClient = site.kind === 'client';
    var card = el('div', 'slide__card');
    card.appendChild(browserFrame(site.thumbnail,
      'Home page of the ' + site.name + (isClient ? ' website' : ' demo website')));

    var body = el('div', 'card__body');
    body.appendChild(el('p', 'card__kicker', isClient ? site.category : site.category + ' · Demo site'));
    body.appendChild(el('h4', 'card__title', site.name));
    if (site.tagline) body.appendChild(el('p', 'card__text', site.tagline));
    if (site.href) {
      var links = el('div', 'card__links');
      links.appendChild(cardLink(isClient ? 'Visit the site' : 'View demo', site.href, site.name));
      body.appendChild(links);
    }
    card.appendChild(body);
    return card;
  }

  function dataCard(project) {
    var card = el('div', 'slide__card');
    card.appendChild(browserFrame(project.thumbnail, 'The ' + project.name + ' data analysis sample'));

    var body = el('div', 'card__body');
    body.appendChild(el('p', 'card__kicker', project.category));
    body.appendChild(el('h4', 'card__title', project.name));
    body.appendChild(el('p', 'card__text', project.summary));
    if (project.source) {
      body.appendChild(el('p', 'source-note' + (project.real ? ' source-note--real' : ''), project.source));
    }

    var links = el('div', 'card__links');
    links.appendChild(cardLink(project.liveLabel || 'View it live', project.href, project.name));
    if (project.caseStudy) {
      links.appendChild(cardLink('Read the case study', project.caseStudy, project.name, 'card__link--secondary'));
    }
    body.appendChild(links);
    card.appendChild(body);
    return card;
  }

  var reduceMotion = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;

  function navButton(label, path) {
    var button = el('button', 'carousel__btn');
    button.type = 'button';
    button.setAttribute('aria-label', label);
    button.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="' + path + '"/></svg>';
    return button;
  }

  /*
   * One project at a time, following the WAI-ARIA carousel pattern: arrows that wrap
   * around, a dot per project, swiping on touch screens and the Left and Right arrow keys.
   * Every slide sits in one scrolling row, so the row is as tall as the tallest project
   * and the page below never jumps. Slides out of view are inert, so keyboard and screen
   * reader users only meet the project on screen.
   */
  function carousel(root, projects, renderCard, noun) {
    var head = root.querySelector('.carousel__head');
    var title = root.querySelector('.carousel__title');
    var count = projects.length;
    if (!head || !title || !count) return;

    root.setAttribute('role', 'region');
    root.setAttribute('aria-roledescription', 'carousel');
    root.setAttribute('aria-labelledby', title.id);

    var track = el('div', 'carousel__track');
    track.id = root.id + '-track';
    track.setAttribute('aria-live', 'polite');
    var slides = projects.map(function (project, i) {
      var slide = el('div', 'slide');
      slide.setAttribute('role', 'group');
      slide.setAttribute('aria-roledescription', 'slide');
      slide.setAttribute('aria-label', (i + 1) + ' of ' + count + ': ' + project.name);
      slide.appendChild(renderCard(project));
      var quote = testimonial(project);
      if (quote) slide.appendChild(quote);
      track.appendChild(slide);
      return slide;
    });

    // The rendered slides replace the no-JavaScript list.
    var fallback = root.querySelector('.fallback-list');
    if (fallback) fallback.remove();
    root.appendChild(track);
    if (count < 2) return;

    var prev = navButton('Previous ' + noun, 'M15 6l-6 6 6 6');
    var next = navButton('Next ' + noun, 'M9 6l6 6-6 6');
    var dots = el('div', 'carousel__dots');
    var dotButtons = projects.map(function (project, i) {
      var dot = el('button', 'carousel__dot');
      dot.type = 'button';
      dot.setAttribute('aria-label', 'Show ' + noun + ' ' + (i + 1) + ': ' + project.name);
      dot.addEventListener('click', function () { go(i); });
      dots.appendChild(dot);
      return dot;
    });
    [prev, next].concat(dotButtons).forEach(function (button) {
      button.setAttribute('aria-controls', track.id);
    });
    var nav = el('div', 'carousel__nav');
    nav.appendChild(prev);
    nav.appendChild(dots);
    nav.appendChild(next);
    head.appendChild(nav);

    var index = 0;
    var settle = null;

    function slideWidth() {
      return slides[1].offsetLeft - slides[0].offsetLeft;
    }

    function update() {
      slides.forEach(function (slide, i) { slide.inert = i !== index; });
      dotButtons.forEach(function (dot, i) { dot.setAttribute('aria-current', String(i === index)); });
    }

    function go(i, instant) {
      // Focus inside the slide that is leaving would be lost, so it moves to the new one.
      var focusWasInSlide = track.contains(document.activeElement);
      index = (i + count) % count;
      track.scrollTo({
        left: index * slideWidth(),
        behavior: instant || (reduceMotion && reduceMotion.matches) ? 'auto' : 'smooth'
      });
      update();
      if (focusWasInSlide) {
        var target = slides[index].querySelector('a[href]');
        if (target) target.focus({ preventScroll: true });
      }
    }

    prev.addEventListener('click', function () { go(index - 1); });
    next.addEventListener('click', function () { go(index + 1); });
    root.addEventListener('keydown', function (event) {
      if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
      event.preventDefault();
      go(index + (event.key === 'ArrowLeft' ? -1 : 1));
    });

    // A swipe or trackpad scroll moves the row directly; follow it once it settles.
    track.addEventListener('scroll', function () {
      clearTimeout(settle);
      settle = setTimeout(function () {
        var i = Math.round(track.scrollLeft / slideWidth());
        if (i !== index && i >= 0 && i < count) {
          index = i;
          update();
        }
      }, 90);
    });

    // Keep the current project lined up when the row changes width.
    if (window.ResizeObserver) {
      new ResizeObserver(function () {
        track.scrollTo({ left: index * slideWidth(), behavior: 'auto' });
      }).observe(track);
    }
    update();
  }

  var websites = document.getElementById('websites');
  if (websites && content.websites) carousel(websites, content.websites, websiteCard, 'website');

  var data = document.getElementById('data');
  if (data && content.data) carousel(data, content.data, dataCard, 'data project');

  var contact = content.contact || {};
  document.querySelectorAll('[data-contact]').forEach(function (link) {
    var key = link.getAttribute('data-contact');
    var value = contact[key];
    if (!value) return;
    link.href = key === 'email' ? 'mailto:' + value : value;
    openInNewTabIfLeavingPage(link);
    if (key === 'email') {
      var label = link.querySelector('[data-contact-label]');
      if (label) label.textContent = value;
    }
  });

  // "Book by email": the free-mockup questions (hub/js/booking.js) as an email to fill in.
  var booking = window.SOTERAS_BOOKING;
  if (booking && contact.email) {
    document.querySelectorAll('[data-book-email]').forEach(function (link) {
      link.href = booking.bookByEmailHref(contact.email, ad);
      openInNewTabIfLeavingPage(link);
    });
  }
})();
