/*
 * Soteras Digital site content - the one file to edit when details change.
 *
 * - contact:  links used by every "Fiverr", "Upwork" and "Email" link on the site.
 *             This is the main place for the work email.
 * - booking:  where the free-mockup form on /book/ sends its answers: the booking Worker
 *             (worker/README.md). With endpoint empty, the form opens the visitor's email
 *             app with their answers filled in instead.
 * - ads:      Google Ads conversion counting. id is the tag, such as 'AW-123456789'; conversion is the
 *             "Mockup request" action's label (the part after the slash in its tag snippet);
 *             emailConversion is the optional "Email enquiry" action's label. With id empty there is
 *             no cookie bar and no Google tag, and no "Cookie settings" link in the footer
 *             (hub/js/ads.js). value is the euro value Google Ads records for each Mockup request;
 *             it is sent with every conversion and overrides the Ads action's own value, so change
 *             it here, not in Google Ads.
 * - websites: the Websites carousel, one entry per project, in the order they show.
 *             Put a real client project first. kind is 'client' for a client's live site
 *             (link: "Visit the site") or 'demo' for a demo site (labelled "Demo site").
 * - data:     the Data analysis carousel, one entry per project, in the order they show.
 *
 * Any project can carry a testimonial, shown under its card and moving with it:
 *   testimonial: { quote: 'What they said.', name: 'Their name', role: 'Owner, Their business' }
 * Leave it out, or leave the quote empty, and nothing shows under that project.
 *
 * A first client project looks like this (paste it at the top of websites):
 *   {
 *     kind: 'client',
 *     category: 'Hair salon',
 *     name: 'Business name',
 *     tagline: 'One line about the business.',
 *     href: 'https://their-site.ie/',
 *     thumbnail: 'hub/img/their-site.webp',
 *     testimonial: { quote: '...', name: '...', role: 'Owner, Business name' }
 *   },
 *
 * Thumbnails live in hub/img/; see "Updating the site" in README.md for their size and format.
 * A project without a thumbnail shows a drawn "Screenshot coming soon" placeholder,
 * and one without an href shows no link.
 * Every contact link also has a static copy of its address in the HTML (index.html,
 * book/index.html, privacy.html), shown without JavaScript and kept if a value here is empty,
 * so edit those too when an address changes.
 */
window.HUB_CONTENT = {
  contact: {
    fiverr: 'https://www.fiverr.com/mzinoo',
    upwork: 'https://www.upwork.com/freelancers/~018e4a704d86bf5fe7',
    email: 'hello@soterasdigital.com'
  },

  booking: {
    endpoint: 'https://forms.soterasdigital.com/book'
  },

  ads: {
    id: 'AW-18629198946',
    conversion: 'A1mCCOmUttYdEOKIjLNF',
    emailConversion: '',
    value: 40
  },

  websites: [
    {
      kind: 'demo',
      category: 'Restaurant & café',
      name: 'Saltmarsh Café & Kitchen',
      tagline: 'Local plates & proper coffee, a stroll from the bay.',
      href: 'restaurant/',
      thumbnail: 'hub/img/restaurant.webp'
    },
    {
      kind: 'demo',
      category: 'Trades & services',
      name: 'Tidewell Plumbing & Heating',
      tagline: 'Leaks fixed. Boilers serviced. No surprises on the bill.',
      href: 'trades/',
      thumbnail: 'hub/img/trades.webp'
    },
    {
      kind: 'demo',
      category: 'Personal brand',
      name: 'Fernlight Studio',
      tagline: 'Honest pictures of the days you’ll want to keep, by photographer Saorla Keane.',
      href: 'personal-brand/',
      thumbnail: 'hub/img/personal-brand.webp'
    }
  ],

  data: [
    {
      category: 'Excel dashboard',
      name: 'Saltmarsh Café sales dashboard',
      summary: 'A year of messy till exports from a small café, cleaned in Python and turned into a one-page Excel dashboard.',
      source: 'Fictional business, sample data',
      href: 'data-samples/excel-sales-dashboard/',
      liveLabel: 'View the dashboard',
      caseStudy: 'https://github.com/MarcalS03/web-demos/tree/main/data-samples/excel-sales-dashboard',
      thumbnail: 'hub/img/excel-sales-dashboard.webp'
    },
    {
      category: 'Data cleaning & automation',
      name: 'Tidewell monthly report, automated',
      summary: 'Four exports that never agree, merged and cleaned with one command: 36% of rows usable before, 99% after.',
      source: 'Fictional business, sample data',
      href: 'data-samples/data-cleaning-automation/report/',
      liveLabel: 'View the report',
      caseStudy: 'https://github.com/MarcalS03/web-demos/tree/main/data-samples/data-cleaning-automation',
      thumbnail: 'hub/img/data-cleaning-automation.webp'
    },
    {
      category: 'Interactive dashboard',
      name: 'Irish retail: selling more, or charging more?',
      summary: 'Official CSO retail figures for 13 kinds of business, showing real growth once price rises are taken out.',
      source: 'Real public data from the CSO',
      real: true,
      href: 'data-samples/public-data-dashboard/',
      liveLabel: 'View the dashboard',
      caseStudy: 'https://github.com/MarcalS03/web-demos/tree/main/data-samples/public-data-dashboard',
      thumbnail: 'hub/img/public-data-dashboard.webp'
    },
    {
      category: 'Web scraping',
      name: 'Competitor price and stock monitor',
      summary: 'A polite Python scraper that collects a 1,000-product catalogue into Excel and flags every price and stock change since the last run.',
      source: 'Public practice site, simulated last run',
      href: 'data-samples/web-scraping/',
      liveLabel: 'View the summary',
      caseStudy: 'https://github.com/MarcalS03/web-demos/tree/main/data-samples/web-scraping',
      thumbnail: 'hub/img/web-scraping.webp'
    },
    {
      category: 'Spreadsheet automation',
      name: 'Tidewell job tracker',
      summary: 'A job sheet that does its own sums: Excel formulas price each job and chase unpaid invoices, and an Apps Script menu emails the weekly report.',
      source: 'Fictional business, sample data',
      href: 'data-samples/spreadsheet-automation/',
      liveLabel: 'View the preview',
      caseStudy: 'https://github.com/MarcalS03/web-demos/tree/main/data-samples/spreadsheet-automation',
      thumbnail: 'hub/img/spreadsheet-automation.webp'
    }
  ]
};
