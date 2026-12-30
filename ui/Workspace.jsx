import React,{useEffect,useState} from "react";
import {Image as Photo, Film, ArrowUpRight, RefreshCw, FolderOpen, Check, PencilLine, Plus, Trash2, Search, Cloud, Monitor} from "lucide-react";
import {FormattedReply, CopyText} from "./Conversations";
import "./workspace.css";

export function Create({call,busy}){
  const [mode,change]=useState("image"), [text,write]=useState(""), [seed,setSeed]=useState("");
  const [effect,setEffect]=useState("snow"), [items,show]=useState([]);
  useEffect(()=>{call("art_list").then(r=>show(r?.items||[]))},[]);
  async function generate(){
    const data=await call("art_create",{mode,prompt:text,seed,effect},mode==="image"?"Rendering image":"Rendering scenes");
    if(data)show([{...data.item,seed:data.seed},...items].slice(0,12));
  }
  return <div className="studio-panel">
    <h2>Create</h2>
    <p>Turn a description into a 512 × 512 image or a short silent film using SD-Turbo.</p>
    <div className="group">
      <div className="history-tabs">
        <button aria-pressed={mode==="image"} onClick={()=>change("image")} disabled={!!busy}><Photo/>Image</button>
        <button aria-pressed={mode==="video"} onClick={()=>change("video")} disabled={!!busy}><Film/>Motion video</button>
      </div>
      <textarea aria-label="Scene description" placeholder="A small lighthouse above a blue bay, soft evening light, gouache illustration" value={text} disabled={!!busy} maxLength={mode==="image"?550:1652} onChange={e=>write(e.target.value)}/>
      {mode==="video" && <p>One scene per line, up to three. Each scene lasts four seconds. Scenes blend together with the selected motion effect.</p>}
      <div className="row">
        {mode==="video" && <select aria-label="Motion" value={effect} onChange={e=>setEffect(e.target.value)}>
          <option value="snow">Falling snow</option><option value="embers">Rising embers</option><option value="none">Crossfade only</option>
        </select>}
        <input type="number" aria-label="Seed" min="0" max="2147483644" placeholder="Random seed" value={seed} onChange={e=>setSeed(e.target.value)}/>
        <div className="grow"/><button className="primary" disabled={!!busy||!text.trim()} onClick={generate}>
        {mode==="image"?"Generate image":"Render MP4"}</button>
      </div>
      <small>Creations stay in data/creations on this PC. The most recent twelve appear below.</small>
    </div>
    <div className="gallery">{items.map(item=><button key={item.id} disabled={!!busy} title={item.path}
      onClick={()=>call("art_open",{id:item.id},"Opening file")}>
      <img src={"data:image/jpeg;base64,"+item.preview} alt="Generated scene"/>
      <span>{item.ext===".mp4"?"Play video":"Open image"}{item.seed!==undefined && " · "+item.seed}<ArrowUpRight/></span>
    </button>)}</div>
  </div>
}

export function Research({call,busy,state}){
  const [goal,write]=useState(""), [queries,plan]=useState([]), [report,show]=useState(null);
  async function run(){
    if(!queries.length){
      const r=await call("agent_plan",{goal},"Planning searches");
      if(r)plan(r.queries);
    }else{
      const r=await call("agent_run",{goal,queries},"Checking files and writing report");
      if(r)show(r);
    }
  }
  return <div className="studio-panel">
    <h2>Research agent</h2>
    <p>Plan searches across your {state.files.length} indexed files. Review the plan before the agent reads matches and drafts a cited report.</p>
    <div className="group">
      <textarea aria-label="Research goal" maxLength={600} disabled={!!busy} value={goal} placeholder="Compare the milestones with the budget and flag missing costs." onChange={e=>{write(e.target.value);plan([]);show(null)}}/>
      {queries.map((q,i)=><div key={i} className="row"><Search/><input aria-label={"Search "+(i+1)} className="grow" value={q} disabled={!!busy} maxLength={120} onChange={e=>{plan(queries.map((v,j)=>i===j?e.target.value:v));show(null)}}/>
        <button aria-label="Remove search" disabled={!!busy} onClick={()=>{plan(queries.filter((_,j)=>i!==j));show(null)}}><Trash2/></button></div>)}
      <div className="row">
        {queries.length<4 && <button disabled={!!busy} onClick={()=>{plan([...queries,""]);show(null)}}><Plus/>Add search</button>}
        <div className="grow"/>
        <button className="primary" disabled={!!busy||!goal.trim()||queries.some(q=>!q.trim())} onClick={run}>{queries.length?"Run reviewed plan":"Plan research"}</button>
      </div>
    </div>
    {report && <div className="group"><FormattedReply text={report.text}/><CopyText text={report.text}/>
      {report.trace.map((t,i)=><p key={i}>{t.query} · {t.matches} matches</p>)}
      {report.sources.map((source,i)=><blockquote key={i}><b>[{i+1}] {source.name}</b><p>{source.quote}</p></blockquote>)}</div>}
  </div>
}

export function Desktop({call,busy}){
  const [windows,load]=useState([]), [target,select]=useState(null), [op,choose]=useState("left");
  const [sync,setSync]=useState(null);
  async function refresh(action="desktop_windows"){
    const r=await call(action,{target,op},"Checking windows");
    if(r){load(r.items);select(null)}
  }
  return <div className="studio-panel">
    <h2>Desktop & sync</h2>
    <p>Choose what NeuralOS can move or share.</p>
    <div className="group">
      <div className="row"><Monitor/><b className="grow">Window controls</b>
        <button disabled={!!busy} onClick={()=>refresh()}><RefreshCw/>List windows</button></div>
      <p>List visible windows on this PC, select one and apply a single action. Window titles stay on the device.</p>
      {windows.length>0 && <><select aria-label="Target window" value={target?.handle||""} onChange={e=>select(windows.find(w=>w.handle===Number(e.target.value)))}>
        <option value="">Select a window</option>{windows.map(w=><option key={w.handle} value={w.handle}>{w.title}</option>)}
      </select><div className="row"><select aria-label="Window action" value={op} onChange={e=>choose(e.target.value)}>
        {Object.entries({left:"Tile left",right:"Tile right",maximize:"Maximize",minimize:"Minimize",restore:"Restore",focus:"Bring forward"}).map(([k,v])=><option key={k} value={k}>{v}</option>)}
      </select><button className="primary" disabled={!target||!!busy} onClick={()=>refresh("desktop_control")}>Apply action</button></div></>}
    </div>
    <div className="group">
      <div className="row"><Cloud/><b>Conversation sync</b></div>
      <p>Choose a private OneDrive or other synced folder on both PCs. Sync exchanges unencrypted copies of all saved and archived conversations, including quoted content. Anyone with folder access can read or change them.</p>
      <p>Changed versions appear as separate chats. Deleting a chat here leaves previously synced copies in the folder and on other PCs.</p>
      <div className="row"><button className="secondary" disabled={!!busy} onClick={async()=>setSync(await call("sync_choose",{},"Previewing folder"))}><FolderOpen/>Preview folder</button></div>
      {sync?.path && <><p>{sync.path} · {sync.local} saved versions here · {sync.incoming} incoming</p>
        <button className="primary" disabled={!!busy} onClick={async()=>setSync(await call("sync_run",{path:sync.path},"Exchanging chat copies"))}>Sync chat copies now</button></>}
      {sync?.sent!==undefined && <p>Sent {sync.sent} · Imported {sync.imported} · Skipped {sync.skipped}</p>}
    </div>
  </div>
}

export function Learn({question,answer,call,notify,busy}){
  const [editing,edit]=useState(false),[value,write]=useState(answer.slice(0,6000));
  if(!editing)return <button disabled={!!busy} onClick={()=>edit(true)}><PencilLine/>Correct</button>
  return <div className="learn">
    <textarea aria-label="Correct answer" value={value} maxLength={6000} onChange={e=>write(e.target.value)}/>
    <small>Use this answer for matching questions. Manage corrections in Memory.</small>
    <div className="row"><button disabled={!!busy || !value.trim()} onClick={async()=>{
      if(await call("correction_save",{question,answer:value})){edit(false);notify("Correction saved")}
    }}><Check/>Save correction</button><button onClick={()=>edit(false)}>Cancel</button></div>
  </div>
}

export function Corrections({call,busy}){
  const [items,show]=useState(null);
  return <div className="group">
    <div className="row"><b className="grow">Learned answers</b>
      <button className="secondary" disabled={!!busy} onClick={async()=>show((await call("correction_list"))?.items)}>Review corrections</button></div>
    <p>Use Correct under an ordinary chat reply to teach NeuralOS an answer. Exact matches are reused in ordinary chat and kept separately from history.</p>
    {items?.length===0 && <p>No saved corrections yet.</p>}
    {items?.map(item=><div className="divider" key={item.question}><div className="grow"><b>{item.question}</b><p>{item.answer}</p></div>
      <button disabled={!!busy} onClick={async()=>show((await call("correction_delete",{question:item.question}))?.items)}><Trash2/>Forget</button></div>)}
  </div>
}
