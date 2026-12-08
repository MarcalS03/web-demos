/*
 * Hub content - the one file to edit when details change.
 *
 * - contact: links used by every "Fiverr", "Upwork" and "Email" button on the page.
 * - demos:   one entry per demo website card, in display order.
 * - samples: data analysis samples; leave an entry as a placeholder to show a "coming soon" card.
 *
 * Fields marked PLACEHOLDER still need real values.
 * Thumbnails live in hub/img/; see "Updating the hub" in README.md for their size and format.
 * Contact values stay empty until real ones exist; empty buttons fall back to the #contact section.
 * A demo card shows its "coming soon" look until its name, tagline and thumbnail are filled in.
 */
window.HUB_CONTENT = {
  contact: {
    fiverr: '', // PLACEHOLDER: fill in later with your Fiverr profile URL
    upwork: '', // PLACEHOLDER: fill in later with your Upwork profile URL
    email: '' // PLACEHOLDER: fill in later with a public work email (not your personal one)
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
      placeholder: true,
      title: '', // PLACEHOLDER: e.g. 'Café sales: what sells, and when'
      summary: '', // PLACEHOLDER: one or two lines on the question and the finding
      href: '', // PLACEHOLDER: e.g. 'data/cafe-sales/'
      tools: [] // e.g. ['Python', 'pandas', 'SQL']
    },
    {
      placeholder: true,
      title: '',
      summary: '',
      href: '',
      tools: []
    }
  ]
};
