# Booking Worker

A small [Cloudflare Worker](https://developers.cloudflare.com/workers/) behind the free-mockup form on https://soterasdigital.com/book/.
It takes the form's answers, checks them, and emails them to `hello@soterasdigital.com` as a Markdown brief ready for the mockup.
It keeps no copy of anything it receives.

The site itself stays static on GitHub Pages; only this one endpoint runs on Cloudflare, at `https://forms.soterasdigital.com/book`.
If `booking.endpoint` is ever left empty, the form falls back to opening the visitor's email app with their answers filled in.

## How it works

1. The form (`hub/js/book.js`) sends `POST /book` with the answers, an empty hidden trap field and the time since the page opened.
   The quick form on `/book/` and the short form on the service pages (`hub/js/quick.js`) send the same, plus `kind` (`short`, or `check` for the website check, which also needs the website address) and only the five short questions, plus the referral when the link carried one.
2. The Worker accepts requests only from `https://soterasdigital.com`, and only small JSON bodies.
   The one exception is a detailed request with photos, which arrives as `multipart/form-data`: a `payload` field holding the same JSON, plus files named by slot (`main`, `gallery`, `logo`, `menu`).
   A multipart request needs a `Content-Length` of at most 5 MB plus 256 KB, otherwise it gets a 413.
   Files are sent as files rather than base64 inside JSON so the Worker never decodes them. Its CPU time still grows with the photo bytes, as the measurements below show.
3. Spam checks: a filled-in trap field, or a form sent within 5 seconds of opening the page, gets a normal "sent" answer but no email.
   If spam still gets through, the next step is Cloudflare Turnstile.
4. The answers are checked with the same rules as the form, from the shared question list in `hub/js/booking.js`.
   A `ref` answer (the optional referral question, filled in from `/book/?ref=CODE` or typed) adds `Referred by: CODE` under the received line and ends the subject with ` (referred by CODE)`.
   Two hidden answers, `src` (an ad's campaign code) and `landing` (the page the visitor landed on), are kept only when well formed and add `Ad campaign: CODE (landed on PATH)` under the received line.
   A short request is checked against the short list (`validateShort`), is headed "Short request" with a "Before the mockup" lookup list, and has the subject `Short mockup request: ...` (`Website check request: ...` for a check).
5. Photos are checked by content, not by name or declared type: the first bytes must be a JPEG or PNG, at most 1.5 MB each and 5 MB in all, and at most 1 main photo, 6 gallery photos, 1 logo and 1 menu photo.
   Only the detailed form may send them; a photo problem answers 400 with the slots at fault (`fields`).
   The attachment names come from the slot and the detected type (`main-photo.jpg`, `gallery-1.png`, `logo.png`, `menu-photo.jpg`), never from the visitor's file names.
6. The brief goes out through Cloudflare's [send email binding](https://developers.cloudflare.com/email-routing/email-workers/send-email-workers/), with the visitor's address as Reply-To.
   A request without photos is sent as a raw MIME message; one with photos uses the binding's structured `send()` with `attachments` (up to 25 MiB and 32 attachments).

| File | What it is |
| --- | --- |
| `src/index.js` | Entry point: connects the handler to Cloudflare's email binding. |
| `src/handler.js` | Origin, size, spam and answer checks, and the replies the form reads. |
| `src/message.js` | Builds the brief email: a raw MIME message (plain UTF-8 text, base64 encoded), or the structured message with photo attachments. |
| `test/` | Tests for the question list, the brief, the handler, the photos and the email, using Node's built-in test runner. `multipart.js` builds photo requests; `measure-cpu.js` times a nine-photo request locally and is not part of `npm test`. |
| `wrangler.jsonc` | Cloudflare settings: the subdomain, the allowed site, the addresses and the email binding. |

## Test

```bash
cd worker
npm test
```

The tests need no install.
They also run in the `Site checks` workflow on every pull request.

## Run it locally

With Node.js 24, from `worker/`:

```bash
npm ci
npx wrangler dev --port 8787 --var ALLOWED_ORIGIN:http://localhost:8000
```

Then serve the site from the repository root (`python3 -m http.server 8000`), set `booking.endpoint` in `hub/js/content.js` to `http://localhost:8787/book` (don't commit that), and send the form at http://localhost:8000/book/.
Locally, Wrangler writes each email to a `.eml` file and prints its path instead of sending it.

## Deploy (one-time setup)

This needs the Cloudflare account that manages `soterasdigital.com`.
The domain's own email stays on Zoho: nothing below touches its MX records.

> **Warning:** never enable Email Routing on `soterasdigital.com` itself.
> Enabling it replaces the domain's MX records with Cloudflare's, and the Zoho inbox stops receiving mail.
> The Worker only needs Email Sending on the `forms` subdomain.

1. In the Cloudflare dashboard, open **Compute** > **Email Service** > **Email Sending** and onboard the subdomain `forms.soterasdigital.com`.
   Cloudflare adds that subdomain's sending records, on `cf-bounce.forms.soterasdigital.com` and `_dmarc.forms.soterasdigital.com`.
2. In the same Email Service, add `hello@soterasdigital.com` as a **Destination Address** (it is set at account level) and click the verification link Cloudflare emails there.
3. From `worker/`, run `npm ci`, `npx wrangler login` and `npm run deploy`.
   The deploy creates the Worker and its custom domain, `forms.soterasdigital.com`.
4. Send a test brief and check it arrives in the inbox. A short request (add `"kind":"short"` to the body) shows its "Before the mockup" section:

   ```bash
   curl -i https://forms.soterasdigital.com/book \
     -H 'Origin: https://soterasdigital.com' -H 'Content-Type: application/json' \
     -d '{"website":"","elapsed":60000,"answers":{"biz":"Test","town":"Dundalk","what":"A test.","goal":"Call or message me","feel":["Bold"],"name":"Test","email":"hello@soterasdigital.com"}}'
   ```

5. Set `booking.endpoint` in `hub/js/content.js` to `https://forms.soterasdigital.com/book` and ship that change.

This is done: the Worker is live, Cloudflare accepts `website@forms.soterasdigital.com` as the sender, and the first test brief reached the Zoho inbox, not spam.

## After changing the questions

The Worker bundles `hub/js/booking.js` when it is deployed, so it checks answers against the questions as they were then.
Adding, removing or renaming a question, changing which ones are required, or changing a length limit needs a redeploy: run `npm test`, then `npm run deploy`.
Rewording a label, a hint or an option does not, because the Worker does not match answers against the option lists.

A new request kind or field, such as the short form's `kind`, needs the Worker live before the page that sends it is published, because the old Worker answers it with a 400 and the visitor sees "didn't send".
GitHub Pages publishes at the merge, so deploy first, from the branch that merges next and is up to date with `main`.
The new Worker still accepts the older requests unchanged, so deploying early is safe.

## CPU time and the Workers Paid plan

This Worker runs on Cloudflare's Workers Paid plan, which allows up to 30 seconds of CPU per request. The 5 MB photo cap relies on that: a full nine-photo request measured 19 ms, and the free plan allows only 10 ms. If the account ever returns to the free plan, lower `MAX_PHOTOS_BYTES` to about 2.5 MB.
A request with photos has the most to do, so measure one on the deployed Worker: run `npx wrangler tail --format json` in one terminal, send a detailed request with nine photos (`node test/measure-cpu.js` shows the shape), and read `cpuTime` in the tail's output.
Node's timings on a laptop are only a rough guide, because its form parsing and clock differ from the Workers runtime.
The Worker reads only the first 8 bytes of each photo to check it and hands the rest to the email binding untouched.
Measured on the deployed Worker, CPU time grows with the bytes received, at roughly 3.7 ms per MB once the email is sent: 9 ms for 2.6 MB, and 19 ms for 4.95 MB of photos (5.19 MB body). A request of 10 MB refused after parsing, with no email, took 14 ms; the send is most of the cost. The quick form took 2 to 3 ms.

Deploy this Worker before the pages that send photos are published: the old Worker rejects a multipart request.
