// html-validate settings for the site checks (see "Checks" in README.md).
// Run with `npm run check:html`; files to skip are listed in .htmlvalidateignore.
export default {
  // "standard" checks the markup against the HTML standard;
  // "document" adds whole-page checks such as a doctype, a <title> and heading order.
  extends: ["html-validate:standard", "html-validate:document"],
  rules: {
    // Subresource integrity only protects files fetched from another origin.
    // Every script and stylesheet here is served from this site, so only require it
    // on cross-origin (crossorigin) resources rather than on every <script> and <link>.
    "require-sri": ["error", { target: "crossorigin" }],
  },
};
