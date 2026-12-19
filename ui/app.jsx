import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Moon,
  Sun,
  ScanText,
  ArrowDownToLine,
  WandSparkles,
  Radio,
  History,
  ArrowUp,
  ArrowRight,
  AudioLines,
  Blocks,
  Brain,
  ChevronDown,
  ChevronRight,
  CircleAlert,
  Command,
  Cpu,
  FileText,
  Files,
  Folder,
  FolderOpen,
  FolderSearch,
  FolderTree,
  LoaderCircle,
  MessageSquare,
  Mic,
  Monitor,
  PanelLeft,
  PenLine,
  Play,
  Plus,
  RefreshCw,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Trash2,
  Undo2,
  X,
  Zap,
} from "lucide-react";
import { Orb } from "./Orb";
import "./style.css";
import { Rewind } from "./Rewind";
import { MapView } from "./MapView";
import College from "./College";
import ModelLab from "./ModelLab";
import { GraduationCap } from "lucide-react";
import { Network } from "lucide-react";
import { Bookmark, BookOpen, GitBranch, RotateCcw, Ghost, Square, Paperclip } from "lucide-react";
import { Conversations, CopyText, FormattedReply } from "./Conversations";

const nav = {
  Assistant: MessageSquare,
  "Saved chats": BookOpen,
  "Model Lab": Cpu,
  College: GraduationCap,
  "Second Brain": Network,
  Rewind: History,
  Files: Files,
  Workflows: Blocks,
  Memory: Brain,
};
const base = { flows: [], files: [], facts: [], apps: [], folder: "" };
const examples = [
  "Find beach vacation",
  "Plan find my budget and summarize the costs",
  "Open Calculator",
  "Remember I prefer morning meetings",
  "Run Project brief",
];
function Mark() {
  return (
    <svg className="mark" viewBox="0 0 36 36" aria-hidden="true">
      {Array.from({ length: 12 }, (_, i) => (
        <path
          key={i}
          transform={"rotate(" + i * 30 + " 18 18)"}
          stroke="currentColor"
          strokeWidth="3.4"
          d="M18 1V14"
        />
      ))}
    </svg>
  );
}
function Icon({ label, children, ...props }) {
  return (
    <button
      type="button"
      className="icon"
      title={label}
      aria-label={label}
      {...props}
    >
      {children}
    </button>
  );
}
function Title({ title, sub, children }) {
  return (
    <div className="title">
      <div>
        <h2>{title}</h2>
        <p>{sub}</p>
      </div>
      {children}
    </div>
  );
}
function File({ item, reveal }) {
  return (
    <button
      className="file"
      title="Show in File Explorer"
      onClick={() => reveal(item.path)}
    >
      <FileText />
      <span>
        <b>{item.path}</b>
        {item.excerpt && <small>{item.excerpt}</small>}
      </span>
      <FolderOpen />
    </button>
  );
}

function Response({ r, reveal, apply }) {
  const [chosen, set] = useState((r.plan || []).map((m) => m.src));
  return (
    <div className="response">
      <strong>{r.title}</strong>
      {r.chat ? <FormattedReply text={r.text}/> : <div className="prose">{r.text}</div>}
      {r.webSources?.length > 0 && <details className="chat-sources" open>
        <summary>Web sources</summary>{r.webSources.map((s,i)=><blockquote key={i}>
          <strong>[{i+1}] {s.title}</strong><small>{s.url}</small><p>{s.quote}</p>
        </blockquote>)}</details>}
      {r.sources?.length > 0 && <details className="chat-sources">
        <summary>{r.sources[0].name} · {r.sources.length} excerpts</summary>
        {r.sources.map(({start,quote,page},index)=><blockquote key={start}>
          <small>[{index+1}] {page ? "Page " + page + " · " : ""}Characters {start+1}–{start+quote.length} in filtered text</small>
          <p>{quote}</p>
        </blockquote>)}
      </details>}
      {r.steps?.map((step, i) => (
        <Response key={i} r={step} reveal={reveal} apply={apply} />
      ))}
      {r.hits?.map((item) => (
        <File key={item.path} item={item} reveal={reveal} />
      ))}
      {r.notes?.map((n) => (
        <div className="note" key={n}>
          <Brain />
          {n}
        </div>
      ))}
      {r.plan?.length > 0 && (
        <>
          <p>
            Checked files will move within the indexed folder. Existing files
            are skipped.
          </p>
          {r.plan.map(({ src, dst }) => (
            <label className="move" key={src}>
              <input
                type="checkbox"
                checked={chosen.includes(src)}
                onChange={(e) =>
                  set(
                    e.target.checked
                      ? [...chosen, src]
                      : chosen.filter((x) => x !== src),
                  )
                }
              />
              <span>{src}</span>
              <ArrowRight />
              <b>{dst}</b>
            </label>
          ))}
          <button
            className="primary"
            disabled={!chosen.length || r.expired}
            onClick={() => apply(chosen)}
          >
            {r.expired
              ? "Preview closed"
              : (r.undo ? "Undo moves" : "Move files") +
                " (" +
                chosen.length +
                ")"}
          </button>
        </>
      )}
    </div>
  );
}

function App() {
  const [state, update] = useState(base),
    [page, setPage] = useState("Assistant"),
    [busy, loading] = useState("Starting local engine"),
    [error, warn] = useState(""),
    [toast, notify] = useState("");
  const [draft, type] = useState(""),
    [thread, setThread] = useState([]),
    [modal, edit] = useState(null),
    [collapsed, collapse] = useState(false);
  const [style, setStyle] = useState("Standard");
  const [temporary, setTemporary] = useState(false);
  const [web, setWeb] = useState(localStorage.webSearch !== "off");
  const [saved, setSaved] = useState(null);
  const [branches, setBranches] = useState([]);
  const [pending, setPending] = useState(null);
  const [attachment, attach] = useState(null);
  const [query, filter] = useState(""),
    [hits, found] = useState(null),
    [models, setModels] = useState([]),
    [memory, write] = useState("");
  const [dark, theme] = useState(() => localStorage.getItem("dark") === "true");
  const [wake, setWake] = useState("off"),
    [hotkey, setHotkey] = useState(false);
  const [screen, review] = useState(null);
  const [inputs, setInputs] = useState([]);
  const [language, setLanguage] = useState(localStorage.getItem("dictationLanguage") || "en");
  const [microphone, setMicrophone] = useState(localStorage.getItem("microphone") || "");
  const [seed, setSeed] = useState("");
  const [labDraft, setLabDraft] = useState("");
  const [pinId, setPinId] = useState(null);
  const desktop = (action) =>
    window.__TAURI__.core.invoke("desktop", { action });
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("dark", String(dark));
  }, [dark]);
  useEffect(() => {
    desktop("shortcut")
      .then(setHotkey)
      .catch(() => setHotkey(false));
    const ready = () => setWake("on");
    const fail = () => {
      setWake("off");
      warn("Could not start wake detection. Check microphone availability.");
    };
    const summon = () => {
      if (lock.current || document.querySelector("[role=dialog]")) return;
      setPage("Assistant");
      requestAnimationFrame(() => input.current?.focus());
    };
    const heard = () => {
      summon();
      notify("Hey Neural detected. Type a request or use the microphone.");
    };
    const events = {
      "wake-ready": ready,
      "wake-failed": fail,
      "voice-wake": heard,
      summon,
    };
    Object.entries(events).forEach(([e, f]) => window.addEventListener(e, f));
    return () =>
      Object.entries(events).forEach(([e, f]) =>
        window.removeEventListener(e, f),
      );
  }, []);
  async function toggleWake() {
    const enable = wake === "off";
    setWake(enable ? "starting" : "off");
    try {
      await desktop(enable ? "on" : "off");
    } catch (e) {
      warn(String(e));
      setWake("off");
    }
  }
  const input = useRef(),
    end = useRef(),
    lock = useRef(false);
  async function call(action, args = {}, label = "Working", updates) {
    if (lock.current) return;
    lock.current = true;
    loading(label);
    warn("");
    notify("");
    try {
      const data = await window.__TAURI__.core.invoke(updates ? "stream_request" : "request", {
        payload: { action, ...args },
        ...(updates ? {updates} : {}),
      });
      if (data.error) throw new Error(data.error);
      update(data.state);
      return data.result;
    } catch (e) {
      warn(e.message || String(e));
    } finally {
      loading("");
      lock.current = false;
    }
  }
  useEffect(() => {
    call("state", {}, "Starting local engine");
  }, []);
  useEffect(() => {
    if (toast) {
      const t = setTimeout(() => notify(""), 3800);
      return () => clearTimeout(t);
    }
  }, [toast]);
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth" });
  }, [thread, page]);
  useEffect(() => {
    if (pending) end.current?.scrollIntoView({block: "nearest"});
  }, [pending]);
  function go(name, labPrompt = "") {
    if (busy) return;
    if (name === "Model Lab") setLabDraft(labPrompt);
    setSeed("");
    setPinId(null);
    setPage(name);
    edit(null);
    warn("");
    notify("");
    if (name === "Settings") {
      call("models", {}, "Checking Ollama").then(async (r) => {
        setModels(r?.models || []);
        const devices = await call("microphones", {}, "Checking microphones");
        setInputs(devices?.inputs || []);
      });
    }
  }
  function focus(text = "") {
    go("Assistant");
    type(text);
    requestAnimationFrame(() => input.current?.focus());
  }
  function resetChat() {
    attach(null);
    setThread([]);
    setSaved(null);
    setBranches([]);
    setTemporary(false);
    setStyle("Standard");
  }
  function fresh() {
    if (!busy) {
      resetChat();
      focus();
    }
  }
  function rememberView() {
    setBranches(old => [...old, {thread, draft, saved, temporary, style, attachment}]);
  }
  function backToOriginal() {
    const prior = branches.at(-1);
    setBranches(old => old.slice(0,-1));
    setThread(prior.thread);
    attach(prior.attachment);
    setTemporary(prior.temporary);
    setSaved(prior.saved);
    setStyle(prior.style);
    focus(prior.draft);
  }
  function openChat(data) {
    if (thread.length || draft) rememberView();
    attach(null);
    setTemporary(false);
    setSaved({id:data.id, revision:data.revision});
    setStyle(data.style);
    setThread(data.turns.map(({text, answer, model}) =>
      ({text, r:{chat:true, text:answer, model}})));
    focus();
  }
  async function saveChat(copy=false) {
    if (temporary) return;
    const turns = thread.filter(t=>t.r.chat).map(({text,r}) =>
      ({text, answer:r.text, model:r.model}));
    const result = await call("chat_save", {...(copy ? {} : saved), turns, style}, "Saving chat");
    if (result) {
      setSaved({id:result.id, revision:result.revision});
      notify("Typed chat saved locally");
    }
  }
  function fork(turn, mode) {
    const prefix = thread.slice(0, thread.indexOf(turn) + (mode === "branch" ? 1 : 0));
    rememberView();
    setSaved(null);
    setThread(prefix);
    focus(mode === "edit" ? turn.text : "");
    if (mode === "retry") send(turn.text, "command", {text:turn.text, replyOnly:true}, prefix);
  }
  useEffect(() => {
    const shortcut = (e) => {
      if (e.key === "Escape") {
        edit(null);
        review(null);
      }
      if (e.ctrlKey && e.key === "k" && !busy) {
        e.preventDefault();
        focus(draft);
      }
      if (e.ctrlKey && e.key === "n" && !busy) {
        e.preventDefault();
        fresh();
      }
    };
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, [busy, draft]);
  function invalidate() {
    setThread((old) =>
      old.map((t) => (t.r?.plan ? { ...t, r: { ...t.r, expired: true } } : t)),
    );
  }
  function recentChat(turns=thread) {
    return turns.filter(turn => turn.r.chat).slice(-3)
      .map(turn => [turn.text, turn.r.text]);
  }
  async function send(text = draft, action = "command", args = { text }, context=thread) {
    if (!text.trim() || busy) return;
    go("Assistant");
    type("");
    if (action === "apply" || action === "preview" || /^organize/i.test(text))
      invalidate();
    let updates;
    if (action === "command") {
      const Channel = window.__TAURI__.core.Channel;
      if (Channel && state.model) {
        updates = new Channel();
        updates.onmessage = partial => setPending(old=>old ? {...old,partial} : null);
        setPending({text,partial:""});
      }
      args = {
        ...args,
        history: recentChat(context),
        attachment,
        private: temporary,
        web: web && !temporary && !attachment,
        style,
        stream: !!updates,
      };
    }
    const r = await call(
      action,
      args,
      action === "apply" ? "Moving files" : "Thinking",
      updates,
    );
    if (updates) {
      updates.onmessage = () => {};
      setPending(null);
    }
    if (r) {
      setThread((old) => [...old, { text, r }]);
      found(null);
      filter("");
    } else if (action === "command") type(text);
    requestAnimationFrame(() => input.current?.focus());
  }
  async function scan(action) {
    const r = await call(
      action,
      {},
      action === "choose" ? "Choose a local folder" : "Indexing documents",
    );
    if (r?.text) {
      filter("");
      found(null);
      resetChat();
      notify(r.text);
      setPage("Files");
    }
  }
  async function capture() {
    review(null);
    const r = await call("capture", {}, "Reading screen text");
    if (r?.screen)
      review({
        text: r.screen.slice(0, 5200),
        question: "Summarize what is on my screen.",
      });
  }
  const [level, setLevel] = useState(null);
  useEffect(() => {
    if (!busy.startsWith("Listening")) return;
    const timer = setInterval(() => {
      window.__TAURI__.core.invoke("request", { payload: { action: "voice_level" } })
        .then(setLevel).catch(() => setLevel(null));
    }, 150);
    return () => {
      clearInterval(timer);
      setLevel(null);
    };
  }, [busy]);
  function stopVoice() {
    return window.__TAURI__.core.invoke("request", { payload: { action: "stop_voice" } })
      .catch(error => warn(String(error)));
  }
  async function voice() {
    if (busy.startsWith("Listening")) return stopVoice();
    const r = await call("voice", { language, microphone }, "Listening…");
    if (r?.transcript) focus(r.transcript);
  }
  async function find(e) {
    e.preventDefault();
    if (!query.trim()) {
      found(null);
      return;
    }
    const r = await call("command", { text: "find " + query });
    if (r) found(r.hits || []);
  }
  async function save(e) {
    e.preventDefault();
    const data = new FormData(e.target),
      name = data.get("name"),
      steps = data
        .get("steps")
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean);
    if (await call("save", { name, steps, original: modal.name })) {
      edit(null);
      notify("Workflow saved");
    }
  }
  async function forget(id) {
    if (await call("forget", { id })) {
      resetChat();
      notify("Memory removed");
    }
  }
  const reveal = (path) => call("reveal", { path });
  const [elapsed, tick] = useState(0);
  useEffect(() => {
    tick(0);
    if (busy !== "Thinking") return;
    const timer = setInterval(() => tick((n) => n + 1), 1000);
    return () => clearInterval(timer);
  }, [busy]);
  const hero = !thread.length && !pending;
  const composer = (
    <div className="compose">
      {attachment && <div className="attached">
        <FileText/><span className="grow">{attachment.name} · {attachment.body.length} characters · Session only</span>
        <Icon label="Remove attachment" disabled={!!busy} onClick={()=>attach(null)}><X/></Icon>
      </div>}
      <textarea
        aria-label="Command"
        maxLength="3000"
        placeholder={temporary ? "Ask a private question…" : "Ask anything or give a command…"}
        value={draft}
        readOnly={!!busy}
        ref={input}
        onChange={(e) => type(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            send();
          }
        }}
      />
      <div className="tools">
        <Icon label="Attach a document to this chat" disabled={!!busy} onClick={async()=>{
          const file = await call("chat_attach", {}, "Choose a document");
          if (file?.body) attach(file);
        }}><Paperclip/></Icon>
        {!temporary && <>
        <Icon
          label="Choose a folder to index"
          disabled={!!busy}
          onClick={() => scan("choose")}
        >
          <Plus />
        </Icon>
        <Icon
          label="Read screen text"
          disabled={!!busy}
          onClick={() => review({})}
        >
          <ScanText />
        </Icon>
        <i />
        </>}
        <button
          className="model"
          title="Select local model"
          onClick={() => go("Settings")}
        >
          <Cpu />
          {state.model || "Local commands"}
          <ChevronDown />
        </button>
        <div className="grow" />
        {draft.trim() && !temporary && !attachment && <Icon label="Review this prompt in Model Lab"
          disabled={!!busy} onClick={() => go("Model Lab", draft)}>
          <Blocks />
        </Icon>}
        <Icon
          label={busy.startsWith("Listening") ? "Stop listening" : "Dictate a command, then review and send"}
          disabled={!!busy && !busy.startsWith("Listening")}
          onClick={voice}
        >
          {busy.startsWith("Listening") ? <AudioLines /> : <Mic />}
        </Icon>
        {pending?.partial ? <button className="send" title="Stop generating" aria-label="Stop generating"
          onClick={()=>window.__TAURI__.core.invoke("request",{payload:{action:"stop_reply"}})
            .catch(error=>warn(String(error)))}><Square/></button> : <button
          className="send"
          aria-label="Send command"
          disabled={!!busy || !draft.trim()}
          onClick={() => send()}
        >
          {busy ? <LoaderCircle className="spin" /> : <ArrowUp />}
        </button>}
      </div>
    </div>
  );
  return (
    <div className={"app " + (collapsed ? "collapse" : "")}>
      <aside>
        <div className="brand">
          <Mark />
          NeuralOS <small className="version">0.5</small>
        </div>
        <button className="new" onClick={fresh}>
          <Plus />
          New session<kbd aria-hidden="true">Ctrl N</kbd>
        </button>
        <nav>
          {Object.entries(nav).map(([name, I]) => (
            <button
              className={page === name ? "active" : ""}
              key={name}
              onClick={() => go(name)}
            >
              <I />
              {name}
            </button>
          ))}
        </nav>
        <div className="pinned">
          <h4>Quick launch</h4>
          {state.flows.slice(0, 4).map((f) => (
            <button
              key={f.name}
              onClick={() => send("Run " + f.name)}
              title={f.name}
            >
              <Zap />
              <span>{f.name}</span>
            </button>
          ))}
          <button
            onClick={() => {
              go("Workflows");
              edit({});
            }}
          >
            <Plus />
            Add workflow
          </button>
        </div>
        <div className="grow" />
        <button
          className={page === "Settings" ? "active" : ""}
          onClick={() => go("Settings")}
        >
          <Settings />
          Settings
        </button>
        <div className="machine">
          <span>
            <Monitor />
          </span>
          <div>
            <b>This computer</b>
            <small>{state.files.length} files indexed</small>
          </div>
        </div>
      </aside>
      <main>
        <header>
          <Icon label="Toggle sidebar" onClick={() => collapse(!collapsed)}>
            <PanelLeft />
          </Icon>
          <i />
          {page}
          <div className="grow" />
          {busy && (
            <span className="busy">
              <LoaderCircle className="spin" />
              {busy.startsWith("Listening") && (
                <button className="secondary" onClick={stopVoice}>
                  Stop
                </button>
              )}
              {busy.startsWith("Listening") && level !== null &&
                <meter aria-label="Microphone input" style={{width: 55}} max="100" value={level} />}
              {busy.startsWith("Listening") && level === null ? "Starting mic…" : busy === "Thinking" && elapsed > 1
                ? "Working locally · " + elapsed + "s"
                : busy}
            </span>
          )}
          {wake !== "off" && (
            <button
              className="listen"
              onClick={toggleWake}
              title="Stop listening"
            >
              <Radio />
              {wake === "starting" ? "Starting" : "Listening"}
            </button>
          )}
          <Icon
            label={dark ? "Light mode" : "Dark mode"}
            onClick={() => theme(!dark)}
          >
            {dark ? <Sun /> : <Moon />}
          </Icon>
          <Icon
            label="Hide to system tray"
            onClick={() => {
              desktop("hide").catch((e) => warn(String(e)));
            }}
          >
            <ArrowDownToLine />
          </Icon>
          <button className="status" onClick={() => go("Settings")}>
            <em />
            {page === "Assistant" && web && !temporary && !attachment ? "Web enabled" : page === "Model Lab" && state.lab?.cloud ? "Cloud by approval" : "Local mode"}
          </button>
        </header>
        {error && (
          <div className="alert" role="alert">
            <CircleAlert />
            {error}
            {!state.folder && (
              <button onClick={() => call("state")}>Retry</button>
            )}
            <Icon label="Dismiss" onClick={() => warn("")}>
              <X />
            </Icon>
          </div>
        )}
        {toast && (
          <div className="toast" role="status">
            {toast}
          </div>
        )}
        {page === "Assistant" ? (
          <>
            <section className={"assistant " + (hero ? "hero" : "chat")}>
              {hero ? (
                <>
                  <Orb busy={!!busy} />
                  <h1>
                    {busy === "Thinking" && elapsed > 4
                      ? "Working on your request…"
                        : "How can I help today?"}
                  </h1>
                </>
              ) : (
                <div className="messages">
                  <div className="inner">
                    {thread.map(({ text, r }, i) => (
                      <div className="turn" key={i}>
                        <div className="question">{text}</div>
                        <div className="answer">
                          <Mark />
                          <Response
                            r={r}
                            reveal={reveal}
                            apply={(selection) =>
                              send("Apply selected moves", "apply", {
                                selection,
                              })
                            }
                          />
                        </div>
                        {r.chat && <div className="turn-tools">
                          <CopyText text={r.text} label="Copy reply"/>
                          <button disabled={!!busy} onClick={()=>fork(thread[i],"retry")}><RotateCcw/>Retry</button>
                          <button disabled={!!busy} onClick={()=>fork(thread[i],"edit")}><PenLine/>Edit prompt</button>
                          <button disabled={!!busy} onClick={()=>fork(thread[i],"branch")}><GitBranch/>Branch</button>
                          <small>{r.model}</small>
                        </div>}
                        {r.chat && !temporary && (
                          <button
                            className="track-chat"
                            disabled={!!busy}
                            onClick={() => {
                              go("Rewind");
                              setSeed(text.slice(0, 300));
                            }}
                          >
                            <History /> Track this question with files
                          </button>
                        )}
                        {r.proposed && (
                          <div className="proposal group">
                            <ol>
                              {r.proposed.map((step, i) => (
                                <li key={i}>{step}</li>
                              ))}
                            </ol>
                            <p>
                              Review each step. Open launches an app. Ask uses
                              the previous results.
                            </p>
                            <div className="line">
                              <button
                                className="secondary"
                                onClick={() => edit({ steps: r.proposed })}
                              >
                                <PenLine />
                                Edit and save
                              </button>
                              <button
                                className="primary"
                                disabled={!!busy}
                                onClick={() =>
                                  send("Run approved steps", "execute", {
                                    steps: r.proposed,
                                  })
                                }
                              >
                                <Play />
                                Run these steps
                              </button>
                            </div>
                          </div>
                        )}
                      </div>
                    ))}
                    {pending && <div className="turn">
                      <div className="question">{pending.text}</div>
                      <div className="answer">
                        <Mark/>
                        <div className="response prose">{pending.partial || "Thinking…"}</div>
                      </div>
                    </div>}
                    <div ref={end} />
                  </div>
                </div>
              )}
              <div className="box">
                <div className="chat-options">
                  {!temporary && !attachment && <button aria-pressed={web} disabled={!!busy}
                    title="Send the current question to public web search" onClick={()=>{
                      setWeb(!web); localStorage.webSearch = web ? "off" : "on";
                    }}><Search/>Web {web ? "on" : "off"}</button>}
                  <select aria-label="Answer style" value={style} disabled={!!busy}
                    onChange={e=>setStyle(e.target.value)}>
                    {["Standard","Brief","Tutor","Developer","Detailed"].map(s=><option key={s}>{s}</option>)}
                  </select>
                  {branches.length>0 && <button disabled={!!busy} onClick={backToOriginal}><Undo2/>Back to original</button>}
                  <div className="grow"/>
                  {!thread.length && !pending && <button aria-pressed={temporary} disabled={!!busy}
                    title="No memory or saved chats" onClick={()=>setTemporary(!temporary)}><Ghost/>Temporary</button>}
                  {temporary && <small>Memory off · Chat only</small>}
                  {!temporary && thread.some(turn=>turn.r.chat) && <>
                    <button disabled={!!busy} title="Save typed questions and replies locally" onClick={()=>saveChat()}>
                      <Bookmark/>{saved ? "Update chat" : "Save chat"}
                    </button>
                    {saved && <button disabled={!!busy} onClick={()=>saveChat(true)}>Save copy</button>}
                  </>}
                </div>
                {composer}
                {hero && !temporary && !attachment ? (
                  <div className="actions">
                    {[
                      [FolderSearch, "Find files", () => go("Files"), "amber"],
                      [
                        FolderTree,
                        "Organize",
                        () => send("Organize files"),
                        "blue",
                      ],
                      [
                        WandSparkles,
                        "Plan a workflow",
                        () => focus("Plan "),
                        "violet",
                      ],
                      [Brain, "Remember", () => focus("Remember "), "pink"],
                    ].map(([I, label, fn, color]) => (
                      <button key={label} onClick={fn}>
                        <I className={color} />
                        {label}
                      </button>
                    ))}
                  </div>
                ) : (
                  <div className="hint">
                    Enter to send &nbsp; · &nbsp; Shift + Enter for a new line
                  </div>
                )}
              </div>
              {hero && !temporary && !attachment && (
                <div className="suggest">
                  <button
                    onClick={() =>
                      send(state.sample ? examples[0] : examples[2])
                    }
                  >
                    <Sparkles />
                    Try “{state.sample ? examples[0] : examples[2]}”
                    <ArrowRight />
                  </button>
                </div>
              )}
            </section>
          </>
        ) : (
          <section className="scroll">
            <div
              className={
                page === "Second Brain"
                  ? "content atlas"
                  : page === "Rewind"
                    ? "content rewind"
                    : "content"
              }
            >
              {page === "Saved chats" && (
                <Conversations call={call} busy={!!busy} openChat={openChat} notify={notify}
                  onDelete={id=>{
                    if(saved?.id===id) resetChat();
                    else setBranches(old=>old.filter(item=>item.saved?.id!==id));
                  }}/>
              )}
              {page === "Model Lab" && state.lab && (
                <ModelLab initial={labDraft} lab={state.lab} call={call} busy={!!busy} />
              )}
              {page === "College" && state.college && (
                <College state={state} busy={!!busy} call={call} reveal={reveal} go={go} />
              )}
              {page === "Second Brain" && state.folder && (
                <MapView
                  call={call}
                  busy={!!busy}
                  reveal={reveal}
                  go={go}
                  openPin={(id) => {
                    go("Rewind");
                    setPinId(id);
                  }}
                />
              )}
              {page === "Rewind" && state.folder && (
                <Rewind
                  state={state}
                  busy={busy}
                  call={call}
                  notify={notify}
                  go={go}
                  reveal={reveal}
                  seed={seed}
                  pinId={pinId}
                />
              )}
              {page === "Files" && (
                <>
                  <Title
                    title="Files"
                    sub="Search the selected folder by meaning or keyword."
                  >
                    <button className="primary" onClick={() => scan("choose")}>
                      <FolderOpen />
                      Choose folder
                    </button>
                  </Title>
                  <div className="group">
                    <div className="row">
                      <Folder />
                      <div className="grow">
                        <b>
                          {state.sample ? "Sample documents" : "Indexed folder"}{" "}
                          · {state.files.length} files
                        </b>
                        <small>{state.folder}</small>
                      </div>
                      <Icon label="Refresh index" onClick={() => scan("scan")}>
                        <RefreshCw />
                      </Icon>
                    </div>
                    <p>
                      Up to 200 local TXT, MD, CSV, DOCX and PDF files.
                      Switching folders replaces the index and clears this
                      session.
                    </p>
                    <div className="line">
                      <button
                        className="secondary"
                        onClick={() => send("Organize files")}
                      >
                        <FolderTree />
                        Organize files
                      </button>
                      {state.undo && (
                        <button
                          className="secondary"
                          onClick={() =>
                            send("Undo last moves", "preview", { undo: true })
                          }
                        >
                          <Undo2 />
                          Undo last moves
                        </button>
                      )}
                      {!state.sample && (
                        <button
                          className="link"
                          onClick={() => scan("example")}
                        >
                          Use sample folder
                        </button>
                      )}
                    </div>
                    {state.notice && <p>{state.notice}</p>}
                  </div>
                  <form className="search" onSubmit={find}>
                    <Search />
                    <input
                      placeholder="Search by meaning, e.g. dinner ideas"
                      value={query}
                      onChange={(e) => {
                        filter(e.target.value);
                        found(null);
                      }}
                    />
                    {query && (
                      <Icon
                        label="Clear search"
                        onClick={() => {
                          filter("");
                          found(null);
                        }}
                      >
                        <X />
                      </Icon>
                    )}
                    <button className="secondary">Search</button>
                  </form>
                  {(hits || state.files.map((path) => ({ path }))).map(
                    (item) => (
                      <File item={item} key={item.path} reveal={reveal} />
                    ),
                  )}
                  {(hits || state.files).length === 0 && (
                    <p>
                      No matching documents. Try a different search or folder.
                    </p>
                  )}
                </>
              )}
              {page === "Workflows" && (
                <>
                  <Title
                    title="Workflows"
                    sub="Run a sequence of commands by name."
                  >
                    <button className="primary" onClick={() => edit({})}>
                      <Plus />
                      New workflow
                    </button>
                  </Title>
                  <button className="designer" onClick={() => focus("Plan ")}>
                    <WandSparkles />
                    <span>
                      <b>Plan with AI</b>
                      <small>
                        Describe your goal, review the steps, then run or save
                        them.
                      </small>
                    </span>
                    <ArrowRight />
                  </button>
                  {state.flows.map((f) => (
                    <div className="group" key={f.name}>
                      <div className="row">
                        <Blocks />
                        <b className="grow">{f.name}</b>
                        <Icon label={"Edit " + f.name} onClick={() => edit(f)}>
                          <PenLine />
                        </Icon>
                        <Icon
                          label={"Delete " + f.name}
                          onClick={() => edit({ ...f, remove: true })}
                        >
                          <Trash2 />
                        </Icon>
                        <button
                          className="secondary"
                          onClick={() => send("Run " + f.name)}
                        >
                          <Play />
                          Run
                        </button>
                      </div>
                      <ol>
                        {f.steps.map((s, i) => (
                          <li key={i}>{s}</li>
                        ))}
                      </ol>
                    </div>
                  ))}
                  <p>
                    Try “Run Project brief” in the assistant. The first four
                    workflows appear in Quick launch.
                  </p>
                </>
              )}
              {page === "Memory" && (
                <>
                  <Title
                    title="Memory"
                    sub="Review what NeuralOS remembers across sessions."
                  />
                  <div className="group">
                    <label>
                      <input type="checkbox" checked={!!state.autoMemory} disabled={!!busy}
                        onChange={(e) => call("autoMemory", { enabled: e.target.checked })} />
                      Automatically remember chats and preferences
                    </label>
                    <p>Save short excerpts from new AI exchanges or preferences like “I prefer short replies”. Turning this off stops new saves. Saved memories still inform replies until deleted.</p>
                  </div>
                  <form
                    className="search"
                    onSubmit={async (e) => {
                      e.preventDefault();
                      if (
                        memory.trim() &&
                        (await call("command", {
                          text: "remember " + memory.trim(),
                        }))
                      )
                        write("");
                    }}
                  >
                    <Brain />
                    <input
                      value={memory}
                      onChange={(e) => write(e.target.value)}
                      maxLength="1000"
                      placeholder="I prefer morning meetings"
                    />
                    <button disabled={!memory.trim()} className="primary">
                      Save memory
                    </button>
                  </form>
                  {state.facts.map((n) => (
                    <div className="row divider" key={n.id}>
                      <Brain />
                      <div className="grow"><small>{n.kind || "Saved manually"}</small><br />{n.body}</div>
                      <Icon
                        label="Forget this memory"
                        onClick={() => forget(n.id)}
                      >
                        <Trash2 />
                      </Icon>
                    </div>
                  ))}
                  {!state.facts.length && (
                    <div className="group">
                      <b>No saved memories</b>
                      <p>
                        Add a fact above, then try “Recall my meeting
                        preferences”. Relevant memories also accompany questions
                        sent to your selected Ollama model.
                      </p>
                    </div>
                  )}
                  <p>
                    Saved locally in SQLite. Removing a memory also clears this
                    session.
                  </p>
                </>
              )}
              {page === "Settings" && (
                <>
                  <Title
                    title="Settings"
                    sub="Manage how NeuralOS works on this PC."
                  />
                  <div className="group">
                    <div className="row">
                      <Monitor />
                      <b className="grow">Desktop</b>
                      <button
                        className="secondary"
                        onClick={() => theme(!dark)}
                      >
                        {dark ? <Sun /> : <Moon />}
                        {dark ? "Light mode" : "Dark mode"}
                      </button>
                    </div>
                    <p>
                      {hotkey
                        ? "Press Ctrl + Alt + M from any app to bring NeuralOS forward."
                        : "Ctrl + Alt + M is unavailable. Another app may be using it."}{" "}
                      Use the down arrow in the header to hide to the system
                      tray. Closing the window quits NeuralOS.
                    </p>
                  </div>
                  <div className="group">
                    <div className="row">
                      <Mic />
                      <b className="grow">Dictation microphone</b>
                      <select aria-label="Dictation microphone" value={microphone}
                        onChange={(event) => {
                          setMicrophone(event.target.value);
                          localStorage.setItem("microphone", event.target.value);
                        }}>
                        <option value="">Windows default</option>
                        {microphone && !inputs.includes(microphone) && <option value={microphone}>Unavailable</option>}
                        {inputs.map(name => <option key={name}>{name}</option>)}
                      </select>
                    </div>
                    <div className="row">
                      <b className="grow">Dictation language</b>
                      <select aria-label="Dictation language" value={language}
                        onChange={(event) => {
                          setLanguage(event.target.value);
                          localStorage.setItem("dictationLanguage", event.target.value);
                        }}>
                        <option value="en">English</option>
                        <option value="hi">हिन्दी</option>
                      </select>
                    </div>
                  </div>
                  <div className="group">
                    <div className="row">
                      <Radio />
                      <b className="grow">“Hey Neural”</b>
                      <button className="secondary" onClick={toggleWake}>
                        {wake === "off"
                          ? "Enable for this session"
                          : "Stop listening"}
                      </button>
                    </div>
                    <p>
                      When enabled, the local recognizer continuously listens
                      for the wake phrase, including in the tray. It brings the
                      assistant forward. Press the mic to dictate a command. No
                      audio is saved.
                    </p>
                  </div>
                  <div className="group">
                    <div className="row">
                      <Cpu />
                      <b className="grow">Assistant mode</b>
                      <Icon
                        label="Refresh Ollama models"
                        onClick={() => go("Settings")}
                      >
                        <RefreshCw />
                      </Icon>
                    </div>
                    <select
                      aria-label="Assistant mode"
                      value={state.model}
                      onChange={(e) => call("model", { model: e.target.value })}
                    >
                      <option value="">Local commands</option>
                      {state.model && !models.includes(state.model) && (
                        <option value={state.model}>
                          {state.model} (unavailable)
                        </option>
                      )}
                      {models.map((m) => (
                        <option key={m}>{m}</option>
                      ))}
                    </select>
                    <p>
                      {models.length
                        ? "Select a local chat model for general questions and Ask steps."
                        : "Bundled Ollama files are missing. Check the ai folder and refresh."}{" "}
                      Commands and MiniLM file search work independently.
                    </p>
                    <p>
                      The bundled Qwen model starts on demand. It uses your
                      question, up to three recent chat exchanges and related
                      saved memories on this PC. The first reply can take
                      longer.
                    </p>
                  </div>
                  <div className="group">
                    <div className="row">
                      <ShieldCheck />
                      <b>Local storage</b>
                    </div>
                    <p>
                      The index, document excerpts, memories and workflows are
                      stored unencrypted in the data folder next to
                      NeuralOS.exe. Session messages are kept in RAM. Voice uses
                      the bundled English Vosk model. Screen text is processed
                      locally and only shared with Qwen when you submit it.
                    </p>
                  </div>
                  <div className="group">
                    <div className="row">
                      <Command />
                      <b>Try a command</b>
                    </div>
                    {examples.map((s) => (
                      <button
                        key={s}
                        className="example"
                        onClick={() => focus(s)}
                      >
                        {s}
                        <ChevronRight />
                      </button>
                    ))}
                    <p>Supported apps: {state.apps.join(", ")}.</p>
                  </div>
                </>
              )}
            </div>
          </section>
        )}
      </main>
      {screen && (
        <div className="overlay">
          <form
            className="dialog"
            role="dialog"
            aria-modal="true"
            onSubmit={(e) => {
              e.preventDefault();
              if (screen.text === undefined) {
                capture();
                return;
              }
              const { text, question } = screen;
              review(null);
              send(question, "screen", { screen: text, question });
            }}
          >
            <div className="row">
              <h3 className="grow">
                {screen.text === undefined
                  ? "Read screen text"
                  : "Review screen text"}
              </h3>
              <Icon label="Dismiss screen" onClick={() => review(null)}>
                <X />
              </Icon>
            </div>
            {screen.text === undefined ? (
              <p>
                NeuralOS will briefly hide and read text on your primary display
                once. Hide sensitive information first. You can edit the text
                before asking Qwen. The screenshot stays in memory only.
              </p>
            ) : (
              <>
                <label>
                  Recognized text · up to 5,200 characters
                  <textarea
                    required
                    rows="7"
                    maxLength={5200}
                    value={screen.text}
                    onChange={(e) =>
                      review({ ...screen, text: e.target.value })
                    }
                  />
                </label>
                <label>
                  Question
                  <input
                    required
                    maxLength="400"
                    value={screen.question}
                    onChange={(e) =>
                      review({ ...screen, question: e.target.value })
                    }
                  />
                </label>
              </>
            )}
            <div className="line">
              <button
                type="button"
                className="secondary"
                onClick={() => review(null)}
              >
                Cancel
              </button>
              <button className="primary">
                {screen.text === undefined ? "Capture once" : "Ask locally"}
              </button>
            </div>
          </form>
        </div>
      )}
      {modal && (
        <div
          className="overlay"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) edit(null);
          }}
        >
          <form
            role="dialog"
            aria-modal="true"
            className="dialog"
            onSubmit={
              modal.remove
                ? async (e) => {
                    e.preventDefault();
                    if (await call("delete", { name: modal.name })) edit(null);
                  }
                : save
            }
          >
            <div className="row">
              <h3 className="grow">
                {modal.remove
                  ? "Delete " + modal.name + "?"
                  : modal.name
                    ? "Edit workflow"
                    : "New workflow"}
              </h3>
              <Icon label="Close dialog" onClick={() => edit(null)}>
                <X />
              </Icon>
            </div>
            {!modal.remove && (
              <>
                <label>
                  Name
                  <input
                    required
                    autoFocus
                    name="name"
                    placeholder="Morning routine"
                    maxLength={50}
                    defaultValue={modal.name}
                  />
                </label>
                <label>
                  Steps · one command per line
                  <textarea
                    required
                    rows="6"
                    name="steps"
                    defaultValue={modal.steps?.join("\n")}
                    placeholder={
                      "Open Notepad\nFind project notes\nRecall my priorities"
                    }
                  />
                </label>
                <p>
                  Up to 8 steps. Use Open, Find, Recall or Ask. Ask requires an
                  Ollama model and can use earlier results in the same workflow.
                </p>
              </>
            )}
            <div className="line">
              <button
                className="secondary"
                type="button"
                onClick={() => edit(null)}
              >
                Cancel
              </button>
              <button className="primary">
                {modal.remove ? "Delete" : "Save workflow"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
