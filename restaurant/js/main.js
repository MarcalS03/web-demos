/* Saltmarsh Café & Kitchen - small progressive enhancements, no dependencies.
   Everything on the page works without this file; it adds the mobile menu,
   menu tabs, live opening status, a photo lightbox and booking form validation. */
(function () {
  "use strict";

  document.documentElement.classList.remove("no-js");

  /* ---------- Opening hours (minutes from midnight), 0 = Sunday ---------- */
  var DAY_HOURS = {
    0: [[9 * 60, 16 * 60]],
    1: [[8 * 60, 17 * 60]],
    2: [[8 * 60, 17 * 60]],
    3: [[8 * 60, 17 * 60]],
    4: [[8 * 60, 17 * 60], [18 * 60, 21 * 60 + 30]],
    5: [[8 * 60, 17 * 60], [18 * 60, 21 * 60 + 30]],
    6: [[8 * 60, 17 * 60], [18 * 60, 21 * 60 + 30]]
  };
  var SUPPER_DAYS = [4, 5, 6];

  function fmt(mins) {
    var h = Math.floor(mins / 60);
    var m = mins % 60;
    return h + ":" + (m < 10 ? "0" : "") + m;
  }

  /* ---------- Header: border once scrolled ---------- */
  var header = document.querySelector(".site-header");
  function onScroll() {
    header.classList.toggle("is-scrolled", window.scrollY > 8);
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* ---------- Mobile navigation ---------- */
  var toggle = document.querySelector(".nav-toggle");
  var nav = document.getElementById("site-nav");
  function setNav(open) {
    toggle.setAttribute("aria-expanded", String(open));
    nav.classList.toggle("is-open", open);
  }
  toggle.addEventListener("click", function () {
    setNav(toggle.getAttribute("aria-expanded") !== "true");
  });
  nav.addEventListener("click", function (e) {
    if (e.target.closest("a")) setNav(false);
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && nav.classList.contains("is-open")) {
      setNav(false);
      toggle.focus();
    }
  });

  /* ---------- Menu tabs (WAI-ARIA tabs pattern) ---------- */
  var tablist = document.querySelector("[data-tabs]");
  if (tablist) {
    var tabs = Array.prototype.slice.call(tablist.querySelectorAll('[role="tab"]'));
    var menuSection = document.getElementById("menu");
    menuSection.classList.add("has-tabs");
    tablist.hidden = false;

    var selectTab = function (tab, focus) {
      tabs.forEach(function (t) {
        var selected = t === tab;
        t.setAttribute("aria-selected", String(selected));
        t.tabIndex = selected ? 0 : -1;
        document.getElementById(t.getAttribute("aria-controls")).hidden = !selected;
      });
      if (focus) tab.focus();
    };

    tabs.forEach(function (tab, i) {
      tab.addEventListener("click", function () { selectTab(tab, false); });
      tab.addEventListener("keydown", function (e) {
        var next = null;
        if (e.key === "ArrowRight") next = tabs[(i + 1) % tabs.length];
        else if (e.key === "ArrowLeft") next = tabs[(i - 1 + tabs.length) % tabs.length];
        else if (e.key === "Home") next = tabs[0];
        else if (e.key === "End") next = tabs[tabs.length - 1];
        if (next) {
          e.preventDefault();
          selectTab(next, true);
        }
      });
    });

    // Open the tab that matches the time of day (supper only on supper evenings).
    var now = new Date();
    var mins = now.getHours() * 60 + now.getMinutes();
    var initial = "tab-breakfast";
    if (mins >= 11 * 60 + 30 && mins < 17 * 60) initial = "tab-lunch";
    else if (mins >= 17 * 60 && SUPPER_DAYS.indexOf(now.getDay()) !== -1) initial = "tab-supper";
    var params = new URLSearchParams(window.location.search);
    if (params.get("menu")) initial = "tab-" + params.get("menu");
    selectTab(document.getElementById(initial) || tabs[0], false);
  }

  /* ---------- Live opening status + today's row ---------- */
  (function () {
    var now = new Date();
    var day = now.getDay();
    var mins = now.getHours() * 60 + now.getMinutes();
    var todays = DAY_HOURS[day];
    var statusEl = document.querySelector("[data-open-status]");
    var hoursEl = document.querySelector("[data-open-hours]");
    var row = document.querySelector('.hours tr[data-day="' + day + '"]');
    if (row) row.classList.add("is-today");
    if (!statusEl || !hoursEl) return;

    var current = todays.filter(function (r) { return mins >= r[0] && mins < r[1]; })[0];
    var nextToday = todays.filter(function (r) { return mins < r[0]; })[0];
    var todayText = todays.map(function (r) { return fmt(r[0]) + " - " + fmt(r[1]); }).join(" · ");

    if (current) {
      statusEl.textContent = "Open now";
      hoursEl.textContent = "Today " + todayText;
    } else if (nextToday) {
      statusEl.textContent = "Opens at " + fmt(nextToday[0]);
      hoursEl.textContent = "Today " + todayText;
      statusEl.closest("dt").classList.add("is-closed");
    } else {
      var tomorrow = DAY_HOURS[(day + 1) % 7][0];
      statusEl.textContent = "Closed now";
      hoursEl.textContent = "Opens tomorrow at " + fmt(tomorrow[0]);
      statusEl.closest("dt").classList.add("is-closed");
    }
  })();

  /* ---------- Gallery lightbox ---------- */
  var dialog = document.getElementById("lightbox");
  var items = Array.prototype.slice.call(document.querySelectorAll(".g-item"));
  if (dialog && typeof dialog.showModal === "function" && items.length) {
    // The full-size image is created here rather than in the HTML so it
    // is only downloaded once someone actually opens the viewer.
    var lbImg = document.createElement("img");
    var lbCap = dialog.querySelector("figcaption");
    lbCap.parentNode.insertBefore(lbImg, lbCap);
    var index = 0;
    var lastTrigger = null;

    var show = function (i) {
      index = (i + items.length) % items.length;
      var item = items[index];
      var thumb = item.querySelector("img");
      lbImg.src = item.getAttribute("data-full");
      lbImg.alt = thumb.alt;
      lbCap.textContent = item.getAttribute("data-caption") + " (" + (index + 1) + " of " + items.length + ")";
    };

    items.forEach(function (item, i) {
      item.addEventListener("click", function () {
        lastTrigger = item;
        show(i);
        dialog.showModal();
      });
    });

    dialog.addEventListener("click", function (e) {
      var action = e.target.closest("[data-lb]");
      if (action) {
        var a = action.getAttribute("data-lb");
        if (a === "close") dialog.close();
        else show(index + (a === "next" ? 1 : -1));
      } else if (e.target === dialog) {
        dialog.close(); // click on the backdrop
      }
    });
    dialog.addEventListener("keydown", function (e) {
      if (e.key === "ArrowRight") show(index + 1);
      else if (e.key === "ArrowLeft") show(index - 1);
    });
    dialog.addEventListener("close", function () {
      if (lastTrigger) lastTrigger.focus();
    });
  }

  /* ---------- Booking form ---------- */
  var form = document.getElementById("booking-form");
  var success = document.getElementById("booking-success");
  if (!form || !success) return;

  var BOOKING_DAYS = 60;
  function isoDate(d) {
    var m = d.getMonth() + 1;
    var day = d.getDate();
    return d.getFullYear() + "-" + (m < 10 ? "0" : "") + m + "-" + (day < 10 ? "0" : "") + day;
  }
  var today = new Date();
  var maxDate = new Date(today.getFullYear(), today.getMonth(), today.getDate() + BOOKING_DAYS);

  // Swap the native date input for a friendly list of the next 60 days
  // ("Today", "Tomorrow", "Thu 10 Dec"). It reads the same in every browser locale, and
  // the native input stays as the no-JavaScript fallback.
  (function () {
    var input = form.elements.date;
    var select = document.createElement("select");
    ["id", "name", "aria-describedby"].forEach(function (attr) {
      if (input.hasAttribute(attr)) select.setAttribute(attr, input.getAttribute(attr));
    });
    // Script validation handles "required"; aria-required avoids an "invalid" state before any input.
    select.setAttribute("aria-required", "true");
    var DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
    var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    select.add(new Option("Pick a date", ""));
    for (var i = 0; i <= BOOKING_DAYS; i++) {
      var d = new Date(today.getFullYear(), today.getMonth(), today.getDate() + i);
      var label = i === 0 ? "Today" : i === 1 ? "Tomorrow" : DAYS[d.getDay()] + " " + d.getDate() + " " + MONTHS[d.getMonth()];
      select.add(new Option(label, isoDate(d)));
    }
    input.replaceWith(select);
  })();

  function setError(input, message) {
    var errorEl = form.querySelector('[data-error-for="' + input.id + '"]');
    if (message) {
      input.setAttribute("aria-invalid", "true");
      errorEl.textContent = message;
    } else {
      input.removeAttribute("aria-invalid");
      errorEl.textContent = "";
    }
  }

  function parseDate(value) {
    var parts = value.split("-");
    return new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
  }

  function validate() {
    var f = form.elements;
    var errors = [];
    var name = f.name.value.trim();
    var email = f.email.value.trim();
    var phone = f.phone.value.trim();

    var check = function (input, message) {
      setError(input, message);
      if (message) errors.push(input);
    };

    check(f.name, name.length < 2 ? "Please tell us your name." : "");

    if (!email) check(f.email, "Please enter your email so we can confirm the booking.");
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) check(f.email, "That email doesn't look quite right. Check for a typo?");
    else check(f.email, "");

    var digits = phone.replace(/\D/g, "");
    if (phone && (!/^[+\d\s()-]+$/.test(phone) || digits.length < 7 || digits.length > 15)) {
      check(f.phone, "Please enter a valid phone number, or leave it blank.");
    } else check(f.phone, "");

    var dateMsg = "";
    var timeMsg = "";
    var chosen = null;
    if (!f.date.value) dateMsg = "Please pick a date.";
    else {
      chosen = parseDate(f.date.value);
      var startOfToday = new Date(today.getFullYear(), today.getMonth(), today.getDate());
      if (chosen < startOfToday) dateMsg = "That date has already passed.";
      else if (chosen > maxDate) dateMsg = "We take bookings up to " + BOOKING_DAYS + " days ahead.";
    }

    if (!f.time.value) timeMsg = "Please choose a time.";
    else if (chosen && !dateMsg) {
      var t = f.time.value.split(":");
      var mins = Number(t[0]) * 60 + Number(t[1]);
      var weekday = chosen.getDay();
      var isToday = chosen.toDateString() === new Date().toDateString();
      var nowMins = new Date().getHours() * 60 + new Date().getMinutes();
      if (mins >= 18 * 60 && SUPPER_DAYS.indexOf(weekday) === -1) {
        timeMsg = "Supper runs Thursday to Saturday. Pick an earlier time or another day.";
      } else if (weekday === 0 && mins < 9 * 60) {
        timeMsg = "On Sundays we open at 9:00.";
      } else if (weekday === 0 && mins > 15 * 60) {
        timeMsg = "On Sundays our last booking is 15:00.";
      } else if (isToday && mins <= nowMins) {
        timeMsg = "That time has already passed today.";
      }
    }
    check(f.date, dateMsg);
    check(f.time, timeMsg);

    return errors;
  }

  // Clear an error as soon as the field is corrected.
  form.addEventListener("input", function (e) {
    if (e.target.getAttribute("aria-invalid") === "true") setError(e.target, "");
  });
  form.addEventListener("change", function (e) {
    if (e.target.getAttribute("aria-invalid") === "true") setError(e.target, "");
  });

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var errors = validate();
    if (errors.length) {
      errors[0].focus();
      return;
    }
    var f = form.elements;
    var first = f.name.value.trim().split(/\s+/)[0];
    var guests = Number(f.guests.value);
    var d = parseDate(f.date.value);
    var when = d.toLocaleDateString("en-IE", { weekday: "long" }) + " " + d.getDate() + " " +
      d.toLocaleDateString("en-IE", { month: "long" });
    success.querySelector("[data-success-title]").textContent = "Thanks, " + first + "! Your table is requested.";
    success.querySelector("[data-success-detail]").textContent =
      "A table for " + guests + (guests === 1 ? " guest" : " guests") + " on " + when + " at " + f.time.value +
      ". We'd normally confirm by email to " + f.email.value.trim() + " within the hour.";
    form.hidden = true;
    success.hidden = false;
    success.focus();
  });

  success.querySelector("[data-book-again]").addEventListener("click", function () {
    form.reset();
    success.hidden = true;
    form.hidden = false;
    form.elements.name.focus();
  });
})();
