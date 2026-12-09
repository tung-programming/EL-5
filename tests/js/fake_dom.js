// A minimal fake DOM for explorer view tests (same model as the one inside
// explorer_keys.test.js). Not a test file itself.
class El {
  constructor(tag, doc) {
    this.tag = tag; this.doc = doc; this.attrs = {}; this.children = []; this.parentNode = null;
    this.listeners = {}; this._text = ""; this.hidden = false;
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  removeAttribute(k) { delete this.attrs[k]; }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  appendChild(c) { c.parentNode = this; this.children.push(c); return c; }
  removeChild(c) { this.children = this.children.filter((x) => x !== c); c.parentNode = null; return c; }
  addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); }
  removeEventListener(t, fn) { this.listeners[t] = (this.listeners[t] || []).filter((f) => f !== fn); }
  set textContent(v) { this._text = v; }
  get textContent() { return this._text; }
  contains(other) { for (let el = other; el; el = el.parentNode) if (el === this) return true; return false; }
  focus() {
    if (this.doc.activeElement === this) return;
    this.doc.activeElement = this;
    this.dispatch("focusin", { target: this });
  }
  dispatch(type, ev) {
    ev = Object.assign({ defaultPrevented: false, preventDefault() { this.defaultPrevented = true; } }, ev);
    for (let el = this; el; el = el.parentNode) for (const fn of el.listeners[type] || []) fn(ev);
    return ev;
  }
}

function makeDoc() {
  const doc = { activeElement: null, createElement: (t) => new El(t, doc) };
  const page = new El("div", doc);
  const container = page.appendChild(new El("div", doc));
  return { doc, page, container, El };
}

module.exports = { El, makeDoc };
