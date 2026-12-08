// A small in-memory stand-in for the parts of SpreadsheetApp, MailApp, ScriptApp,
// PropertiesService and Session the scripts use. It is enough to run the menu actions end to end
// in Node and check what they write, send and schedule. It is not a full emulation of Sheets.
'use strict';

class FakeRange {
  constructor(sheet, row, col, rows = 1, cols = 1) {
    Object.assign(this, { sheet, row, col, rows, cols });
  }

  grid(layer, fallback) {
    return Array.from({ length: this.rows }, (_, i) =>
      Array.from({ length: this.cols }, (_, j) => this.sheet.get(layer, this.row + i, this.col + j, fallback)));
  }

  put(layer, values) {
    if (values.length !== this.rows || values.some((r) => r.length !== this.cols)) {
      throw new Error(`Range is ${this.rows}x${this.cols} but the data is ${values.length}x${values[0] && values[0].length}`);
    }
    values.forEach((r, i) => r.forEach((v, j) => this.sheet.set(layer, this.row + i, this.col + j, v)));
    return this;
  }

  getValues() { return this.grid('values', ''); }
  setValues(v) { return this.put('values', v); }
  getValue() { return this.getValues()[0][0]; }
  setValue(v) { return this.put('values', [[v]]); }
  getBackgrounds() { return this.grid('backgrounds', '#ffffff'); }
  setBackgrounds(v) { return this.put('backgrounds', v.map((r) => r.map((c) => c || '#ffffff'))); }
  setBackground(c) { return this.put('backgrounds', this.grid('backgrounds').map((r) => r.map(() => c))); }
  getNotes() { return this.grid('notes', ''); }
  setNotes(v) { return this.put('notes', v); }
  setNumberFormat(f) { return this.put('formats', this.grid('formats').map((r) => r.map(() => f))); }
  setFontSize() { return this; }
  setFontWeight() { return this; }
  setFontColor() { return this; }
  setFontStyle() { return this; }
}

class FakeSheet {
  constructor(name, id) {
    this.name = name;
    this.id = id;
    this.hidden = false;
    this.layers = { values: new Map(), backgrounds: new Map(), notes: new Map(), formats: new Map() };
  }

  get(layer, r, c, fallback) {
    const v = this.layers[layer].get(`${r},${c}`);
    return v === undefined ? fallback : v;
  }

  set(layer, r, c, v) { this.layers[layer].set(`${r},${c}`, v); }

  getName() { return this.name; }
  getSheetId() { return this.id; }
  isSheetHidden() { return this.hidden; }
  hideSheet() { this.hidden = true; }
  showSheet() { this.hidden = false; }
  setColumnWidth() {}
  setColumnWidths() {}

  /** Like Sheets: the last row holding anything, formulas that show "" included. */
  getLastRow() {
    let last = 0;
    for (const [key, v] of this.layers.values) if (v !== undefined && v !== null) last = Math.max(last, Number(key.split(',')[0]));
    return last;
  }

  getRange(a, b, c, d) {
    if (typeof a === 'string') {
      const m = /^([A-Z])(\d+)$/.exec(a);
      return new FakeRange(this, Number(m[2]), m[1].charCodeAt(0) - 64);
    }
    return new FakeRange(this, a, b, c || 1, d || 1);
  }
}

class FakeSpreadsheet {
  constructor() {
    this.sheets = [];
    this.named = {};
    this.toasts = [];
    this.exports = [];
    this.active = null;
    this.nextId = 1;
  }

  addSheet(name) {
    const s = new FakeSheet(name, this.nextId++);
    this.sheets.push(s);
    return s;
  }

  /** A named range holding a column of values, as the workbook defines them. */
  name(key, values) {
    const s = this.getSheetByName('Settings') || this.addSheet('Settings');
    const col = Object.keys(this.named).length + 1;
    const range = s.getRange(1, col, values.length, 1).setValues(values.map((v) => [v]));
    this.named[key] = range;
  }

  getSheetByName(n) { return this.sheets.find((s) => s.name === n) || null; }
  getSheets() { return this.sheets.slice(); }
  getRangeByName(n) { return this.named[n] || null; }
  insertSheet(name, index) {
    const s = new FakeSheet(name, this.nextId++);
    this.sheets.splice(index, 0, s);
    return s;
  }
  deleteSheet(s) { this.sheets = this.sheets.filter((x) => x !== s); }
  setActiveSheet(s) { this.active = s; }
  toast(message) { this.toasts.push(message); }
  getAs(mime) {
    const blob = { mime, visible: this.sheets.filter((s) => !s.hidden).map((s) => s.name) };
    blob.setName = (n) => Object.assign(blob, { name: n });
    this.exports.push(blob);
    return blob;
  }
}

/** Everything a test passes to loadGs(), plus handles to inspect afterwards. */
function fakeServices(ss, { email = 'office@example.com', prompt = null } = {}) {
  const sent = [];
  const properties = {};
  const triggers = [];
  const menus = [];
  const ui = {
    Button: { OK: 'OK', CANCEL: 'CANCEL' },
    ButtonSet: { OK_CANCEL: 'OK_CANCEL' },
    alerts: [],
    prompt: () => ({ getSelectedButton: () => (prompt === null ? 'CANCEL' : 'OK'), getResponseText: () => prompt || '' }),
    alert(m) { this.alerts.push(m); },
    createMenu(title) {
      const menu = { title, items: [] };
      menus.push(menu);
      const builder = {
        addItem: (label, fn) => { menu.items.push([label, fn]); return builder; },
        addSeparator: () => { menu.items.push(['---']); return builder; },
        addToUi: () => builder,
      };
      return builder;
    },
  };
  const services = {
    SpreadsheetApp: { getActiveSpreadsheet: () => ss, getUi: () => ui, flush: () => {} },
    MailApp: { sendEmail: (m) => sent.push(m) },
    MimeType: { PDF: 'application/pdf' },
    Session: { getEffectiveUser: () => ({ getEmail: () => email }) },
    PropertiesService: {
      getDocumentProperties: () => ({
        getProperty: (k) => (k in properties ? properties[k] : null),
        setProperty: (k, v) => { properties[k] = v; },
      }),
    },
    ScriptApp: {
      WeekDay: { MONDAY: 'MONDAY' },
      getProjectTriggers: () => triggers.slice(),
      deleteTrigger: (t) => triggers.splice(triggers.indexOf(t), 1),
      newTrigger: (fn) => {
        const spec = { fn };
        const b = {
          timeBased: () => b,
          onWeekDay: (d) => { spec.day = d; return b; },
          atHour: (h) => { spec.hour = h; return b; },
          create: () => {
            const t = { ...spec, getHandlerFunction: () => fn };
            triggers.push(t);
            return t;
          },
        };
        return b;
      },
    },
  };
  return { services, sent, properties, triggers, menus, ui };
}

module.exports = { FakeSpreadsheet, fakeServices };
