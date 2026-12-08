// Tidewell Plumbing & Heating - demo site behaviour.
// Two small features: the mobile menu and the quote form (validated in the browser, never sent).

(function () {
  "use strict";

  // ---------- Mobile menu ----------
  var toggle = document.querySelector(".nav-toggle");
  var nav = document.getElementById("site-nav");

  function setMenu(open) {
    toggle.setAttribute("aria-expanded", String(open));
    nav.classList.toggle("is-open", open);
  }

  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      setMenu(toggle.getAttribute("aria-expanded") !== "true");
    });

    // Close after choosing a link, and on Escape.
    nav.addEventListener("click", function (event) {
      if (event.target.closest("a")) setMenu(false);
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && toggle.getAttribute("aria-expanded") === "true") {
        setMenu(false);
        toggle.focus();
      }
    });
  }

  // ---------- Quote form ----------
  var form = document.getElementById("quote-form");
  var success = document.getElementById("quote-success");
  if (!form || !success) return;

  var rules = {
    name: function (value) {
      return value.length >= 2 ? "" : "Please tell us your name.";
    },
    phone: function (value) {
      var digits = value.replace(/\D/g, "");
      if (!value) return "Please add a phone number so we can call you back.";
      if (!/^[+\d\s()-]+$/.test(value) || digits.length < 7 || digits.length > 15) {
        return "That doesn't look like a phone number. Try something like 087 123 4567.";
      }
      return "";
    },
    email: function (value) {
      if (!value) return "";
      return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value) ? "" : "Please check your email address, or leave it blank.";
    },
    town: function (value) {
      return value ? "" : "Please choose your area.";
    },
    service: function (value) {
      return value ? "" : "Please choose the closest service.";
    },
    details: function (value) {
      return value.length >= 10 ? "" : "A sentence or two about the job helps us price it.";
    }
  };

  function validateField(name) {
    var field = form.elements[name];
    var message = rules[name](field.value.trim());
    var error = document.getElementById(name + "-error");
    error.textContent = message;
    if (message) {
      field.setAttribute("aria-invalid", "true");
    } else {
      field.removeAttribute("aria-invalid");
    }
    return !message;
  }

  // Re-check a field as the visitor fixes it, but only once it has been flagged.
  Object.keys(rules).forEach(function (name) {
    var field = form.elements[name];
    var events = field.tagName === "SELECT" ? ["change"] : ["input", "blur"];
    events.forEach(function (type) {
      field.addEventListener(type, function () {
        if (field.getAttribute("aria-invalid") === "true" || (type === "blur" && field.value)) {
          validateField(name);
        }
      });
    });
  });

  form.addEventListener("submit", function (event) {
    event.preventDefault();

    var firstInvalid = null;
    Object.keys(rules).forEach(function (name) {
      if (!validateField(name) && !firstInvalid) firstInvalid = form.elements[name];
    });

    if (firstInvalid) {
      firstInvalid.focus();
      return;
    }

    var firstName = form.elements.name.value.trim().split(/\s+/)[0];
    var service = form.elements.service.value.toLowerCase();
    var urgent = form.elements.urgency.value.indexOf("Today") === 0;

    document.getElementById("success-title").textContent = "Thanks, " + firstName + "!";
    document.getElementById("success-message").textContent = urgent
      ? "Your " + service + " request is marked urgent. Our on-call engineer would ring you back within 15 minutes."
      : "Your " + service + " request is in. We'd be in touch within 2 working hours with a fixed price or a time to call out.";

    form.hidden = true;
    success.hidden = false;
    success.focus();
  });

  document.getElementById("quote-reset").addEventListener("click", function () {
    form.reset();
    Object.keys(rules).forEach(function (name) {
      form.elements[name].removeAttribute("aria-invalid");
      document.getElementById(name + "-error").textContent = "";
    });
    success.hidden = true;
    form.hidden = false;
    form.elements.name.focus();
  });
})();
