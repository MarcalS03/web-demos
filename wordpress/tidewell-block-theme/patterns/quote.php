<?php
/**
 * Title: Tidewell free quote
 * Slug: tidewell/quote
 * Description: Quote form with browser-side validation, and a contact card. The form sends nothing.
 * Categories: tidewell
 * Keywords: tidewell
 */
?>
<!-- wp:group {"align":"full","tagName":"section","anchor":"quote","className":"section quote"} -->
<section class="wp-block-group alignfull section quote" id="quote">
<!-- wp:group {"className":"container"} -->
<div class="wp-block-group container">
<!-- wp:group {"className":"quote__inner"} -->
<div class="wp-block-group quote__inner">
<!-- wp:group {"className":"quote__form-wrap"} -->
<div class="wp-block-group quote__form-wrap">
<!-- wp:paragraph {"className":"eyebrow"} -->
<p class="eyebrow">Free quote</p>
<!-- /wp:paragraph -->
<!-- wp:heading -->
<h2 class="wp-block-heading">Tell us about the job</h2>
<!-- /wp:heading -->
<!-- wp:paragraph {"className":"section__intro"} -->
<p class="section__intro">We reply within 2 working hours. For emergencies, ring <a href="tel:+353425550199">042 555 0199</a>.</p>
<!-- /wp:paragraph -->
<!-- wp:html -->
<svg class="sprite" aria-hidden="true" focusable="false"><symbol id="i-arrow" viewBox="0 0 24 24"><path d="M4.5 12h15M13.5 6l6 6-6 6"/></symbol><symbol id="i-check" viewBox="0 0 24 24"><path d="M4.5 12.5l4.8 4.7 10.2-10.4"/></symbol></svg>
<form class="form" id="quote-form" novalidate>
            <div class="form__row">
              <div class="field">
                <label for="name">Your name</label>
                <input id="name" name="name" type="text" autocomplete="name" required aria-describedby="name-error">
                <p class="field__error" id="name-error"></p>
              </div>
              <div class="field">
                <label for="phone">Phone number</label>
                <input id="phone" name="phone" type="tel" autocomplete="tel" inputmode="tel" required aria-describedby="phone-error">
                <p class="field__error" id="phone-error"></p>
              </div>
            </div>
            <div class="form__row">
              <div class="field">
                <label for="email">Email <span class="optional">(optional)</span></label>
                <input id="email" name="email" type="email" autocomplete="email" aria-describedby="email-error">
                <p class="field__error" id="email-error"></p>
              </div>
              <div class="field">
                <label for="town">Town or area</label>
                <select id="town" name="town" required aria-describedby="town-error">
                  <option value="">Choose your area</option>
                  <option>Dundalk</option><option>Blackrock</option><option>Knockbridge</option><option>Jenkinstown</option>
                  <option>Castlebellingham</option><option>Louth village</option><option>Tallanstown</option><option>Carlingford</option>
                  <option>Omeath</option><option>Ardee</option><option>Dunleer</option><option>Annagassan</option><option>Collon</option>
                  <option>Clogherhead</option><option>Termonfeckin</option><option>Drogheda</option><option>Somewhere else in Co. Louth</option>
                </select>
                <p class="field__error" id="town-error"></p>
              </div>
            </div>
            <div class="form__row">
              <div class="field">
                <label for="service">What do you need?</label>
                <select id="service" name="service" required aria-describedby="service-error">
                  <option value="">Choose a service</option>
                  <option>Emergency repair</option><option>Boiler service</option><option>Leak or burst pipe</option>
                  <option>New boiler</option><option>Bathroom or shower</option><option>Radiators or controls</option><option>Something else</option>
                </select>
                <p class="field__error" id="service-error"></p>
              </div>
              <fieldset class="field">
                <legend>How soon do you need us?</legend>
                <div class="choices">
                  <label class="choice"><input type="radio" name="urgency" value="Today - it's an emergency"><span>Today</span></label>
                  <label class="choice"><input type="radio" name="urgency" value="This week" checked><span>This week</span></label>
                  <label class="choice"><input type="radio" name="urgency" value="I'm flexible"><span>Flexible</span></label>
                </div>
              </fieldset>
            </div>
            <div class="field">
              <label for="details">Describe the job</label>
              <textarea id="details" name="details" rows="3" required aria-describedby="details-hint details-error"></textarea>
              <p class="field__hint" id="details-hint">For example: "Kitchen tap dripping, and the back bedroom radiator stays cold."</p>
              <p class="field__error" id="details-error"></p>
            </div>
            <div class="form__submit">
              <button class="btn btn--primary btn--lg" type="submit">Send my quote request<svg class="icon" aria-hidden="true"><use href="#i-arrow"/></svg></button>
              <p class="form__privacy">We only use your details to reply about this job.</p>
            </div>
          </form>

          <div class="form-success" id="quote-success" tabindex="-1" hidden>
            <div class="form-success__icon"><svg aria-hidden="true"><use href="#i-check"/></svg></div>
            <h3 id="success-title">Thanks, we've got it!</h3>
            <p id="success-message">We'll be in touch within 2 working hours with a fixed price.</p>
            <p class="demo-note">Demo site: Tidewell is a fictional business, so this form didn't send anything.</p>
            <button class="btn btn--outline" type="button" id="quote-reset">Send another request</button>
          </div>
<!-- /wp:html -->
</div>
<!-- /wp:group -->
<!-- wp:group {"className":"contact-card"} -->
<div class="wp-block-group contact-card">
<!-- wp:heading {"className":"contact-card__title"} -->
<h2 class="wp-block-heading contact-card__title">Rather talk to someone?</h2>
<!-- /wp:heading -->
<!-- wp:group {"className":"contact-card__phone ic ic-phone"} -->
<div class="wp-block-group contact-card__phone ic ic-phone">
<!-- wp:paragraph {"className":"contact-card__label"} -->
<p class="contact-card__label">Call or text, 24/7 for emergencies</p>
<!-- /wp:paragraph -->
<!-- wp:paragraph {"className":"contact-card__number"} -->
<p class="contact-card__number"><a href="tel:+353425550199">042 555 0199</a></p>
<!-- /wp:paragraph -->
</div>
<!-- /wp:group -->
<!-- wp:list {"className":"contact-card__list"} -->
<ul class="wp-block-list contact-card__list">
<!-- wp:list-item -->
<li><a href="mailto:tidewell@example.com" target="_blank" rel="noreferrer noopener">tidewell@example.com</a></li>
<!-- /wp:list-item -->
<!-- wp:list-item -->
<li>Unit 4, Tidewell Yard, Dundalk, Co. Louth</li>
<!-- /wp:list-item -->
</ul>
<!-- /wp:list -->
<!-- wp:heading {"level":3,"className":"contact-card__sub ic ic-clock"} -->
<h3 class="wp-block-heading contact-card__sub ic ic-clock">Opening hours</h3>
<!-- /wp:heading -->
<!-- wp:group {"className":"hours"} -->
<div class="wp-block-group hours">
<!-- wp:group {"className":"hours__row"} -->
<div class="wp-block-group hours__row">
<!-- wp:paragraph -->
<p>Monday - Friday</p>
<!-- /wp:paragraph -->
<!-- wp:paragraph -->
<p>8:00 - 18:00</p>
<!-- /wp:paragraph -->
</div>
<!-- /wp:group -->
<!-- wp:group {"className":"hours__row"} -->
<div class="wp-block-group hours__row">
<!-- wp:paragraph -->
<p>Saturday</p>
<!-- /wp:paragraph -->
<!-- wp:paragraph -->
<p>9:00 - 14:00</p>
<!-- /wp:paragraph -->
</div>
<!-- /wp:group -->
<!-- wp:group {"className":"hours__row"} -->
<div class="wp-block-group hours__row">
<!-- wp:paragraph -->
<p>Sunday</p>
<!-- /wp:paragraph -->
<!-- wp:paragraph -->
<p>Emergencies only</p>
<!-- /wp:paragraph -->
</div>
<!-- /wp:group -->
</div>
<!-- /wp:group -->
<!-- wp:paragraph {"className":"contact-card__badge ic ic-shield"} -->
<p class="contact-card__badge ic ic-shield">Fully insured · 12-month guarantee</p>
<!-- /wp:paragraph -->
</div>
<!-- /wp:group -->
</div>
<!-- /wp:group -->
</div>
<!-- /wp:group -->
</section>
<!-- /wp:group -->
