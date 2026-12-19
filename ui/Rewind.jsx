import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  Check,
  ChevronDown,
  FileText,
  FolderOpen,
  History,
  LockKeyhole,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import "./rewind.css";

function Echo() {
  return (
    <svg className="echo" viewBox="0 0 270 78" aria-hidden="true">
      {Array.from({ length: 79 }, (_, i) => {
        const wave = (x, w) => Math.exp(-(((i - x) / w) ** 2));
        const height =
          2 +
          (0.42 + 0.58 * Math.abs(Math.cos(i * 0.44))) *
            (12 * wave(17, 10) + 34 * wave(41, 11) + 20 * wave(61, 9));
        return (
          <path
            key={i}
            d={`M${3 + i * 3.36} ${39 - height}v${2 * height}`}
            stroke="currentColor"
            opacity={0.17 + 0.8 * wave(44, 29)}
            strokeLinecap="round"
            strokeWidth="1.8"
          />
        );
      })}
    </svg>
  );
}

function stamp(value) {
  return value.includes("T") && value.includes(":")
    ? new Date(value).toLocaleString(undefined, {
        day: "numeric",
        month: "short",
        hour: "numeric",
        minute: "2-digit",
      })
    : value;
}

function Quotes({ item, current, paths }) {
  return (
    <div className={"rw-quotes" + (current ? " current" : "")}>
      <div className="rw-cap">
        <span>{current ? "Selected" : "Earlier"}</span>Saved {stamp(item.saved)}
      </div>
      {!item.quotes.length && (
        <p>No close match. Check the saved text below.</p>
      )}
      {item.quotes.map(({ path, text }, i) => (
        <span key={i}>
          {text}{" "}
          <a
            href={"#evidence-" + paths.indexOf(path)}
            title={path}
            onClick={(e) => {
              e.preventDefault();
              const target = document.getElementById(
                "evidence-" + paths.indexOf(path),
              );
              target.open = true;
              target.scrollIntoView({ block: "nearest", behavior: "smooth" });
            }}
          >
            {paths.indexOf(path) + 1}
          </a>{" "}
        </span>
      ))}
    </div>
  );
}

function PinForm({ state, busy, seed, cancel, save, go }) {
  const [question, ask] = useState(seed),
    [paths, pick] = useState([]),
    [term, search] = useState("");
  const example = state.sample && state.files.includes("Launch notes.md");
  const files = state.files.filter((f) =>
    f.toLowerCase().includes(term.toLowerCase()),
  );
  return (
    <form
      className="rw-form group"
      onSubmit={(e) => {
        e.preventDefault();
        save({ op: "new", question, paths });
      }}
    >
      <div className="rw-line">
        <h3>Track a question</h3>
        <button
          className="icon"
          aria-label="Cancel"
          type="button"
          onClick={cancel}
        >
          <X />
        </button>
      </div>
      <input
        aria-label="Question"
        autoFocus
        required
        maxLength={300}
        value={question}
        onChange={(e) => ask(e.target.value)}
        placeholder="What is the latest project deadline?"
      />
      {example && (
        <button
          className="rw-link"
          type="button"
          onClick={() => {
            ask("When is the release and who will prepare the demo?");
            pick(["Launch notes.md"]);
            search("");
          }}
        >
          <Sparkles /> Use sample launch notes
        </button>
      )}
      <div className="rw-line">
        <b>Choose up to three files · {paths.length} selected</b>
        <button type="button" className="rw-link" onClick={() => go("Files")}>
          <FolderOpen /> Change folder
        </button>
      </div>
      <p>{state.folder}</p>
      {state.files.length > 8 && (
        <input
          aria-label="Filter files"
          placeholder="Filter files"
          value={term}
          onChange={(e) => search(e.target.value)}
        />
      )}
      <div className="rw-files">
        {files.map((path) => (
          <label key={path}>
            <input
              type="checkbox"
              checked={paths.includes(path)}
              disabled={paths.length >= 3 && !paths.includes(path)}
              onChange={(e) =>
                pick(
                  e.target.checked
                    ? [...paths, path]
                    : paths.filter((p) => p !== path),
                )
              }
            />
            {path}
          </label>
        ))}
        {!files.length && (
          <p>No matching files. Try another folder or filter.</p>
        )}
      </div>
      <p>
        Each check saves up to 3,600 characters of extracted text per file in
        the local database. History stays there until you delete this question.
      </p>
      <div className="rw-line">
        <button className="secondary" type="button" onClick={cancel}>
          Cancel
        </button>
        <button
          className="primary"
          disabled={busy || !question.trim() || !paths.length}
        >
          <History /> Save first version
        </button>
      </div>
    </form>
  );
}

function Changes({ view, reveal, available }) {
  return (
    <div className="rw-changes">
      {view.changes.map(({ path, changed, parts }, i) => (
        <details id={"evidence-" + i} key={path} open={changed || !view.start}>
          <summary>
            <FileText />
            <span className="grow">
              {i + 1}. {path}
            </span>
            <small>
              {!view.start ? "Source" : changed ? "Changed" : "Unchanged"}
            </small>
            <ChevronDown />
          </summary>
          <div className="rw-diff">
            {parts.map(([kind, was, now], k) =>
              kind === "equal" ? (
                was
              ) : (
                <React.Fragment key={k}>
                  {was && <del>{was}</del>}
                  {was && now && " "}
                  {now && <ins>{now}</ins>}
                </React.Fragment>
              ),
            )}
            {available && (
              <div>
                <button className="rw-link" onClick={() => reveal(path)}>
                  <FolderOpen /> Show file in Explorer
                </button>
              </div>
            )}
          </div>
        </details>
      ))}
    </div>
  );
}

export function Rewind({ state, busy, call, notify, go, reveal, seed, pinId }) {
  const [view, setView] = useState(null),
    [form, create] = useState(!!seed);
  const [answer, show] = useState(""),
    [deleting, confirm] = useState(false);
  const pins = state.pins || [];
  async function load(args) {
    const data = await call(
      "rewind",
      args,
      args.op === "explain"
        ? "Thinking"
        : args.op === "check"
          ? "Checking files"
          : "Reading history",
    );
    if (!data) return;
    if (args.op === "explain") {
      show(data.text);
      return;
    }
    setView(data);
    show("");
    confirm(false);
    create(false);
    if (data.message) notify(data.message);
  }
  const open = (id) => load(id ? { id } : { id: 0, start: 1, end: 3 });
  useEffect(() => {
    if (!seed) open(pinId ?? pins[0]?.id);
  }, []);
  const sample = !view?.id;
  const active = !sample && view.root === state.folder;
  const count = view?.count || 0;
  const versions = Array.from({ length: count }, (_, i) => i + 1);
  const paths = view?.changes.map((c) => c.path);
  const remove = async () => {
    if (await call("rewind", { op: "remove", id: view.id })) {
      await open(pins.find((p) => p.id !== view.id)?.id);
      notify("Question and saved versions removed.");
    }
  };
  return (
    <>
      <div className="rw-heading">
        <div>
          <h2>Rewind</h2>
          <p>Ask once. See what changed in your files.</p>
        </div>
        <Echo />
        {!form && (
          <button
            className="primary"
            disabled={!!busy}
            onClick={() => create(true)}
          >
            <Plus />
            New question
          </button>
        )}
      </div>
      {form ? (
        <PinForm
          state={state}
          busy={!!busy}
          seed={seed}
          go={go}
          save={load}
          cancel={() => (view ? create(false) : open(pins[0]?.id))}
        />
      ) : (
        view && (
          <>
            <div className="rw-picker">
              <select
                aria-label="Tracked question"
                disabled={!!busy}
                value={view.id}
                onChange={(e) => open(Number(e.target.value))}
              >
                {pins.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.question}
                  </option>
                ))}
                <option value={0}>Example · Project Atlas</option>
              </select>
              {sample ? (
                <small>Interactive example · Fictional revisions</small>
              ) : (
                <button
                  className="secondary"
                  disabled={!!busy || !active}
                  onClick={() => load({ op: "check", id: view.id })}
                >
                  <RefreshCw />
                  Check files
                </button>
              )}
            </div>
            {!sample && !active && (
              <p className="rw-tip">
                To check again, select {view.root} in{" "}
                <button className="rw-link" onClick={() => go("Files")}>
                  Files
                </button>
                .
              </p>
            )}
            <div className="rw-card">
              <h3>{view.question}</h3>
              <div className="rw-track">
                {view.start > 0 && (
                  <>
                    <select
                      aria-label="Earlier version"
                      value={view.start}
                      disabled={!!busy}
                      onChange={(e) =>
                        load({
                          id: view.id,
                          start: Number(e.target.value),
                          end: view.end,
                        })
                      }
                    >
                      {versions.slice(0, view.end - 1).map((n) => (
                        <option key={n} value={n}>
                          Version {n}
                        </option>
                      ))}
                    </select>
                    <div className="rw-rule">
                      <ArrowRight />
                    </div>
                  </>
                )}
                <select
                  aria-label="Selected version"
                  value={view.end}
                  disabled={!!busy}
                  onChange={(e) =>
                    load({ id: view.id, end: Number(e.target.value) })
                  }
                >
                  {versions.map((n) => (
                    <option key={n} value={n}>
                      Version {n}
                      {n === count ? " · Latest" : ""}
                    </option>
                  ))}
                </select>
                {view.end < count && (
                  <button
                    disabled={!!busy}
                    className="rw-link"
                    onClick={() => load({ id: view.id })}
                  >
                    Latest
                  </button>
                )}
              </div>
              <div className="rw-grid">
                {view.before && <Quotes item={view.before} paths={paths} />}
                <Quotes item={view.after} paths={paths} current />
              </div>
              <div className="rw-line">
                <small>
                  <Check /> Direct quotes from saved text
                </small>
                <button
                  className="rw-link"
                  disabled={!!busy || !view.after.quotes.length}
                  onClick={() =>
                    state.model
                      ? load({
                          op: "explain",
                          id: view.id,
                          start: view.start,
                          end: view.end,
                        })
                      : go("Settings")
                  }
                >
                  <Sparkles />
                  {state.model
                    ? view.before
                      ? "Explain the change"
                      : "Ask local AI"
                    : "Choose a model"}
                </button>
              </div>
              {answer && (
                <div className="rw-ai" role="status">
                  <b>Local AI · Check against the quotes</b>
                  {answer}
                </div>
              )}
            </div>
            <div className="rw-line rw-sub">
              <h3>{view.before ? "Source comparison" : "Saved text"}</h3>
              {view.before && (
                <small>
                  <del>Removed</del> <ins>Added</ins>
                </small>
              )}
            </div>
            <Changes
              key={view.id + "-" + view.start + "-" + view.end}
              view={view}
              reveal={reveal}
              available={active}
            />
            {sample ? (
              <p className="rw-tip">
                Try another version above, or choose{" "}
                <button className="rw-link" onClick={() => create(true)}>
                  New question
                </button>{" "}
                to track your own files.
              </p>
            ) : (
              <div className="rw-line rw-bottom">
                <small>
                  <LockKeyhole />{" "}
                  {count === 1
                    ? "Edit a file, save it, then check again."
                    : "Saved locally · Checks run on demand"}
                </small>
                {deleting ? (
                  <>
                    <button disabled={!!busy} onClick={() => confirm(false)}>
                      Cancel
                    </button>
                    <button
                      disabled={!!busy}
                      className="rw-delete"
                      onClick={remove}
                    >
                      Delete question and all versions?
                    </button>
                  </>
                ) : (
                  <button
                    className="rw-link"
                    disabled={!!busy}
                    onClick={() => confirm(true)}
                  >
                    <Trash2 /> Delete history
                  </button>
                )}
              </div>
            )}
          </>
        )
      )}
    </>
  );
}
