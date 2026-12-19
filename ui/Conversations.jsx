import React, { useEffect, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Check,
  Copy,
  Download,
  PenLine,
  Pin,
  PinOff,
  Search,
  Trash2,
  X,
} from "lucide-react";
import "./conversations.css";

export function CopyText({ text, label = "Copy" }) {
  const [status, setStatus] = useState("");
  useEffect(() => {
    if (!status) return;
    const timer = setTimeout(() => setStatus(""), 1800);
    return () => clearTimeout(timer);
  }, [status]);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setStatus("Copied");
    } catch {
      setStatus("Select text to copy");
    }
  }
  return (
    <button onClick={copy} aria-label={label}>
      {status === "Copied" ? <Check /> : <Copy />}
      {status || label}
    </button>
  );
}

function CodeBlock({ children }) {
  const code = children.props;
  const language = code.className?.replace("language-", "") || "Code";
  return (
    <div className="code-box">
      <div>
        <span>{language}</span>
        <CopyText
          text={String(code.children).replace(/\n$/, "")}
          label="Copy code"
        />
      </div>
      <pre>{children}</pre>
    </div>
  );
}

const markdownElements = {
  pre: CodeBlock,
  img: ({ alt }) => <span>{alt}</span>,
  a: ({ href, children }) => (
    <span>
      {children} {href && <code>{href}</code>}
    </span>
  ),
  table: ({ children }) => (
    <div className="table-scroll">
      <table>{children}</table>
    </div>
  ),
};

export function FormattedReply({ text }) {
  return (
    <div className="formatted">
      <Markdown
        skipHtml
        remarkPlugins={[remarkGfm]}
        components={markdownElements}
      >
        {text}
      </Markdown>
    </div>
  );
}

export function Conversations({ call, busy, openChat, onDelete, notify }) {
  const [items, setItems] = useState([]);
  const [query, write] = useState("");
  const [editing, edit] = useState(null);
  const [removing, remove] = useState(null);
  const [searched, setSearched] = useState("");
  async function refresh(action = "chat_list", args = {}, search = searched) {
    const result = await call(action, { query: search, ...args });
    if (!result) return;
    setItems(result.items);
    setSearched(search);
    edit(null);
    remove(null);
    if (action === "chat_delete") onDelete(args.id);
  }
  useEffect(() => {
    refresh();
  }, []);
  async function exportChat(id) {
    const result = await call("chat_export", { id }, "Choose where to save");
    if (result?.exported) notify("Markdown exported");
  }
  return (
    <div className="saved-chats">
      <h2>Saved chats</h2>
      <p>
        Saved on this computer. Open a conversation to continue it or start a
        branch.
      </p>
      <form
        className="search"
        onSubmit={(event) => {
          event.preventDefault();
          refresh("chat_list", {}, query);
        }}
      >
        <Search />
        <input
          aria-label="Search saved chats"
          placeholder="Search titles, questions and answers"
          value={query}
          onChange={(e) => write(e.target.value)}
        />
        <button className="primary" disabled={busy}>
          Search
        </button>
      </form>
      {!items.length && !busy && (
        <div className="group">
          {searched
            ? "No matching chats."
            : "Choose Save chat after a typed answer to keep it here."}
        </div>
      )}
      {items.map((item) => (
        <article className="group" key={item.id}>
          {editing?.id === item.id ? (
            <form
              className="row"
              onSubmit={(e) => {
                e.preventDefault();
                refresh("chat_rename", editing);
              }}
            >
              <input
                autoFocus
                aria-label="Chat title"
                className="grow"
                value={editing.title}
                maxLength={100}
                onChange={(e) => edit({ ...editing, title: e.target.value })}
              />
              <button
                disabled={busy || !editing.title.trim()}
                className="primary"
              >
                Save title
              </button>
              <button
                type="button"
                aria-label="Cancel rename"
                onClick={() => edit(null)}
              >
                <X />
              </button>
            </form>
          ) : (
            <button
              className="open-chat"
              disabled={busy}
              onClick={async () => {
                const data = await call("chat_open", { id: item.id });
                if (data) openChat(data);
              }}
            >
              <b>
                {item.pinned ? <Pin /> : null}
                {item.title}
              </b>
              <p>{item.excerpt}</p>
            </button>
          )}
          <div className="turn-tools">
            <small className="grow">
              {item.count} {item.count === 1 ? "reply" : "replies"} ·{" "}
              {item.style} ·{" "}
              {new Date(item.updated.replace(" ", "T") + "Z").toLocaleString()}
            </small>
            {removing === item.id ? (
              <>
                <button
                  disabled={busy}
                  onClick={() => refresh("chat_delete", { id: item.id })}
                >
                  Confirm delete
                </button>
                <button onClick={() => remove(null)}>Cancel</button>
              </>
            ) : (
              <>
                <button
                  disabled={busy}
                  onClick={() => refresh("chat_pin", { id: item.id })}
                >
                  {item.pinned ? <PinOff /> : <Pin />}
                  {item.pinned ? "Unpin" : "Pin"}
                </button>
                <button
                  disabled={busy}
                  onClick={() => edit({ id: item.id, title: item.title })}
                >
                  <PenLine />
                  Rename
                </button>
                <button disabled={busy} onClick={() => exportChat(item.id)}>
                  <Download />
                  Markdown
                </button>
                <button disabled={busy} onClick={() => remove(item.id)}>
                  <Trash2 />
                  Delete
                </button>
              </>
            )}
          </div>
        </article>
      ))}
    </div>
  );
}
