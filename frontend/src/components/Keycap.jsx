// The letter that opens or changes something, drawn as a key. The control's
// aria-keyshortcuts carries it for screen readers.
export default function Keycap({ children }) {
  return (
    <kbd className="keycap" aria-hidden="true">
      {children}
    </kbd>
  );
}
