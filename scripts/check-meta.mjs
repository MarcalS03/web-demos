// Checks that every page of the site has a meta description and the Open Graph tags
// that link previews need. Run with `npm run check:meta` (see "Checks" in README.md).
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

// Pages that are not shared or searched for as pages: saved fragments, files that only
// render gallery images, and saved third-party test data. Each needs a reason here.
export const EXEMPT = [
  [/^data-samples\/web-scraping\/tests\/fixtures\//, "saved third-party pages used as test data"],
  [/^wordpress\/tidewell-block-theme\//, "block-theme template fragments, not whole pages"],
  [/^data-samples\/data-cleaning-automation\/report\//, "report the pipeline regenerates on every run, handed over as a file"],
  [/(^|\/)gallery\/compose\.html$/, "renders gallery screenshots, never opened by visitors"],
  [/^fiverr-gallery\//, "renders gallery images, never opened by visitors"],
];

const REQUIRED_OG = ["og:title", "og:description", "og:image", "og:url", "og:type"];

function attr(tag, name) {
  const m = new RegExp(`\\s${name}\\s*=\\s*(?:"([^"]*)"|'([^']*)')`, "i").exec(tag);
  return m ? (m[1] ?? m[2]) : undefined;
}

// Returns the problems found in one page's <head>, as readable sentences.
export function checkHead(html) {
  const head = /<head[\s>][\s\S]*?<\/head>/i.exec(html)?.[0] ?? html;
  const meta = [...head.matchAll(/<meta\b[^>]*>/gi)].map((m) => m[0]);
  const content = (key, value) => {
    const tag = meta.find((t) => attr(t, key)?.toLowerCase() === value);
    return tag ? (attr(tag, "content") ?? "").trim() : undefined;
  };
  const problems = [];
  if (!content("name", "description")) problems.push('no <meta name="description"> with text');
  for (const p of REQUIRED_OG) {
    if (!content("property", p)) problems.push(`no <meta property="${p}"> with a value`);
  }
  const image = content("property", "og:image");
  if (image && !/^https:\/\/soterasdigital\.com\//.test(image)) {
    problems.push("og:image is not an absolute https://soterasdigital.com/ address");
  }
  return problems;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const files = execFileSync("git", ["ls-files", "*.html"], { encoding: "utf8" })
    .split("\n").filter(Boolean);
  let failed = 0;
  let checked = 0;
  for (const f of files) {
    if (EXEMPT.some(([re]) => re.test(f))) continue;
    checked++;
    const problems = checkHead(readFileSync(f, "utf8"));
    for (const p of problems) console.error(`${f}: ${p}`);
    if (problems.length) failed++;
  }
  console.log(`Checked ${checked} pages, ${failed} with problems.`);
  process.exit(failed ? 1 : 0);
}
