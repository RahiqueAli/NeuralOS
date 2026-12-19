import React, { useState, useEffect } from "react";
import {
  Brain,
  FileText,
  History,
  Blocks,
  Lightbulb,
  Target,
  Plus,
  ArrowUpRight,
  Sparkles,
} from "lucide-react";
import "./map.css";
const types = {
  File: [FileText, "#328c88"],
  Memory: [Brain, "#9770cd"],
  Goal: [Target, "#ed663d"],
  Idea: [Lightbulb, "#cf902b"],
  Workflow: [Blocks, "#527ed6"],
  Rewind: [History, "#ca5b88"],
};
export function MapView({ call, busy, reveal, go, openPin }) {
  const [graph, set] = useState({ nodes: [], links: [] }),
    [focus, select] = useState(0),
    [form, edit] = useState(false),
    [query, type] = useState(""),
    [answer, show] = useState(""),
    [pending, confirm] = useState(false);
  const { nodes, links } = graph,
    n = nodes[focus];
  function choose(i) {
    select(i);
    show("");
    confirm(false);
    type("");
  }
  async function refresh(args = {}) {
    const result = await call("brain", args, "Mapping connections");
    if (result) {
      set(result);
      choose(
        result.selected ??
          Math.max(
            0,
            result.nodes.findIndex(
              (x) => x.kind === "Goal" || x.label === "Project brief",
            ),
          ),
      );
      edit(false);
    }
  }
  useEffect(() => {
    refresh();
  }, []);
  const related = new Map();
  for (const [a, b, why] of links) {
    if (a !== focus && b !== focus) continue;
    const i = a === focus ? b : a;
    if (!related.has(i)) related.set(i, why);
  }
  const near = [...related.keys()].slice(0, 6);
  const ids = [
    focus,
    ...near,
    ...nodes.map((_, i) => i).filter((i) => i !== focus && !related.has(i)),
  ].slice(0, 9);
  const spots = new Map(
    ids.map((id, i) => {
      const angle = ((i - 1) * 2 * Math.PI) / (ids.length - 1) - Math.PI / 2;
      return [
        id,
        i ? [50 + 37 * Math.cos(angle), 50 + 38 * Math.sin(angle)] : [50, 50],
      ];
    }),
  );
  const group = [focus, ...near];
  async function ask(e) {
    e.preventDefault();
    const result = await call(
      "brain",
      {
        op: "ask",
        question: query.trim() || "What connections am I missing?",
        items: group.map((i) => [i, nodes[i].kind, nodes[i].key]),
      },
      "Thinking",
    );
    if (result) show(result.text);
  }
  return (
    <>
      <div className="title">
        <div>
          <h2>Second Brain</h2>
          <p>Explore your notes, goals and the files behind them.</p>
        </div>
        <button disabled={busy} className="primary" onClick={() => edit(!form)}>
          <Plus />
          {form ? "Cancel" : "Add idea or goal"}
        </button>
      </div>
      {form && (
        <form
          className="map-add"
          onSubmit={(e) => {
            e.preventDefault();
            refresh({
              op: "add",
              ...Object.fromEntries(new FormData(e.target)),
            });
          }}
        >
          <select name="kind" aria-label="Type">
            <option>Goal</option>
            <option>Idea</option>
          </select>
          <input
            autoFocus
            name="body"
            required
            maxLength={400}
            placeholder="What are you working toward?"
            aria-label="New note"
          />
          <button className="primary" disabled={busy}>
            Save
          </button>
        </form>
      )}
      {n && (
        <>
          <div className="map-top">
            <select
              aria-label="Explore item"
              value={focus}
              disabled={busy}
              onChange={(e) => choose(+e.target.value)}
            >
              {nodes.map((x, i) => (
                <option key={i} value={i}>
                  {x.kind} · {x.label}
                </option>
              ))}
            </select>
            <small>
              Showing {ids.length} of {nodes.length} items
            </small>
          </div>
          <div className="map-body">
            <div className="sky">
              <svg
                aria-hidden="true"
                viewBox="0 0 100 100"
                preserveAspectRatio="none"
              >
                {[20, 37].map((r) => (
                  <circle
                    key={r}
                    cx="50"
                    cy="50"
                    r={r}
                    fill="none"
                    stroke="currentColor"
                    strokeWidth=".18"
                    opacity=".19"
                    strokeDasharray=".6 1"
                  />
                ))}
                {links.map(([a, b, reason], k) => {
                  if (!spots.has(a) || !spots.has(b)) return null;
                  const direct = a === focus || b === focus;
                  if (
                    reason.startsWith("Similar") &&
                    links.some(
                      ([x, y], j) =>
                        j < k && ((x === a && y === b) || (x === b && y === a)),
                    )
                  )
                    return null;
                  return (
                    <line
                      key={k}
                      x1={spots.get(a)[0]}
                      y1={spots.get(a)[1]}
                      x2={spots.get(b)[0]}
                      y2={spots.get(b)[1]}
                      stroke={direct ? "var(--orange)" : "currentColor"}
                      opacity={direct ? 0.8 : 0.3}
                      strokeWidth=".35"
                      strokeDasharray={
                        reason.startsWith("Similar") ? "1 1" : ""
                      }
                    />
                  );
                })}
              </svg>
              {ids.map((i) => {
                const x = nodes[i],
                  [Icon, color] = types[x.kind],
                  [left, top] = spots.get(i);
                return (
                  <button
                    title={x.kind + " · " + x.label}
                    aria-label={x.label}
                    key={i}
                    disabled={busy}
                    className={"map-node " + (i === focus ? "central" : "")}
                    onClick={() => choose(i)}
                    style={{
                      left: left + "%",
                      top: top + "%",
                      "--tone": color,
                    }}
                  >
                    <span>
                      <Icon />
                    </span>
                    <b>{x.label}</b>
                  </button>
                );
              })}
            </div>
            <div className="map-detail">
              <small style={{ color: types[n.kind][1] }}>01 / {n.kind}</small>
              <h3>{n.label}</h3>
              {n.body !== n.label && <p>{n.body}</p>}
              {n.kind === "File" && (
                <button onClick={() => reveal(n.key)}>
                  Show in Explorer <ArrowUpRight />
                </button>
              )}
              {n.kind === "Rewind" && (
                <button onClick={() => openPin(n.key)}>
                  View history <ArrowUpRight />
                </button>
              )}
              {["Workflow", "Memory"].includes(n.kind) && (
                <button
                  onClick={() =>
                    go(n.kind === "Memory" ? "Memory" : "Workflows")
                  }
                >
                  {n.kind === "Memory" ? "View memories" : "View workflows"}{" "}
                  <ArrowUpRight />
                </button>
              )}
              {["Idea", "Goal"].includes(n.kind) && (
                <button
                  disabled={busy}
                  onClick={() =>
                    pending
                      ? refresh({ op: "delete", key: n.key })
                      : confirm(true)
                  }
                >
                  {pending
                    ? "Confirm deletion"
                    : "Delete " + n.kind.toLowerCase()}
                </button>
              )}
              <h5>Connections · {related.size}</h5>
              {!near.length && (
                <p>No strong match yet. Add a related idea or memory.</p>
              )}
              {[...related].map(([i, why], k) => (
                <button
                  className="map-row"
                  key={i}
                  disabled={busy}
                  onClick={() => choose(i)}
                >
                  <span>
                    {k < 6 ? "0" + (k + 2) + " / " : ""}
                    {nodes[i].label}
                    <small>{why}</small>
                  </span>
                  <ArrowUpRight />
                </button>
              ))}
            </div>
          </div>
          <form className="map-ask" onSubmit={ask}>
            <Sparkles />
            <input
              aria-label="Ask local AI"
              maxLength={400}
              value={query}
              onChange={(e) => type(e.target.value)}
              placeholder="What connections am I missing?"
            />
            <button disabled={busy} className="primary">
              Ask local AI
            </button>
          </form>
          <p>
            Uses excerpts from {group.length} numbered{" "}
            {group.length === 1 ? "item" : "items"}. Dotted lines show suggested
            similarities. Check AI answers against your sources.
          </p>
          {answer && (
            <div className="map-answer" role="status">
              {answer}
            </div>
          )}
        </>
      )}
      {!busy && !n && <p>Add your first goal or choose a folder in Files.</p>}
    </>
  );
}
