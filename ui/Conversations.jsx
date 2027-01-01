import React, { useEffect, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {readChat} from "./transfer.mjs";
import {
  Archive, ArchiveRestore, Check, Folder,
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
  const hosted=!window.__TAURI__;
  const picker=React.useRef();
  async function importChat(event){
    const file=event.target.files[0];
    event.target.value="";
    if(!file)return;
    try{
      if(file.size>250000)throw Error("Choose a JSON file under 250 KB.");
      const chat=readChat(JSON.parse(await file.text()));
      if(!confirm(`Save “${chat.title}” to cloud history as a new chat? Only ${chat.turns.length} text exchanges from the active branch will be imported.`))return;
      const data=await call("chat_import",chat,"Importing chat");
      if(data)openChat(data);
    }catch(e){notify(e instanceof SyntaxError?"Invalid JSON file.":e.message)}
  }
  async function backup(id){
    const data=await call("chat_open",{id});
    if(!data)return;
    const a=document.createElement("a");
    a.download="NeuralOS-"+id+".json";
    a.href=URL.createObjectURL(new Blob([JSON.stringify(readChat(data))],{type:"application/json"}));
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),5000);
  }
  const [items, setItems] = useState([]);
  const [query, write] = useState("");
  const [editing, edit] = useState(null);
  const [removing, remove] = useState(null);
  const [tab, setTab] = useState("All");
  const [folder,setFolder] = useState("");
  const [moving,move] = useState(null);
  const [searched, setSearched] = useState("");
  async function refresh(action = "chat_list", args = {}, search = searched) {
    const result = await call(action, { query: search, ...args });
    if (!result) return;
    setItems(result.items);
    if (!result.items.some(i=>i.folder===folder)) setFolder("");
    move(null);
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
  const folders = [...new Set(items.map(i=>i.folder).filter(Boolean))].sort();
  const visible = items.filter(i=>(!folder || i.folder===folder) && (tab==="Archived" ? i.archived : !i.archived && (tab!=="Pinned" || i.pinned)));
  function day(item) {
    if (!item) return "";
    if (item.pinned && !item.archived) return "Pinned";
    const when = new Date(item.updated.replace(" ","T")+"Z");
    const start = new Date(); start.setHours(0,0,0,0);
    if(when>=start) return "Today";
    start.setDate(start.getDate()-1);
    if(when>=start) return "Yesterday";
    return when.toLocaleDateString(undefined,{month:"long",year:"numeric"});
  }
  return (
    <div className="saved-chats">
      <h2>History</h2>
      <p>{hosted?"Cloud history is tied to this browser. Export important chats before clearing cookies.":"Your conversations are saved on this PC."} Use Temporary to keep a chat out of history.</p>
      {hosted && <div className="turn-tools">
        <input hidden ref={picker} type="file" accept=".json" onChange={importChat}/>
        <button disabled={busy} onClick={()=>picker.current.click()}>Import JSON</button>
        <small>One NeuralOS or Open WebUI text chat · 250 KB max</small>
      </div>}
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
      <div className="history-tabs">{["All","Pinned","Archived"].map(label=>
        <button key={label} aria-pressed={tab===label} onClick={()=>setTab(label)}>{label}</button>)}</div>
      {folders.length>0 && <select className="folder-filter" aria-label="Filter by folder" value={folder} onChange={e=>setFolder(e.target.value)}>
        <option value="">All folders</option>{folders.map(f=><option key={f}>{f}</option>)}
      </select>}
      <datalist id="chat-folders">{folders.map(f=><option key={f} value={f}/>)}</datalist>
      {!visible.length && !busy && (
        <div className="group">
          {searched
            ? "No matching chats."
            : tab==="All" ? "Start a chat and your replies will appear here." : "No "+tab.toLowerCase()+" chats yet."}
        </div>
      )}
      {visible.map((item,index) => (
        <React.Fragment key={item.id}>
        {day(item)!==day(visible[index-1]) && <h4>{day(item)}</h4>}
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
                if (data) openChat({...data,matchIndex:item.matchIndex});
              }}
            >
              <b>
                {item.pinned ? <Pin /> : null}
                {item.title}
              </b>
              <p>{item.matchCount>0 && <strong>{item.matchCount} matching {item.matchCount===1?"message":"messages"} · </strong>}{item.excerpt}</p>
            </button>
          )}
          <div className="turn-tools">
            <small className="grow">
              {item.folder && item.folder+" · "}
              {item.count} {item.count === 1 ? "reply" : "replies"} ·{" "}
              {item.style} ·{" "}
              {new Date(item.updated.replace(" ", "T") + "Z").toLocaleString()}
            </small>
            {moving?.id===item.id ? <form className="row" onSubmit={e=>{e.preventDefault();refresh("chat_folder",moving)}}>
              <input autoFocus list="chat-folders" placeholder="Folder name" aria-label="Folder name" maxLength={50}
                value={moving.folder} onChange={e=>move({...moving,folder:e.target.value})}/>
              <button disabled={busy} className="primary">{moving.folder.trim()?"Move":"Remove from folder"}</button>
              <button type="button" onClick={()=>move(null)}>Cancel</button>
            </form> : removing === item.id ? (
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
                {hosted && <button disabled={busy} onClick={()=>backup(item.id)}><Download/>JSON</button>}
                <button disabled={busy} onClick={() => exportChat(item.id)}>
                  <Download />
                  Markdown
                </button>
                <button disabled={busy} onClick={()=>move({id:item.id,folder:item.folder})}><Folder/>Folder</button>
                <button disabled={busy} onClick={()=>refresh("chat_archive",{id:item.id})}>
                  {item.archived ? <ArchiveRestore/> : <Archive/>}{item.archived?"Restore":"Archive"}
                </button>
                <button disabled={busy} onClick={() => remove(item.id)}>
                  <Trash2 />
                  Delete
                </button>
              </>
            )}
          </div>
        </article></React.Fragment>
      ))}
    </div>
  );
}
