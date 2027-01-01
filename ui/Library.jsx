import React,{useEffect,useState} from "react";
import {Bookmark, NotebookPen, ListChecks, Plus, Timer, Play, Pause, RotateCcw, Search, ArrowUpRight, PenLine, Trash2} from "lucide-react";
import {CopyText,FormattedReply} from "./Conversations";
import "./library.css";

const sections=[
  ["Saved replies","bookmark",Bookmark,"Keep useful answers here. Click Save under a reply to keep a separate copy."],
  ["Notes","note",NotebookPen,"Capture an idea, then send it to the composer when you’re ready."],
  ["Tasks","task",ListChecks,"Track follow-ups from your chats. The sidebar counts unfinished tasks."]
];

export function LibraryLinks({page,go,counts={},busy}){
  return <nav className="library-links" aria-label="Personal workspace">
    <h4>My workspace</h4>
    {sections.map(([name,key,Icon])=><button key={key} disabled={busy} className={page===name?"active":""}
      onClick={()=>go(name)}><Icon/>{name}<small>{counts[key]||0}</small></button>)}
  </nav>
}

export function FocusTimer(){
  const [until,start]=useState(0);
  const [seconds,set]=useState(1500);
  useEffect(()=>{
    if(!until)return;
    function tick(){
      const left=Math.max(0,Math.ceil((until-Date.now())/1000));
      set(left);
      if(!left) start(0);
    }
    tick();
    const id=setInterval(tick,500);
    return ()=>clearInterval(id);
  },[until]);
  const pad=n=>String(n).padStart(2,"0");
  return <div className="focus-clock">
    <div><Timer/><b>{seconds?"Focus timer":"Session complete"}</b></div>
    <div><strong>{pad(Math.floor(seconds/60))}:{pad(seconds%60)}</strong>
      <button className="icon" title={until?"Pause timer":"Start timer"} aria-label={until?"Pause timer":"Start timer"}
        onClick={()=>start(until?0:Date.now()+(seconds||1500)*1000)}>{until?<Pause/>:<Play/>}</button>
      <button className="icon" title="Reset timer" aria-label="Reset timer" onClick={()=>{start(0);set(1500)}}><RotateCcw/></button>
    </div>
    <progress value={1500-seconds} max="1500" aria-label="Focus progress"/>
  </div>
}

export function LibraryPage({page,...props}){
  const section=sections.find(s=>s[0]===page);
  return section?<Collection key={page} section={section} {...props}/>:null;
}

function Collection({section:[name,kind,Icon,help],call,busy,focus,notify}){
  const [items,set]=useState([]),[draft,edit]=useState(null),[query,search]=useState("");
  async function refresh(action="library_list",fields={}){
    const r=await call(action,{...fields,kind});
    if(r){set(r.items);edit(null);if(action==="library_save")search("")}
  }
  useEffect(()=>{refresh()},[]);
  const shown=items.filter(i=>(i.title+" "+i.body).toLowerCase().includes(query.trim().toLowerCase()))
    .sort((a,b)=>Number(a.done)-Number(b.done));
  return <div className="personal">
    <h2><Icon/>{name}</h2><p>{help}</p>
    <div className="personal-row"><Search size={17}/>
      <input type="search" aria-label={"Search "+name} placeholder={"Search "+name.toLowerCase()} value={query} onChange={e=>search(e.target.value)}/>
      {kind!=="bookmark"&&<button className="primary" disabled={busy||!!draft} onClick={()=>edit({title:"",body:""})}><Plus size={16}/>New {kind}</button>}
    </div>
    {draft&&<form className="group" onSubmit={e=>{e.preventDefault();refresh("library_save",draft)}}>
      <input required autoFocus maxLength={150} aria-label="Title" placeholder={kind==="task"?"What needs doing?":"Note title"} value={draft.title} onChange={e=>edit({...draft,title:e.target.value})}/>
      <textarea rows={5} maxLength={12000} aria-label="Details" placeholder="Details (optional)" value={draft.body} onChange={e=>edit({...draft,body:e.target.value})}/>
      <div className="personal-row"><button className="primary" disabled={busy||!draft.title.trim()}>Save {kind}</button>
        <button type="button" onClick={()=>edit(null)}>Cancel</button></div>
    </form>}
    {!busy&&!draft&&!shown.length&&<p className="group">{query?"No matches.":kind==="bookmark"?"Saved copies stay here even if you delete the original chat.":"Create your first "+kind+" above."}</p>}
    {shown.map(item=><article key={item.id} className="group">
      <div className="personal-row">{kind==="task"&&<input aria-label={"Complete "+item.title} type="checkbox" checked={item.done} disabled={busy}
        onChange={()=>refresh("library_toggle",{id:item.id})}/>}
        <b className={item.done?"finished":""}>{item.title}</b></div>
      {kind==="bookmark"?<FormattedReply text={item.body}/>:item.body&&<p>{item.body}</p>}
      <div className="turn-tools">
        <CopyText text={item.body||item.title} label="Copy"/>
        <button disabled={busy} onClick={()=>focus(item.title.slice(0,3000))}><ArrowUpRight/>{kind==="bookmark"?"Ask again":"Use title in chat"}</button>
        {kind==="bookmark"?<button disabled={busy} onClick={async()=>{
          if(await call("library_save",{kind:"task",title:item.title.slice(0,150),body:item.body.slice(0,12000)}))notify("Added to Tasks")
        }}>Add to tasks</button>:<button disabled={busy||!!draft} onClick={()=>{edit(item);document.querySelector(".personal")?.scrollIntoView()}}><PenLine/>Edit</button>}
        <button disabled={busy||!!draft} onClick={()=>{if(confirm("Delete this "+kind+"?"))refresh("library_delete",{id:item.id})}}><Trash2/>Delete</button>
      </div>
    </article>)}
  </div>
}
