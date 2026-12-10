import { ui } from "../lib/uiText.js";
import { helpGroups } from "../lib/keyHelp.js";

// The visible list ? opens, so the help works without sound too. It is
// read aloud (or sent to the screen reader) by App; Escape or Close hides it.
export default function KeyHelp({ lang, onClose }) {
  return (
    <section className="key-help" aria-labelledby="key-help-title" lang={lang}>
      <div className="key-help-head">
        <h2 id="key-help-title">{ui(lang, "helpTitle")}</h2>
        <button type="button" className="button small" onClick={onClose}>
          {ui(lang, "helpClose")}
        </button>
      </div>
      <p className="key-help-hint">{ui(lang, "helpHint")}</p>
      {helpGroups().map(([title, keys]) => (
        <div key={title} className="key-help-group">
          <h3>{ui(lang, title)}</h3>
          <dl>
            {keys.map(([key, id]) => (
              <div key={key}>
                <dt>{key}</dt>
                <dd>{ui(lang, id)}</dd>
              </div>
            ))}
          </dl>
        </div>
      ))}
    </section>
  );
}
