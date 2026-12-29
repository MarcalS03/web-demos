import { test } from "node:test";
import assert from "node:assert/strict";
import { checkHead } from "./check-meta.mjs";

const full = `<!doctype html><html><head><title>T</title>
<meta name="description" content="A page about plumbing.">
<meta property="og:type" content="website">
<meta property="og:title" content="T">
<meta property="og:description" content="A page about plumbing.">
<meta property="og:url" content="https://soterasdigital.com/trades/">
<meta property="og:image" content="https://soterasdigital.com/hub/img/trades.webp">
</head><body></body></html>`;

// WED-30: pages shipped without a description or share tags; the check must name each gap.
test("a head with a description and all five Open Graph tags passes", () => {
  assert.deepEqual(checkHead(full), []);
});

test("a head with only a title fails on the description and all five tags", () => {
  assert.equal(checkHead("<html><head><title>T</title></head></html>").length, 6);
});

test("an empty description counts as missing", () => {
  const out = checkHead(full.replace("A page about plumbing.\">\n<meta property=\"og:type", "\">\n<meta property=\"og:type"));
  assert.deepEqual(out, ['no <meta name="description"> with text']);
});

test("a relative og:image fails because crawlers need an absolute address", () => {
  const out = checkHead(full.replace("https://soterasdigital.com/hub/img/trades.webp", "hub/img/trades.webp"));
  assert.deepEqual(out, ["og:image is not an absolute https://soterasdigital.com/ address"]);
});

test("tags in the body do not count", () => {
  const out = checkHead(full.replace("</head>", "</head>").replace('<meta property="og:url" content="https://soterasdigital.com/trades/">', "") .replace("<body>", '<body><meta property="og:url" content="https://soterasdigital.com/trades/">'));
  assert.deepEqual(out, ['no <meta property="og:url"> with a value']);
});
