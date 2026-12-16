import { forwardRef } from "react";

// The whole equation, large, above the parts. Every part is a span with
// data-node="<id>" (nested, so a group contains its parts) and every visible
// operator symbol a span with data-op="<id>", so lib/highlight.js can light
// exactly what the voice is talking about: "(x + 3)", then "2", then "=".
// Visual only: screen readers get the same parts from the tree below.
// Spacing follows mathText() in views/ExplorerView.jsx, so the board and the
// part rows show the maths the same way.

const SYMBOL = { Add: "+", Sub: "−", Div: "/", Pow: "^", Equation: "=" };

function numberLike(node) {
  return node && (node.type === "Number" || (node.type === "Neg" && node.children?.[0]?.type === "Number"));
}

function Op({ id, children }) {
  return (
    <span className="eq-op" data-op={id}>
      {children}
    </span>
  );
}

function Part({ node }) {
  if (!node) return null;
  const [a, b] = node.children || [];
  let inner;
  switch (node.type) {
    case "Number":
      inner = String(node.value ?? "");
      break;
    case "Variable":
      inner = String(node.value || "x");
      break;
    case "Group":
      inner = (
        <>
          ({<Part node={a} />})
        </>
      );
      break;
    case "Neg":
      inner = (
        <>
          <Op id={node.id}>−</Op>
          <Part node={a} />
        </>
      );
      break;
    case "Pow":
      inner = (
        <>
          <Part node={a} />
          <Op id={node.id}>^</Op>
          <Part node={b} />
        </>
      );
      break;
    case "Mul": {
      const joins = b && ["Variable", "Group", "Pow"].includes(b.type);
      // 2(x + 3) and 3x have no symbol: the voice's "times" lights both factors
      inner = numberLike(a) && joins ? (
        <>
          <Part node={a} />
          <Part node={b} />
        </>
      ) : (
        <>
          <Part node={a} /> <Op id={node.id}>×</Op> <Part node={b} />
        </>
      );
      break;
    }
    default:
      inner = SYMBOL[node.type] ? (
        <>
          <Part node={a} /> <Op id={node.id}>{SYMBOL[node.type]}</Op> <Part node={b} />
        </>
      ) : (
        String(node.value ?? "")
      );
  }
  // Leaves and brackets get a little room (eq-pad), so a ring drawn inside
  // their box does not touch the digits. Bigger parts nest, so they get none.
  const pad = !node.children?.length || node.type === "Group";
  return (
    <span className={pad ? "eq-node eq-pad" : "eq-node"} data-node={node.id}>
      {inner}
    </span>
  );
}

const EquationBoard = forwardRef(function EquationBoard({ tree, hidden }, ref) {
  return (
    <div ref={ref} className="equation-board notranslate" translate="no" aria-hidden="true" hidden={hidden || !tree}>
      {tree ? <Part node={tree} /> : null}
    </div>
  );
});

export default EquationBoard;
