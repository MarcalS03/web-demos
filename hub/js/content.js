/*
 * Hub content - the one file to edit when details change.
 *
 * - contact: links used by every "Fiverr", "Upwork" and "Email" button on the page.
 * - demos:   one entry per demo website card, in display order.
 * - samples: data analysis samples; leave an entry as a placeholder to show a "coming soon" card.
 *
 * Fields marked PLACEHOLDER still need real values.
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
      name: '', // PLACEHOLDER: business name, e.g. 'The Corner Café'
      tagline: '', // PLACEHOLDER: one short line about the site
      href: 'restaurant/',
      thumbnail: '', // PLACEHOLDER: e.g. 'hub/img/restaurant.webp' (1280x800 screenshot)
      highlights: ['Menu', 'Opening hours', 'Bookings']
    },
    {
      category: 'Trades & services',
      name: '', // PLACEHOLDER
      tagline: '', // PLACEHOLDER
      href: 'trades/',
      thumbnail: '', // PLACEHOLDER: e.g. 'hub/img/trades.webp'
      highlights: ['Services', 'Reviews', 'Quote request']
    },
    {
      category: 'Personal brand',
      name: '', // PLACEHOLDER
      tagline: '', // PLACEHOLDER
      href: 'personal-brand/',
      thumbnail: '', // PLACEHOLDER: e.g. 'hub/img/personal-brand.webp'
      highlights: ['About', 'Portfolio', 'Contact']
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
