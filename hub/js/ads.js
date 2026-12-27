/*
 * Google Ads measurement, off unless hub/js/content.js sets ads.id. Loaded on the homepage, the four
 * service pages and /book/ (not the demos).
 *
 * With ads.id set it shows a Reject / Accept bar until the visitor chooses, keeps the choice in
 * localStorage and puts a "Cookie settings" button in the footer to change it. Google's gtag.js is
 * fetched only after Accept: basic consent mode v2, so a visitor who has not accepted causes no
 * request to Google at all. Consent starts denied for all four types; Accept grants only ad_storage
 * and ad_user_data. ad_personalization stays denied, and there is no Google Analytics.
 *
 * window.SOTERAS_ADS.conversion() is called by quick.js and book.js after a confirmed send;
 * an email-link click counts as the optional email conversion, once per page view.
 */
(function () {
  'use strict';

  var ads = (window.HUB_CONTENT && window.HUB_CONTENT.ads) || {};
  var tagId = (ads.id || '').trim();
  var script = document.currentScript;
  var KEY = 'soteras-ads-consent';

  window.SOTERAS_ADS = { conversion: function () {}, emailEnquiry: function () {} };
  if (!tagId) return;

  window.dataLayer = window.dataLayer || [];
  // Google's tag reads the arguments object itself, so a rest-parameter version would not work.
  function gtag() { window.dataLayer.push(arguments); }
  gtag('consent', 'default', {
    ad_storage: 'denied',
    ad_user_data: 'denied',
    ad_personalization: 'denied',
    analytics_storage: 'denied'
  });

  var loaded = false;
  var granted = false;

  function stored() {
    try { return window.localStorage.getItem(KEY); } catch (e) { return null; }
  }

  function store(value) {
    try { window.localStorage.setItem(KEY, value); } catch (e) { /* private mode: asked again next visit */ }
  }

  function loadTag() {
    if (loaded) return;
    loaded = true;
    var tag = document.createElement('script');
    tag.async = true;
    tag.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(tagId);
    document.head.appendChild(tag);
    gtag('js', new Date());
    gtag('config', tagId);
  }

  // Reject removes everything the tag keeps: the _gcl_ cookies (_gcl_au, _gcl_aw and others such as _gcl_gs)
  // and the _gcl_ls local storage item. The cookies live on this site's domain.
  function clearCookies() {
    var host = window.location.hostname;
    var domains = [host];
    if (host.split('.').length > 2) domains.push(host.split('.').slice(-2).join('.'));
    document.cookie.split(';').forEach(function (pair) {
      var name = pair.split('=')[0].trim();
      if (name.indexOf('_gcl_') !== 0) return;
      domains.forEach(function (domain) {
        document.cookie = name + '=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/; domain=' + domain;
      });
      document.cookie = name + '=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/';
    });
    try {
      Object.keys(window.localStorage).forEach(function (key) {
        if (key.indexOf('_gcl_') === 0) window.localStorage.removeItem(key);
      });
    } catch (e) { /* storage unavailable: nothing was kept there */ }
  }

  function apply(choice) {
    if (choice === 'granted') {
      granted = true;
      gtag('consent', 'update', { ad_storage: 'granted', ad_user_data: 'granted' });
      loadTag();
    } else {
      granted = false;
      gtag('consent', 'update', { ad_storage: 'denied', ad_user_data: 'denied' });
      clearCookies();
    }
  }

  var bar = null;

  function closeBar() {
    if (bar) bar.remove();
    bar = null;
    document.body.classList.remove('has-cookiebar');
  }

  function choose(choice) {
    store(choice);
    apply(choice);
    closeBar();
  }

  function openBar() {
    if (bar) return;
    var privacy = script && script.src ? new URL('../../privacy.html', script.src).href : '/privacy.html';
    bar = document.createElement('div');
    bar.className = 'cookiebar';
    bar.setAttribute('role', 'region');
    bar.setAttribute('aria-label', 'Cookie choice');

    var text = document.createElement('p');
    text.appendChild(document.createTextNode('Allow a Google Ads cookie so I can see which ads work? '));
    var link = document.createElement('a');
    link.href = privacy;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = 'Privacy';
    text.appendChild(link);

    var buttons = document.createElement('div');
    buttons.className = 'cookiebar__buttons';
    [['denied', 'Reject'], ['granted', 'Accept']].forEach(function (pair) {
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'btn btn--light btn--sm';
      button.textContent = pair[1];
      button.addEventListener('click', function () { choose(pair[0]); });
      buttons.appendChild(button);
    });

    bar.appendChild(text);
    bar.appendChild(buttons);
    document.body.appendChild(bar);
    document.body.classList.add('has-cookiebar');
  }

  // The value goes with the event, so it overrides the Ads action's own default: ads.value in content.js is the one place to change it.
  function fire(label, value) {
    if (!granted || !loaded || !label) return;
    var event = { send_to: tagId + '/' + label };
    if (value) {
      event.value = value;
      event.currency = 'EUR';
    }
    gtag('event', 'conversion', event);
  }

  var emailSent = false;
  window.SOTERAS_ADS.conversion = function () { fire((ads.conversion || '').trim(), Number(ads.value) || 0); };
  window.SOTERAS_ADS.emailEnquiry = function () {
    if (emailSent) return;
    emailSent = true;
    fire((ads.emailConversion || '').trim());
  };

  document.addEventListener('click', function (event) {
    var link = event.target.closest && event.target.closest('a[href^="mailto:"]');
    if (link) window.SOTERAS_ADS.emailEnquiry();
  });

  // Same-site links open in new tabs, so the visitor's choice often comes from another tab than the one the ad landed on.
  window.addEventListener('storage', function (event) {
    if (event.key !== KEY || (event.newValue !== 'granted' && event.newValue !== 'denied')) return;
    apply(event.newValue);
    closeBar();
  });

  function init() {
    var settings = document.querySelector('[data-cookie-settings]');
    if (settings) {
      settings.hidden = false;
      settings.querySelector('button').addEventListener('click', openBar);
    }
    var choice = stored();
    if (choice === 'granted' || choice === 'denied') apply(choice);
    else openBar();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
