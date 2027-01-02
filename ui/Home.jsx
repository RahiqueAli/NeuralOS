import React from "react";
import {PenTool,Code2,GraduationCap,Microscope,FileSearch,Lightbulb,ChevronRight,Home,Compass,Plus,Layers,UserRound,X} from "lucide-react";

const ideas=[
  [PenTool,"Write & Edit","Draft essays, refine tone, and polish your writing.","Help me write "],
  [Code2,"Code & Debug","Trace bugs, refactor code, and generate tests.","Help me debug this code:\n"],
  [GraduationCap,"Learn & Explain","Break down complex topics in simple terms.","Explain "],
  [Microscope,"Research","Explore a topic with a reference to read.","What is "],
  [FileSearch,"Documents","Find key passages in your text files.",null],
  [Lightbulb,"Brainstorm","Explore new directions and trade-offs.","Suggest five ideas for "]
];
export function Launchpad({state,go,open,focus,attach,generate,busy,hosted}){
  const last=state.recent?.[0],note=state.overview?.note,tasks=state.overview?.tasks||[];
  return <>
    <div className="launch-grid">{ideas.map(([I,label,desc,prompt],i)=>
      <button key={label} disabled={busy} onClick={()=>{
        if(!prompt)return attach();
        if([0,1,5].includes(i)&&!generate())return;
        focus(prompt);
      }}><b><I/>{label}</b><span>{desc}</span></button>)}</div>
    {hosted&&<div className="resume">
      <section><h3>Continue working<button disabled={busy} onClick={()=>go("History")}>View all</button></h3>
      <div className="resume-grid">
        <button disabled={busy} onClick={()=>last?open(last):go("Prompts")}>
          <small>{last?"Chat thread":"Prompt library"}</small><b>{last?.title||"Start with a template"}</b>
          <span>{last?(last.excerpt||"Resume this conversation."):"Save instructions you use often."}</span><ChevronRight/></button>
        <button disabled={busy} onClick={()=>go("Notes")}><small>Notes</small><b>{note||"Capture an idea"}</b><span>{note?"Return to your latest note.":"Keep your thoughts alongside your chats."}</span></button>
      </div></section>
      <section><h3>Daily overview</h3><div className="daily">
        <button disabled={busy} onClick={()=>go("Tasks")}><span>Open tasks</span><small>{state.counts?.task||0}</small></button>
        {tasks.length?tasks.map((t,i)=><button key={i} onClick={()=>go("Tasks")}><i/>{t}</button>):<button onClick={()=>go("Tasks")}><Plus/>Add a task</button>}
        <button disabled={busy} onClick={()=>go("Saved replies")}><span>Saved replies</span>{state.counts?.bookmark||0}</button>
      </div></section>
    </div>}
  </>;
}
export function MobileNav({go,fresh,profile,workspace,page}){
  return <div className="mobile-bar">
    {[[Home,"Home",()=>go("Assistant")],[Compass,"Discover",()=>go("Discover")],[Plus,"New chat",fresh],[Layers,"Workspace",workspace],[UserRound,"Profile",profile]].map(([I,label,click])=>
      <button key={label} aria-label={label} className={(label==="Home"?"Assistant":label)===page?"current":""} onClick={click}><I/>{label!=="New chat"&&label}</button>)}
  </div>
}
export function Sources({items,close}){
  return <section className="references"><h3>Context & sources<button aria-label="Close sources" onClick={close}><X/></button></h3>
    {items.map(({title,url,quote},i)=><article key={i}><small>{url?"Reference "+(i+1):quote?"Passage "+(i+1):"Attached file"}</small>
      <b>{title}</b>{quote&&<p>{quote.slice(0,250)}</p>}{/^https?:\/\//.test(url)&&<a href={url} target="_blank" rel="noreferrer">Open source ↗</a>}</article>)}
  </section>
}
