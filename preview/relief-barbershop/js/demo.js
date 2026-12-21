// Referral demo for the Relief Barbershop mockup. Browser-only: no network, no email, no money.
// Codes are built so the till can read them without a server:
//   referrer code  JAKE-4F7K        (name letters + 4 random characters)
//   friend code    JAKE-4F7K-X9     (referrer code + 2 random characters)
//   reward code    JAKE-4F7K-R1     (referrer code + R + a number)
// The random alphabet has no R, so a friend code can never be mistaken for a reward code.
(function () {
  'use strict';

  var KEY = 'relief-referral-demo-v1';
  var ALPHABET = 'ABCDEFGHJKLMNPQSTUVWXYZ23456789';
  var AMOUNT = '€5'; // sample amount: his current site states none
  var FRIEND_RE = /^([A-Z]{1,4})-([A-Z0-9]{4})-([A-Z0-9]{2})$/;
  var REWARD_RE = /^([A-Z]{1,4})-([A-Z0-9]{4})-R(\d{1,3})$/;

  // ---- storage (falls back to memory when the browser blocks localStorage) ----
  var memory = null;
  function load() {
    var raw = null;
    try { raw = window.localStorage.getItem(KEY); } catch (e) { return memory || (memory = empty()); }
    if (!raw) return empty();
    try {
      var data = JSON.parse(raw);
      return data && typeof data === 'object' ? Object.assign(empty(), data) : empty();
    } catch (e) { return empty(); }
  }
  function empty() { return { referrers: {}, friends: {}, logged: {}, rewards: [] }; }
  function save(data) {
    try { window.localStorage.setItem(KEY, JSON.stringify(data)); } catch (e) { memory = data; }
  }

  // ---- helpers ----
  function $(id) { return document.getElementById(id); }
  function randomChars(n) {
    var out = '';
    var bytes = new Uint8Array(n);
    window.crypto.getRandomValues(bytes);
    for (var i = 0; i < n; i++) out += ALPHABET.charAt(bytes[i] % ALPHABET.length);
    return out;
  }
  function cleanName(value) {
    // Letters only, so a name can never carry markup into a page or a code.
    var base = String(value || '').normalize('NFD').replace(/[̀-ͯ]/g, '');
    return base.replace(/[^A-Za-z]/g, '').slice(0, 20);
  }
  function titleCase(letters) {
    return letters ? letters.charAt(0).toUpperCase() + letters.slice(1).toLowerCase() : '';
  }
  function validEmail(value) { return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(value); }
  function normaliseCode(value) {
    return String(value || '').toUpperCase().trim().replace(/[\s_–—]+/g, '-');
  }
  function param(name) { return new URLSearchParams(window.location.search).get(name); }
  function setMsg(el, text, kind) {
    el.textContent = text;
    el.className = 'msg' + (kind ? ' msg--' + kind : '');
  }
  function newTabLink(el) { el.target = '_blank'; el.rel = 'noopener noreferrer'; }
  function pageUrl(folder) {
    // Built from the current address so a scanned QR code opens the same site the visitor is on.
    return new URL('../' + folder + '/', window.location.href);
  }
  function referrerName(code, data) {
    var known = data.referrers[code];
    if (known && known.name) return known.name;
    return titleCase(code.split('-')[0]);
  }

  // ---- Get your link ----
  function initRefer() {
    var form = $('make-form');
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      var name = cleanName($('name').value);
      var email = $('email').value.trim();
      var msg = $('make-msg');
      if (!name) { setMsg(msg, 'Add your first name, letters only.', 'err'); $('name').focus(); return; }
      if (!validEmail(email)) { setMsg(msg, 'Add a valid email, like jake@example.com.', 'err'); $('email').focus(); return; }
      var code = name.slice(0, 4).toUpperCase() + '-' + randomChars(4);
      var data = load();
      data.referrers[code] = { name: titleCase(name), email: email };
      save(data);

      var url = pageUrl('friend');
      url.searchParams.set('r', code);
      url.searchParams.set('n', titleCase(name));
      var qr = window.qrcode(0, 'M');
      qr.addData(url.href);
      qr.make();
      $('qr').innerHTML = qr.createSvgTag({ cellSize: 6, margin: 0, scalable: true });
      $('link-text').textContent = url.href;
      var open = $('friend-view');
      open.href = url.href;
      newTabLink(open);
      $('result').hidden = false;
      setMsg(msg, 'Your link is ready below.', 'ok');
      $('copy-msg').textContent = '';
      $('copy').onclick = function () {
        var done = function () { setMsg($('copy-msg'), 'Link copied.', 'ok'); };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(url.href).then(done, function () { setMsg($('copy-msg'), 'Copy blocked here. Select the link above instead.', 'err'); });
        } else {
          setMsg($('copy-msg'), 'Copy is not available here. Select the link above instead.', 'err');
        }
      };
    });
  }

  // ---- Friend landing ----
  function initFriend() {
    var ref = normaliseCode(param('r'));
    var valid = /^[A-Z]{1,4}-[A-Z0-9]{4}$/.test(ref);
    var name = cleanName(param('n')) || (valid ? titleCase(ref.split('-')[0]) : 'Jake');
    $('friend-name').textContent = titleCase(name);
    var refCode = valid ? ref : 'JAKE-4F7K';
    $('friend-form').addEventListener('submit', function (event) {
      event.preventDefault();
      var email = $('email').value.trim();
      var msg = $('friend-msg');
      if (!validEmail(email)) { setMsg(msg, 'Add a valid email, like sam@example.com.', 'err'); $('email').focus(); return; }
      var code = refCode + '-' + randomChars(2);
      var data = load();
      data.friends[code] = { email: email, ref: refCode };
      save(data);
      $('friend-code').textContent = code;
      var link = $('friend-email-link');
      var target = pageUrl('emails');
      target.searchParams.set('n', titleCase(name));
      target.searchParams.set('f', code);
      link.href = target.href;
      newTabLink(link);
      $('friend-result').hidden = false;
      setMsg(msg, 'Your code is ready below.', 'ok');
    });
  }

  // ---- Till ----
  function renderOwed() {
    var data = load();
    var list = $('owed');
    list.textContent = '';
    var owed = data.rewards.filter(function (r) { return !r.used; });
    $('owed-empty').hidden = owed.length > 0;
    owed.forEach(function (reward) {
      var li = document.createElement('li');
      var who = document.createElement('span');
      who.className = 'who';
      who.textContent = reward.name + ': ' + AMOUNT + ' off';
      var meta = document.createElement('span');
      meta.className = 'meta';
      meta.textContent = 'Reward ' + reward.code;
      who.appendChild(meta);
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'btn btn--sm';
      button.textContent = 'Use reward';
      button.addEventListener('click', function () { useReward(reward.code, reward.name); });
      li.appendChild(who);
      li.appendChild(button);
      list.appendChild(li);
    });
  }
  function useReward(code, name) {
    var data = load();
    var reward = data.rewards.filter(function (r) { return r.code === code; })[0];
    // Only this till issues reward codes, so an unknown one is a typo or a made-up code.
    if (!reward) { setMsg($('till-msg'), 'No reward with the code ' + code + ' on this till.', 'err'); return; }
    if (reward.used) { setMsg($('till-msg'), name + "'s reward " + code + ' was already used.', 'err'); return; }
    reward.used = true;
    save(data);
    renderOwed();
    setMsg($('till-msg'), 'Reward used: take ' + AMOUNT + ' off ' + name + "'s cut.", 'ok');
  }
  function logFriend(code, match) {
    var data = load();
    var msg = $('till-msg');
    if (data.logged[code]) { setMsg(msg, 'Code ' + code + ' was already logged. No second reward.', 'err'); return; }
    var refCode = match[1] + '-' + match[2];
    var name = referrerName(refCode, data);
    var count = data.rewards.filter(function (r) { return r.ref === refCode; }).length + 1;
    var rewardCode = refCode + '-R' + count;
    data.logged[code] = true;
    data.rewards.push({ code: rewardCode, ref: refCode, name: name, used: false });
    save(data);
    renderOwed();
    var owed = data.rewards.filter(function (r) { return r.ref === refCode && !r.used; }).length;
    setMsg(msg, 'Logged. Take ' + AMOUNT + ' off the friend’s first cut. ' + name + ' now has ' + owed + (owed === 1 ? ' reward' : ' rewards') + ' owed (latest ' + rewardCode + ').', 'ok');
  }
  function initTill() {
    renderOwed();
    $('till-form').addEventListener('submit', function (event) {
      event.preventDefault();
      var msg = $('till-msg');
      var code = normaliseCode($('till-code').value);
      if (!code) { setMsg(msg, 'Type a code first.', 'err'); return; }
      var reward = REWARD_RE.exec(code);
      if (reward) { useReward(code, referrerName(reward[1] + '-' + reward[2], load())); return; }
      var friend = FRIEND_RE.exec(code);
      if (friend) { logFriend(code, friend); return; }
      setMsg(msg, 'That code does not look right. Codes look like JAKE-4F7K-X9.', 'err');
    });
    $('till-sample').addEventListener('click', function () {
      $('till-code').value = 'JAKE-4F7K-X9';
      $('till-code').focus();
    });
    $('reset').addEventListener('click', function () {
      save(empty());
      renderOwed();
      setMsg($('till-msg'), 'Demo data cleared.', '');
    });
  }

  // ---- Sample emails ----
  function initEmails() {
    var name = cleanName(param('n')) || 'Jake';
    var friendCode = normaliseCode(param('f'));
    var match = FRIEND_RE.exec(friendCode);
    var refCode = match ? match[1] + '-' + match[2] : 'JAKE-4F7K';
    if (!match) friendCode = 'JAKE-4F7K-X9';
    $('e-name-1').textContent = titleCase(name);
    $('e-name-2').textContent = titleCase(name);
    $('e1').textContent = titleCase(name) + ' sent you ' + AMOUNT + ' off at Relief';
    $('e-friend-code').textContent = friendCode;
    $('e-reward-code').textContent = refCode + '-R1';
  }

  var page = document.body.getAttribute('data-page');
  var starts = { refer: initRefer, friend: initFriend, till: initTill, emails: initEmails };
  if (starts[page]) starts[page]();
})();
