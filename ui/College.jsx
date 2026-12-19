import React, { useState } from "react";
import { FolderOpen, Mic, ThumbsDown, ThumbsUp, FileText } from "lucide-react";

export default function College({ state, busy, call, reveal, go }) {
  const [draft, write] = useState("");
  const [language, choose] = useState("hi");
  const [turns, update] = useState([]);
  const stats = state.college;

  async function ask(event) {
    event.preventDefault();
    const question = draft.trim();
    if (!question || busy) return;
    const result = await call("college", { question }, "Checking college documents");
    if (result) {
      update([{ ...result, question, vote: 0 }, ...turns]);
      write("");
    }
  }

  async function dictate() {
    const result = await call("voice", { language, microphone: localStorage.getItem("microphone") || "" }, "Listening");
    if (result) write(result.transcript.slice(0, 500));
  }

  async function rate(turn, value) {
    const vote = turn.vote === value ? 0 : value;
    if (await call("vote", { id: turn.id, vote })) {
      update(turns.map(item => item.id === turn.id ? { ...item, vote } : item));
    }
  }

  return <div className="campus">
    <h1>College desk</h1>
    <p>Ask about syllabi, notices and past papers in English, Hindi, Bengali or Hinglish. Answers quote the original document.</p>
    <button className="row" onClick={() => go("Files")}>
      <FolderOpen /> {state.sample ? "Choose your college folder in Files" : state.files.length + " indexed files · Change folder"}
    </button>
    <form onSubmit={ask}>
      <div className="search">
        <input aria-label="College question" value={draft} disabled={busy} maxLength={500}
          placeholder="Semester exam kab hai?" onChange={event => write(event.target.value)} />
        <button className="primary" disabled={busy || !draft.trim()}>Ask</button>
      </div>
      <div className="row">
        <select aria-label="Dictation language" value={language} onChange={event => choose(event.target.value)}>
          <option value="hi">हिन्दी</option>
          <option value="en">English</option>
        </select>
        <button type="button" onClick={dictate} disabled={busy}><Mic /> Dictate</button>
      </div>
    </form>
    <div aria-live="polite">
      {turns.map(turn => <article key={turn.id} className="group">
        <b>{turn.question}</b>
        <p>{turn.text}</p>
        {turn.span && <small>Characters {turn.span[0] + 1}–{turn.span[1]} in normalized text · {turn.verified ? "Verified against file" : "Index only · Refresh files to verify"}</small>}
        {turn.source && <button className="row" onClick={() => reveal(turn.source)}>
          <FileText /> {turn.source}
        </button>}
        <div className="row">
          <small className="grow">{turn.tokens} tokens · {turn.ms} ms · ₹0 API cost</small>
          {[[1, ThumbsUp], [-1, ThumbsDown]].map(([value, Icon]) =>
            <button key={value} aria-label={value === 1 ? "Helpful" : "Unhelpful"}
              disabled={busy} aria-pressed={turn.vote === value} onClick={() => rate(turn, value)}>
              <Icon />
            </button>)}
        </div>
      </article>)}
    </div>
    <section className="group">
      <b>College usage · All sessions</b>
      <p>{stats.total} questions · {stats.tokens} tokens · {stats.ms} ms average · ₹0 API cost per query</p>
      <p>{stats.helpful} helpful · {stats.poor} unhelpful · {stats.blocked} blocked</p>
      <small>Ratings adjust source ranking for repeat questions. Limit of 10 questions per minute.</small>
    </section>
  </div>;
}
