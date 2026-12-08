/*
 * Soteras Digital site content - the one file to edit when details change.
 *
 * - contact: links used by every "Fiverr", "Upwork" and "Email" button on the page.
 *            This is the single place for the work email.
 * - demos:   one entry per demo website card, in display order.
 * - samples: one entry per data analysis sample card, in display order.
 *
 * Fields marked PLACEHOLDER still need real values.
 * Thumbnails live in hub/img/; see "Updating the site" in README.md for their size and format.
 * Contact values stay empty until real ones exist; empty buttons fall back to the #contact section.
 * The two "Order on Fiverr" buttons in Services use fiverrWeb and fiverrData, and fall back to the
 * Fiverr profile while those are empty.
 * A demo card shows its "coming soon" look until its name, tagline and thumbnail are filled in.
 * A sample card shows a drawn placeholder until its thumbnail is filled in.
 */
window.HUB_CONTENT = {
  contact: {
    fiverr: 'https://www.fiverr.com/mzinoo',
    fiverrWeb: '', // PLACEHOLDER: link to the website gig; empty uses the Fiverr profile above
    fiverrData: '', // PLACEHOLDER: link to the data analysis gig; empty uses the Fiverr profile above
    upwork: 'https://www.upwork.com/freelancers/~018e4a704d86bf5fe7',
    email: '' // PLACEHOLDER: the Soteras Digital work email once it exists (not a personal one)
  },

  demos: [
    {
      category: 'Restaurant & café',
      name: 'Saltmarsh Café & Kitchen',
      tagline: 'Local plates & proper coffee, a stroll from the bay.',
      href: 'restaurant/',
      thumbnail: 'hub/img/restaurant.webp',
      highlights: ['Tabbed menu', 'Hours & map', 'Table booking', 'Photo gallery']
    },
    {
      category: 'Trades & services',
      name: 'Tidewell Plumbing & Heating',
      tagline: 'Leaks fixed. Boilers serviced. No surprises on the bill.',
      href: 'trades/',
      thumbnail: 'hub/img/trades.webp',
      highlights: ['Price list', 'Reviews', 'Area map', 'Quote form']
    },
    {
      category: 'Personal brand',
      name: 'Fernlight Studio',
      tagline: 'Honest pictures of the days you’ll want to keep, by photographer Saorla Keane.',
      href: 'personal-brand/',
      thumbnail: 'hub/img/personal-brand.webp',
      highlights: ['Portfolio', 'Packages', 'Journal', 'Enquiry form']
    }
  ],

  samples: [
    {
      category: 'Excel dashboard',
      name: 'Saltmarsh Café sales dashboard',
      summary: 'A year of messy till exports from a small café, cleaned in Python and turned into a one-page Excel dashboard.',
      source: 'Fictional business, sample data',
      href: 'data-samples/excel-sales-dashboard/',
      liveLabel: 'View the dashboard',
      caseStudy: 'https://github.com/MarcalS03/web-demos/tree/main/data-samples/excel-sales-dashboard',
      thumbnail: 'hub/img/excel-sales-dashboard.webp',
      tools: ['Excel', 'Python', 'pandas', 'openpyxl']
    },
    {
      category: 'Data cleaning & automation',
      name: 'Tidewell monthly report, automated',
      summary: 'Four exports that never agree, merged and cleaned with one command: 36% of rows usable before, 99% after.',
      source: 'Fictional business, sample data',
      href: 'data-samples/data-cleaning-automation/report/',
      liveLabel: 'View the report',
      caseStudy: 'https://github.com/MarcalS03/web-demos/tree/main/data-samples/data-cleaning-automation',
      thumbnail: 'hub/img/data-cleaning-automation.webp',
      tools: ['Python', 'pandas', 'openpyxl', 'pytest']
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
      thumbnail: 'hub/img/public-data-dashboard.webp',
      tools: ['Python', 'pandas', 'Plotly.js', 'JavaScript']
    },
    {
      category: 'Web scraping',
      name: 'Competitor price and stock monitor',
      summary: 'A polite Python scraper that collects a 1,000-product catalogue into Excel and flags every price and stock change since the last run.',
      source: 'Public practice site, simulated last run',
      href: 'data-samples/web-scraping/',
      liveLabel: 'View the summary',
      caseStudy: 'https://github.com/MarcalS03/web-demos/tree/main/data-samples/web-scraping',
      thumbnail: 'hub/img/web-scraping.webp',
      tools: ['Python', 'requests', 'BeautifulSoup', 'openpyxl']
    },
    {
      category: 'Spreadsheet automation',
      name: 'Tidewell job tracker',
      summary: 'A job sheet that does its own sums: Excel formulas price each job and chase unpaid invoices, and an Apps Script menu emails the weekly report.',
      source: 'Fictional business, sample data',
      href: 'data-samples/spreadsheet-automation/',
      liveLabel: 'View the preview',
      caseStudy: 'https://github.com/MarcalS03/web-demos/tree/main/data-samples/spreadsheet-automation',
      thumbnail: 'hub/img/spreadsheet-automation.webp',
      tools: ['Excel', 'Google Sheets', 'Apps Script', 'Python']
    }
  ]
};
