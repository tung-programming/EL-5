import Keycap from "./Keycap.jsx";
import { ui } from "../lib/uiText.js";

const TABS = [
  { id: "checker", label: "tabChecker", key: "Q" },
  { id: "explorer", label: "tabExplorer", key: "E" },
];

// The persistent bar: the two work areas, the language plate and the voice
// switch. Q, E and L work from anywhere; these buttons are the same actions
// for anyone who tabs to them.
export default function TopBar({ tab, onTab, language, upcoming, onNextLanguage, mode, onToggleMode }) {
  const reading = mode === "speech";
  const lang = language.code;
  return (
    <header className="topbar">
      <p className="brand">Algebra Studio</p>
      <nav className="tabs" aria-label="Main">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            className="tab"
            aria-current={tab === t.id ? "page" : undefined}
            aria-keyshortcuts={t.key}
            onClick={() => onTab(t.id)}
            lang={lang}
          >
            {ui(lang, t.label)}
            <Keycap>{t.key}</Keycap>
          </button>
        ))}
      </nav>
      <div className="bar-end">
        <button
          type="button"
          className="lang-plate"
          aria-keyshortcuts="L"
          aria-label={`Language: ${language.english}. Press L for ${upcoming[0].english}.`}
          onClick={onNextLanguage}
        >
          <Keycap>L</Keycap>
          <span className="lang-names">
            <span className="lang-now" lang={language.code}>
              {language.name}
            </span>
            <span className="lang-next">
              {upcoming.map((l) => (
                <span key={l.code} lang={l.code}>
                  {l.name}
                </span>
              ))}
            </span>
          </span>
        </button>
        <button
          type="button"
          className="mode-switch"
          aria-pressed={reading}
          onClick={onToggleMode}
          title="Off means your screen reader announces results instead"
          lang={lang}
        >
          {ui(lang, "readAloud")}
          <span className="mode-state" aria-hidden="true">
            {reading ? ui(lang, "on") : ui(lang, "off")}
          </span>
        </button>
      </div>
    </header>
  );
}
