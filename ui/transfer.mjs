// Parse text only. External chat IDs, instructions and tool state never reach storage.
export function readChat(input) {
  const root=Array.isArray(input) ? (input.length===1 ? input[0] : null) : input;
  const chat=root?.chat ?? root;
  if(!chat) throw Error("Choose a single conversation.");
  let turns=chat.turns;
  if(!turns){
    let messages=chat.messages;
    const history=chat.history;
    if(history?.currentId && history.messages){
      const seen=new Set();
      messages=[];
      for(let id=history.currentId;id;){
        const m=history.messages[id];
        if(!m || seen.has(id)) throw Error("Broken conversation branch.");
        seen.add(id);
        messages.push(m);
        id=m.parentId;
      }
      messages.reverse();
    }
    if(!Array.isArray(messages)) throw Error("Unsupported chat format.");
    turns=[];
    let question;
    for(const m of messages){
      if(m.role==="system") continue;
      if(m.role==="user" && question===undefined) question=m.content;
      else if(m.role==="assistant" && question!==undefined){
        turns.push({text:question,answer:m.content});
        question=undefined;
      } else throw Error("Only paired user and assistant text is supported.");
    }
    if(question!==undefined) throw Error("The last question has no answer.");
  }
  if(!Array.isArray(turns)||!turns.length||turns.length>500||
    turns.some(t=>![t?.text,t?.answer].every(v=>typeof v==="string"&&v.trim())))
    throw Error("Choose a chat with 1–500 complete text exchanges.");
  return {title:String(chat.title||root.title||turns[0].text).slice(0,75),
    turns:turns.map(({text,answer})=>({text,answer}))};
}
