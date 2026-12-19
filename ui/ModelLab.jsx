import React, { useState } from "react";
import {
  ArrowRight,
  Check,
  Code2,
  GitCompare,
  Play,
  Route,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import "./lab.css";

const modes = [
  ["auto", "Auto route", Route, "Ask a question or describe a problem…"],
  ["compare", "Compare", GitCompare, "Ask the same question across models…"],
  ["code", "Generate JS", Code2, "Describe a JavaScript program…"],
  ["sandbox", "Sandbox", Play, "console.log(6 * 7)"],
];
const usd = (value) => "$" + value.toFixed(6);
const time = (ms) => (ms / 1000).toFixed(2) + "s";

function Plan({ plan }) {
  return (
    <>
      <div className="lab-line">
        <b>{plan.category}</b>
        <ArrowRight />
        {plan.targets
          .map((name) =>
            name === "OpenAI" ? "OpenAI · " + plan.remote.model : name,
          )
          .join(" + ")}
      </div>
      {plan.remote && (
        <p>
          One request to api.openai.com · estimated ceiling {usd(plan.reserve)}{" "}
          · cap {usd(plan.cap)}
        </p>
      )}
      {plan.tools.map(
        (step, i) => step.tool === "budget" && <p key={i}>{step.result}</p>,
      )}
      <small>
        {plan.version} · {plan.seconds}s budget
        {["auto", "code"].includes(plan.mode) && " · Up to one local fallback"}
        {plan.mode === "sandbox" &&
          " · QuickJS WebAssembly · 16 MiB · 1.5s execution limit"}
      </small>
      {plan.evidence.map((row, i) => (
        <blockquote key={i}>
          {row.quote}
          <small>
            {row.source} · characters {row.start + 1}–{row.end}
          </small>
        </blockquote>
      ))}
      {plan.system && (
        <details open={!!plan.remote}>
          <summary>Exact model instructions and input</summary>
          <pre>{plan.system + "\n\n" + plan.content}</pre>
        </details>
      )}
      {plan.mode === "sandbox" && (
        <>
          <pre>{plan.prompt}</pre>
          <details>
            <summary>Program changes</summary>
            <pre>{plan.diff || "Unchanged"}</pre>
          </details>
        </>
      )}
    </>
  );
}

export default function ModelLab({ initial, lab, call, busy }) {
  const [mode, setMode] = useState("auto");
  const [prompt, write] = useState(initial);
  const [ground, setGround] = useState(false);
  const [cloud, setCloud] = useState(false);
  const [cap, setCap] = useState("0.02");
  const [seconds, setSeconds] = useState("120");
  const [pending, review] = useState(null);
  const [run, show] = useState(null);
  const [before, baseline] = useState("");
  const [confirmDelete, deleting] = useState(false);
  const selected = modes.find((item) => item[0] === mode);

  function change(next, value = "") {
    setMode(next);
    write(value);
    baseline(value);
    show(null);
    review(null);
    deleting(false);
  }

  async function preview(event) {
    event.preventDefault();
    const request = await call(
      "lab_review",
      { mode, prompt, ground, cloud, cap, seconds, before },
      "Reviewing",
    );
    if (request) {
      show(null);
      review(request);
    }
  }

  async function approve() {
    const data = await call(
      "lab_approve",
      { ticket: pending.ticket },
      "Running",
    );
    review(null);
    if (!data) return;
    show(data);
    deleting(false);
  }

  async function replay() {
    const request = await call("lab_replay", { id: run.id });
    if (request) {
      review(request);
      show(null);
    }
  }

  return (
    <div className="lab">
      <div className="lab-line">
        <h1 className="grow">Model Lab</h1>
        <small>
          {lab.models.length} local models ·{" "}
          {lab.cloud ? lab.cloud.model : "Cloud off"}
        </small>
      </div>
      <section className="lab-stats">
        {[
          [lab.count, "Saved runs"],
          [lab.tokens.toLocaleString(), "Tokens"],
          [usd(lab.cost), "Estimated API spend"],
          [time(lab.p95), "p95 · last 100 runs"],
        ].map(([value, label]) => (
          <div key={label}>
            <b>{value}</b>
            <small>{label}</small>
          </div>
        ))}
      </section>
      {!pending && !run && (
        <form className="group" onSubmit={preview}>
          <div className="lab-modes">
            {modes.map(([key, label, Icon]) => (
              <button
                key={key}
                type="button"
                disabled={busy}
                aria-pressed={mode === key}
                onClick={() =>
                  change(
                    key,
                    mode === "sandbox" || key === "sandbox" ? "" : prompt,
                  )
                }
              >
                <Icon />
                {label}
              </button>
            ))}
          </div>
          <textarea
            aria-label="Lab input"
            disabled={busy}
            value={prompt}
            placeholder={selected[3]}
            maxLength={mode === "sandbox" ? 16000 : 3000}
            onChange={(event) => write(event.target.value)}
          />
          {mode !== "sandbox" && (
            <>
              <div className="lab-line">
                <label>
                  Time limit (s){" "}
                  <input
                    type="number"
                    min="1"
                    max="300"
                    required
                    value={seconds}
                    onChange={(e) => setSeconds(e.target.value)}
                  />
                </label>
                {mode !== "code" && (
                  <label>
                    <input
                      type="checkbox"
                      checked={ground}
                      onChange={(e) => setGround(e.target.checked)}
                    />
                    Use indexed evidence
                  </label>
                )}
              </div>
              {lab.cloud ? (
                <div className="lab-line">
                  <label>
                    <input
                      type="checkbox"
                      checked={cloud}
                      onChange={(e) => setCloud(e.target.checked)}
                    />
                    Allow cloud proposal
                  </label>
                  {cloud && (
                    <label>
                      USD per run{" "}
                      <input
                        type="number"
                        min="0"
                        max="10"
                        step="any"
                        required
                        value={cap}
                        onChange={(e) => setCap(e.target.value)}
                      />
                    </label>
                  )}
                </div>
              ) : (
                <details>
                  <summary>Enable frontier routing</summary>
                  <p>
                    Set OPENAI_API_KEY, NEURALOS_FRONTIER_MODEL,
                    NEURALOS_USD_INPUT and NEURALOS_USD_OUTPUT in your
                    environment. Use USD per million tokens and restart
                    NeuralOS.
                  </p>
                </details>
              )}
            </>
          )}
          <div className="lab-line">
            <small className="grow">
              {mode === "sandbox"
                ? "Use console.log for output. No network or files."
                : "Review the filtered request before running."}
            </small>
            <button className="primary" disabled={busy || !prompt.trim()}>
              Review request <ArrowRight />
            </button>
          </div>
        </form>
      )}
      {pending && (
        <section className="group">
          <div className="lab-line">
            <ShieldCheck />
            <h2>Review request</h2>
          </div>
          <Plan plan={pending.plan} />
          <p>
            Approving saves the filtered prompt, tool calls, results and diffs
            in the local SQLite trace.
          </p>
          <div className="lab-line">
            <button className="primary" disabled={busy} onClick={approve}>
              <Check />
              {pending.plan.remote
                ? "Approve API call & save trace"
                : "Run locally & save trace"}
            </button>
            <button
              className="secondary"
              disabled={busy}
              onClick={async () => {
                await call("lab_cancel", {ticket: pending.ticket});
                review(null);
              }}
            >
              Cancel
            </button>
          </div>
        </section>
      )}
      {run && (
        <>
          <div className="lab-line">
            <b className="grow">
              Run #{run.id} · {time(run.ms)} · {run.tokens} tokens ·{" "}
              {run.retryCount} retries
            </b>
            <button className="secondary" disabled={busy} onClick={replay}>
              Review replay
            </button>
            <button
              className="primary"
              disabled={busy}
              onClick={() => change(run.plan.mode)}
            >
              New run
            </button>
          </div>
          {run.verdict && <h3>{run.verdict}</h3>}
          <div className="lab-results">
            {run.calls.map((row, i) => (
              <article className="group" key={i}>
                <b>
                  {row.model === "OpenAI" ? run.plan.remote.model : row.model}
                </b>
                <small>
                  {time(row.ms)} · {row.input} in / {row.output} out ·{" "}
                  {row.billingUnknown ? "Billing unknown" : usd(row.cost)}
                </small>
                {row.grounding && (
                  <small>
                    {row.schema ? "Schema valid" : "Schema failed"} ·{" "}
                    {row.grounding}
                  </small>
                )}
                <pre>{row.error || row.answer}</pre>
                {row.quote && run.plan.evidence.length > 0 && <blockquote>{row.quote}</blockquote>}
                {row.diff && (
                  <details open={run.plan.mode === "compare"}>
                    <summary>Diff</summary>
                    <pre>{row.diff}</pre>
                  </details>
                )}
                {row.answer && run.plan.mode === "code" && (
                  <button
                    className="secondary"
                    onClick={() => change("sandbox", row.answer)}
                  >
                    Review in sandbox
                  </button>
                )}
              </article>
            ))}
          </div>
          <section className="group">
            <Plan plan={run.plan} />
            <details>
              <summary>Tool trace</summary>
              <pre>
                {JSON.stringify(
                  [
                    ...run.plan.tools.filter((t) => t.tool !== "judge"),
                    ...run.calls.map((row) => ({
                      tool: row.model,
                      ms: row.ms,
                      input: row.input,
                      output: row.output,
                      cost: row.cost,
                      error: row.error,
                    })),
                    ...run.plan.tools.filter((t) => t.tool === "judge"),
                  ],
                  null,
                  2,
                )}
              </pre>
            </details>
            {run.replayDiff !== undefined && (
              <details open>
                <summary>Replay changes</summary>
                <pre>{run.replayDiff || "Same output"}</pre>
              </details>
            )}
            <button
              className="secondary"
              disabled={busy}
              onClick={async () => {
                if (!confirmDelete) return deleting(true);
                if (await call("lab_delete", { id: run.id })) change("auto");
              }}
            >
              <Trash2 />
              {confirmDelete ? "Confirm deletion" : "Delete trace"}
            </button>
          </section>
        </>
      )}
      {!!lab.recent.length && !pending && (
        <section className="group">
          <h3>Recent traces</h3>
          {lab.recent.map((row) => (
            <button
              key={row.id}
              className="lab-trace"
              disabled={busy}
              onClick={async () => {
                const data = await call("lab_trace", { id: row.id });
                if (data) {
                  show(data);
                  deleting(false);
                }
              }}
            >
              <b>
                #{row.id} · {row.mode}
              </b>
              <small>{row.created} UTC</small>
              <small>
                {time(row.ms)} · {row.tokens} tokens
              </small>
              <ArrowRight />
            </button>
          ))}
        </section>
      )}
    </div>
  );
}
