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

  // A screenshot in a small browser frame, shared by the demo and sample cards.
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

  function tagList(items, label) {
    var tags = el('ul', 'tags');
    tags.setAttribute('aria-label', label);
    items.forEach(function (item) { tags.appendChild(el('li', 'tag', item)); });
    return tags;
  }

  function cardLink(text, href, title, className) {
    var link = el('a', 'card__link' + (className ? ' ' + className : ''), text);
    link.href = href;
    link.appendChild(el('span', 'sr-only', ': ' + title));
    link.appendChild(el('span', 'arrow', '→')).setAttribute('aria-hidden', 'true');
    return link;
  }

  function renderDemo(demo, index) {
    var card = el('article', 'card demo-card');
    card.dataset.variant = String(index % 3);
    card.appendChild(browserFrame(demo.thumbnail,
      'Home page of the ' + (demo.name || demo.category) + ' demo website'));

    var body = el('div', 'card__body');
    var title = demo.name || demo.category;
    body.appendChild(el('p', 'card__kicker', demo.name ? demo.category : 'Demo website'));
    body.appendChild(el('h3', 'card__title', title));
    body.appendChild(el('p', 'card__text' + (demo.tagline ? '' : ' card__text--pending'),
      demo.tagline || 'Business name and tagline coming soon.'));
    if (demo.highlights && demo.highlights.length) body.appendChild(tagList(demo.highlights, 'Includes'));
    body.appendChild(cardLink('View demo', demo.href, title));

    card.appendChild(body);
    return card;
  }

  function renderSample(sample, index) {
    var card = el('article', 'card demo-card sample-card');
    card.dataset.variant = String(index % 3);
    card.appendChild(browserFrame(sample.thumbnail, 'The ' + sample.name + ' data analysis sample'));

    var body = el('div', 'card__body');
    body.appendChild(el('p', 'card__kicker', sample.category));
    body.appendChild(el('h3', 'card__title', sample.name));
    body.appendChild(el('p', 'card__text', sample.summary));
    if (sample.source) {
      body.appendChild(el('p', 'source-note' + (sample.real ? ' source-note--real' : ''), sample.source));
    }
    if (sample.tools && sample.tools.length) body.appendChild(tagList(sample.tools, 'Tools used'));

    var links = el('div', 'card__links');
    links.appendChild(cardLink(sample.liveLabel || 'View it live', sample.href, sample.name));
    if (sample.caseStudy) {
      links.appendChild(cardLink('Read the case study', sample.caseStudy, sample.name, 'card__link--secondary'));
    }
    body.appendChild(links);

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
