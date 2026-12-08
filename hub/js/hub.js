/*
 * Renders the hub's demo and sample cards from hub/js/content.js and wires the contact links.
 * Content lives in content.js; this file only turns it into markup.
 */
(function () {
  'use strict';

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

  function renderDemo(demo, index) {
    var card = el('article', 'card demo-card');
    card.dataset.variant = String(index % 3);

    var frame = el('div', 'browser');
    var bar = el('div', 'browser__bar');
    bar.setAttribute('aria-hidden', 'true');
    bar.appendChild(el('i'));
    bar.appendChild(el('i'));
    bar.appendChild(el('i'));
    frame.appendChild(bar);

    if (demo.thumbnail) {
      var img = el('img', 'thumb');
      img.src = demo.thumbnail;
      img.alt = 'Home page of the ' + (demo.name || demo.category) + ' demo website';
      img.width = 1280;
      img.height = 800;
      img.loading = 'lazy';
      img.decoding = 'async';
      frame.appendChild(img);
    } else {
      frame.appendChild(placeholderThumb('Screenshot coming soon'));
    }
    card.appendChild(frame);

    var body = el('div', 'card__body');
    var title = demo.name || demo.category;
    body.appendChild(el('p', 'card__kicker', demo.name ? demo.category : 'Demo website'));
    body.appendChild(el('h3', 'card__title', title));
    body.appendChild(el('p', 'card__text' + (demo.tagline ? '' : ' card__text--pending'),
      demo.tagline || 'Business name and tagline coming soon.'));

    if (demo.highlights && demo.highlights.length) {
      var tags = el('ul', 'tags');
      tags.setAttribute('aria-label', 'Includes');
      demo.highlights.forEach(function (item) { tags.appendChild(el('li', 'tag', item)); });
      body.appendChild(tags);
    }

    var link = el('a', 'card__link', 'View demo');
    link.href = demo.href;
    link.appendChild(el('span', 'sr-only', ': ' + title));
    link.appendChild(el('span', 'arrow', '→')).setAttribute('aria-hidden', 'true');
    body.appendChild(link);

    card.appendChild(body);
    return card;
  }

  function renderSample(sample, index) {
    var ready = !sample.placeholder && sample.title && sample.href;
    var card = el('article', 'card sample-card' + (ready ? '' : ' sample-card--soon'));

    var icon = el('div', 'sample-card__icon');
    icon.setAttribute('aria-hidden', 'true');
    icon.innerHTML = '<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/></svg>';
    card.appendChild(icon);

    var body = el('div', 'card__body');
    body.appendChild(el('p', 'card__kicker', 'Data analysis sample ' + (index + 1)));
    if (ready) {
      body.appendChild(el('h3', 'card__title', sample.title));
      if (sample.summary) body.appendChild(el('p', 'card__text', sample.summary));
      if (sample.tools && sample.tools.length) {
        var tags = el('ul', 'tags');
        tags.setAttribute('aria-label', 'Tools used');
        sample.tools.forEach(function (tool) { tags.appendChild(el('li', 'tag', tool)); });
        body.appendChild(tags);
      }
      var link = el('a', 'card__link', 'Read the analysis');
      link.href = sample.href;
      link.appendChild(el('span', 'arrow', '→')).setAttribute('aria-hidden', 'true');
      body.appendChild(link);
    } else {
      body.appendChild(el('h3', 'card__title', 'Coming soon'));
      body.appendChild(el('p', 'card__text',
        'A worked example from raw data to clear findings, with the dataset, the code and a short written summary.'));
      body.appendChild(el('span', 'status-pill', 'In progress'));
    }
    card.appendChild(body);
    return card;
  }

  var demoGrid = document.getElementById('demo-grid');
  if (demoGrid && content.demos) {
    demoGrid.replaceChildren.apply(demoGrid, content.demos.map(renderDemo));
  }

  var sampleGrid = document.getElementById('sample-grid');
  if (sampleGrid && content.samples) {
    sampleGrid.replaceChildren.apply(sampleGrid, content.samples.map(renderSample));
  }

  var contact = content.contact || {};
  document.querySelectorAll('[data-contact]').forEach(function (link) {
    var key = link.getAttribute('data-contact');
    var value = contact[key];
    if (!value) return;
    link.href = key === 'email' ? 'mailto:' + value : value;
    if (key === 'email') {
      var label = link.querySelector('[data-contact-label]');
      if (label) label.textContent = value;
    }
  });
})();
