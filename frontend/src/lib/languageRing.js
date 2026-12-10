// The app's languages as a singly circular linked list. Each node points to
// the next one, and the last points back to the first, so pressing L walks
// English → हिन्दी → ಕನ್ನಡ → English … forever, with no end to fall off.

export const LANGUAGES = [
  { code: "en-IN", name: "English", english: "English" },
  { code: "hi-IN", name: "हिन्दी", english: "Hindi" },
  { code: "kn-IN", name: "ಕನ್ನಡ", english: "Kannada" },
];

export function createRing(items = LANGUAGES) {
  if (!items.length) throw new Error("A language ring needs at least one language.");
  const nodes = items.map((value) => ({ value, next: null }));
  nodes.forEach((node, i) => {
    node.next = nodes[(i + 1) % nodes.length];
  });
  let current = nodes[0];

  return {
    /** The language the app is in now. */
    get current() {
      return current.value;
    },
    /** Move one step along the ring and return the new language. */
    next() {
      current = current.next;
      return current.value;
    },
    /** Jump to the language with this code (e.g. one saved from last visit).
     *  Returns false, and stays put, when no node has it. */
    moveTo(code) {
      let node = current;
      do {
        if (node.value.code === code) {
          current = node;
          return true;
        }
        node = node.next;
      } while (node !== current);
      return false;
    },
    /** Every language once, starting from the current one. */
    toArray() {
      const out = [];
      let node = current;
      do {
        out.push(node.value);
        node = node.next;
      } while (node !== current);
      return out;
    },
  };
}
