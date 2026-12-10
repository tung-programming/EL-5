// Drawn icons, one stroke weight. Always beside a word, never instead of one,
// so they are hidden from screen readers.
const PATHS = {
  correct: <path d="M5 12.5 10 17.5 19.5 6.5" />,
  wrong: <path d="M6.5 6.5 17.5 17.5M17.5 6.5 6.5 17.5" />,
  unknown: (
    <>
      <path d="M8.8 9a3.4 3.4 0 1 1 4.6 3.2c-.9.4-1.4 1.1-1.4 2.1V15" />
      <path d="M12 18.6v.1" />
    </>
  ),
  error: (
    <>
      <path d="M12 3.5 21.5 20h-19Z" />
      <path d="M12 10v4.5M12 17.4v.1" />
    </>
  ),
  enter: <path d="M19 5v7.5a2 2 0 0 1-2 2H6m0 0 4-4m-4 4 4 4" />,
  speaker: (
    <>
      <path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4Z" />
      <path d="M15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a7.8 7.8 0 0 1 0 11" />
    </>
  ),
};

export default function Icon({ name, className = "icon" }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {PATHS[name]}
    </svg>
  );
}
