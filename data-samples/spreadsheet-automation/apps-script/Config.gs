/**
 * Tidewell job tracker: settings shared by every script file.
 *
 * The layout below matches tidewell-job-tracker.xlsx after it is imported into Google Sheets
 * (File > Import). If you move a column on the Jobs sheet, change it here too.
 */

const TIDEWELL = {
  sheets: {
    jobs: 'Jobs',
    report: 'Weekly report',
  },

  // Jobs sheet: headers on row 4, the first job on row 5. Only the first 11 columns are typed
  // by the office; the columns after them are formulas, so the scripts never write there.
  jobs: {
    firstRow: 5,
    inputColumns: 11,
  },

  // Position of each typed field in a row of the Jobs sheet (0-based, as in getValues()).
  field: {
    jobNo: 0,
    date: 1,
    customer: 2,
    town: 3,
    engineer: 4,
    jobType: 5,
    hours: 6,
    materials: 7,
    status: 8,
    invoiced: 9,
    paid: 10,
  },

  // Named ranges the workbook defines. The scripts read prices, rules and lists from the sheet,
  // so a price change in the Price list sheet is picked up without touching the code.
  names: {
    reportWeek: 'ReportWeek',
    vatRate: 'VATRate',
    paymentTerms: 'PaymentTerms',
    invoiceWithin: 'InvoiceWithin',
    priceJobType: 'PriceJobType',
    priceFixed: 'PriceFixed',
    priceIncluded: 'PriceIncluded',
    priceHourly: 'PriceHourly',
    engineers: 'ListEngineers',
    towns: 'ListTowns',
    statuses: 'ListStatus',
  },

  // Shorthand the office types, mapped to the real list entries. Matching ignores case,
  // accents and punctuation, so "Leak", "LEAK!" and "leák" all hit the same entry. A keyword
  // matches the start of a word ("rad" also matches "radiator").
  jobTypeKeywords: {
    // What the job is about. Each thing named gives one job type; two at once are flagged,
    // not guessed. A boiler counts too: "new boiler + rads" names two jobs.
    objects: [
      ['emergency', 'Emergency call-out'],
      ['call out', 'Emergency call-out'],
      ['callout', 'Emergency call-out'],
      ['leak', 'Leak & burst pipe repair'],
      ['burst', 'Leak & burst pipe repair'],
      ['bathroom', 'Bathroom & shower fitting'],
      ['shower', 'Bathroom & shower fitting'],
      ['rad', 'Radiators & heating controls'],
      ['trv', 'Radiators & heating controls'],
      ['thermostat', 'Radiators & heating controls'],
      ['controls', 'Radiators & heating controls'],
    ],
    boiler: ['boiler', 'bs', 'combi'],
    // Which boiler job: a service word means a service, even on a new boiler. On their own
    // these words go with whatever else is named: "shower install" is a bathroom job and
    // "rad service" a radiator job. With nothing else named they mean boiler work.
    service: { words: ['service', 'bs', 'annual'], jobType: 'Boiler service' },
    install: { words: ['install', 'fit', 'new boiler'], jobType: 'New boiler installation' },
  },
  statusWords: {
    booked: 'Booked',
    scheduled: 'Booked',
    done: 'Done',
    complete: 'Done',
    completed: 'Done',
    finished: 'Done',
    cancelled: 'Cancelled',
    canceled: 'Cancelled',
    cxl: 'Cancelled',
  },

  colours: {
    problem: '#fdecea',
    navy: '#0b2545',
    mist: '#e7eef8',
  },

  // Document property that holds who gets the emailed report.
  reportEmailProperty: 'REPORT_EMAIL',
};
