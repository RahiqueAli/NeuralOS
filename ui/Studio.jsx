import React, {useEffect, useState, useRef} from "react";
import {Plus, ArrowUpRight, PenLine, Trash2, Volume2, Square} from "lucide-react";

export const examples = [
  ["Study coach","Teach me this topic in simple language. Give an example, then ask me three practice questions. Topic: "],
  ["Review code","Check this code for mistakes and edge cases. Explain each fix and write a test. Code:\n"],
  ["Polish my writing","Rewrite the following for clarity while keeping my tone and meaning:\n"],
  ["Compare options","Compare the following options in a table. Explain trade-offs and identify missing details:\n"],
];

export function Prompts({call,busy,focus}) {
  const [items,setItems]=useState([]);
  const [draft,edit]=useState(null);
  const [remove,confirm]=useState(null);
  async function refresh(action="chat_prompts",payload={}) {
    const data=await call(action,payload);
    if(data){setItems(data.items);edit(null);confirm(null)}
  }
  useEffect(()=>{refresh()},[]);
  return <div className="templates">
    <div className="title"><div><h2>Prompts</h2><p>Choose a starting point, then edit it before sending.</p></div>
      <button className="primary" disabled={!!busy} onClick={()=>edit({title:"",body:""})}><Plus/>New prompt</button>
    </div>
    {draft && <form className="group" onSubmit={e=>{e.preventDefault();refresh("chat_prompt_save",draft)}}>
      <input autoFocus required maxLength={75} aria-label="Prompt title" placeholder="Prompt title" value={draft.title}
        onChange={e=>edit({...draft,title:e.target.value})}/>
      <textarea required maxLength={3000} aria-label="Prompt text" placeholder="Write your reusable instructions…" value={draft.body}
        onChange={e=>edit({...draft,body:e.target.value})}/>
      <div className="row"><button className="primary" disabled={!!busy||!draft.title.trim()||!draft.body.trim()}>Save prompt</button>
        <button type="button" onClick={()=>edit(null)}>Cancel</button></div>
    </form>}
    {items.length>0 && <h4>My prompts</h4>}
    {items.map(item=><article key={item.id} className="group">
      <button className="prompt-body" onClick={()=>focus(item.body)}><b>{item.title}</b><ArrowUpRight/><p>{item.body}</p></button>
      <div className="turn-tools"><button onClick={()=>edit(item)}><PenLine/>Edit</button>
        {remove===item.id ? <><button disabled={!!busy} onClick={()=>refresh("chat_prompt_delete",{id:item.id})}>Confirm delete</button>
          <button onClick={()=>confirm(null)}>Cancel</button></> :
          <button onClick={()=>confirm(item.id)}><Trash2/>Delete</button>}</div>
    </article>)}
    <h4>Essentials</h4>
    {examples.map(([title,body])=><button key={title} className="group prompt-body" onClick={()=>focus(body)}>
      <b>{title}</b><ArrowUpRight/><p>{body}</p></button>)}
  </div>
}

export function Listen({text,notify}) {
  const [playing,set]=useState(false);
  const current=useRef(null);
  const synth=window.speechSynthesis;
  useEffect(()=>()=>{if(current.current) synth?.cancel()},[]);
  function toggle(){
    const voice=synth?.getVoices().find(v=>v.localService && v.lang.startsWith(navigator.language.split("-")[0]))
      || synth?.getVoices().find(v=>v.localService);
    if(!voice){notify("No local speech voice available. Check Windows speech settings.");return}
    synth.cancel();
    if(playing){set(false);current.current=null;return}
    const utterance=new SpeechSynthesisUtterance(text);
    current.current=utterance;
    utterance.voice=voice;
    utterance.onend=utterance.onerror=()=>{current.current=null;set(false)};
    synth.speak(utterance);
    set(true);
  }
  return <button onClick={toggle}>{playing?<Square/>:<Volume2/>}{playing?"Stop reading":"Read aloud"}</button>
}
