'use strict';
if(location.hostname==='rahiqueali.github.io' && !new URLSearchParams(location.search).has('pocket')) location.replace('https://neuralos-rahique.onrender.com/');
const $ = id => document.getElementById(id);
const storageKey = 'neuralos.pocket.v1';
let chats = [], chat, temporary = false, mode = 'tools', notes = '', config = {}, pending;
try { chats = JSON.parse(localStorage.getItem(storageKey) || '[]'); } catch {}
function saveHistory() {
  try { localStorage.setItem(storageKey, JSON.stringify(chats)); }
  catch { $('notice').textContent = 'Storage unavailable or full. Changes may be lost.'; }
}
function element(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}
function draw() {
  $('welcome').hidden = !!chat.messages.length;
  const box = $('messages');
  box.replaceChildren();
  for (const m of chat.messages) {
    const row = element('article',m.content);
    row.className = m.role;
    if (m.role === 'assistant') row.prepend(element('b',m.label));
    if (m.source && /^https:\/\/en\.wikipedia\.org\//.test(m.source)) {
      const link = element('a','Read on Wikipedia ↗');
      link.href = m.source;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      row.append(element('br',''),link);
    }
    box.append(row);
  }
  if (pending) box.append(element('p','Looking into it…'));
  $('send').textContent = pending ? '■' : '↑';
  $('send').setAttribute('aria-label',pending ? 'Stop' : 'Send');
  box.parentElement.scrollTop = box.parentElement.scrollHeight;
}
function openChat(c, temp=false) {
  pending?.abort();
  pending = null;
  temporary = temp;
  $('temporary').setAttribute('aria-pressed',String(temp));
  chat = c || {messages:[]};
  $('query').value = '';
  $('query').style.height = '';
  $('drawer').close();
  draw();
}
$('fresh').onclick = () => openChat(null,temporary);
$('temporary').onclick = () => openChat(null,!temporary);
function list() {
  const filter = $('search').value.trim().toLowerCase();
  const box = $('list');
  box.replaceChildren();
  for (const c of chats) {
    if (!c.messages.some(m=>m.content.toLowerCase().includes(filter))) continue;
    const row = element('div',''), title = element('button',c.messages[0].content), del = element('button','×');
    row.className = 'row';
    title.onclick = () => openChat(c);
    del.setAttribute('aria-label','Delete chat');
    del.onclick = () => {
      chats = chats.filter(x=>x!==c);
      if (chat === c) openChat();
      saveHistory();
      list();
    };
    row.append(title,del);
    box.append(row);
  }
  if (!box.childElementCount) box.append(element('p','No matching chats'));
}
$('search').oninput = list;
$('history').onclick = () => { $('search').value=''; list(); $('drawer').showModal(); };
$('clear').onclick = () => {
  if (confirm('Delete all saved conversations?')) { chats=[]; openChat(); saveHistory(); }
};
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.parentElement.close());
function fields() {
  $('document').hidden = $('provider').value !== 'notes';
  $('remote').hidden = $('provider').value !== 'ai';
  $('info').hidden = $('provider').value !== 'tools';
}
$('provider').onchange = fields;
function preferences(value) {
  $('provider').value = value;
  fields();
  $('prefs').showModal();
}
$('settings').onclick = $('mode').onclick = () => preferences(mode);
$('notes').onclick = () => preferences('notes');
$('save').onclick = () => {
  const next = $('provider').value;
  if (next==='ai') {
    try {
      const url = new URL($('endpoint').value);
      if (url.protocol!=='https:' || url.username || url.password || !$('model').value.trim()) throw Error();
      config = {url:url.href,model:$('model').value.trim(),key:$('key').value.trim()};
    } catch { return alert('Enter a valid HTTPS endpoint and a model ID.'); }
  }
  if (next==='notes' && !$('passage').value.trim()) return $('passage').focus();
  notes = $('passage').value;
  if (mode!==next || next==='ai') openChat(null,temporary);
  mode = next;
  $('mode').textContent = '◉ '+$('provider').selectedOptions[0].text;
  $('notice').textContent = {tools:'Online questions go to Wikipedia or Open-Meteo.',notes:'Offline search · Only matching passages are shown.',ai:'Messages go to '+(config.url ? new URL(config.url).hostname : '')}[mode];
  $('hint').textContent = {tools:'Explore Wikipedia, calculate or search your notes.',notes:'Ask about a term in your pasted notes.',ai:'Chat with '+config.model}[mode];
  $('ideas').hidden = mode!=='tools';
  $('prefs').close();
};
function calculate(input) {
  const tokens = input.match(/\d*\.?\d+|[^\s]/g) || [];
  let pos=0;
  function expr(min=0) {
    const token = tokens[pos++];
    let n;
    if (token==='(') {
      n=expr();
      if(tokens[pos++]!==')') throw Error();
    } else if(token==='-' || token==='+') n=(token==='-'?-1:1)*expr(3);
    else if (/^\d*\.?\d+$/.test(token)) n=Number(token);
    else throw Error();
    while(pos<tokens.length) {
      const op=tokens[pos], priority={'+':1,'-':1,'*':2,'/':2}[op];
      if(!priority || priority<min) break;
      pos++;
      const r=expr(priority+1);
      n=op==='+'?n+r:op==='-'?n-r:op==='*'?n*r:n/r;
    }
    return n;
  }
  const result=expr();
  if(pos!==tokens.length || !Number.isFinite(result)) throw Error();
  return String(Number(result.toPrecision(14)));
}
async function answer(q,signal) {
  async function get(url,opts={}) {
    const res = await fetch(url,{...opts,signal,credentials:'omit',redirect:'error'});
    if(!res.ok) throw Error('Request failed ('+res.status+')');
    return res.json();
  }
  if(mode==='ai') {
    const headers={'Content-Type':'application/json'};
    if(config.key) headers.Authorization='Bearer '+config.key;
    const messages=chat.messages.filter(m=>!m.error).slice(-8).map(({role,content})=>({role,content}));
    const data=await get(config.url,{method:'POST',headers,body:JSON.stringify({model:config.model,messages})});
    const content=data.choices?.[0]?.message?.content;
    if(typeof content!=='string' || !content.trim()) throw Error();
    return {label:config.model,content};
  }
  if(mode==='notes') {
    const words=[...new Set(q.toLowerCase().match(/[\p{L}\d]+/gu))].filter(w=>!['what','is','a','the','when','where','in','are','my','of'].includes(w)).slice(0,24);
    const hits=notes.split(/\n+|[.!?]\s+/).map(s=>{
      const lower=s.toLowerCase();
      return {s,score:words.filter(w=>lower.includes(w)).length};
    }).filter(h=>h.score).sort((a,b)=>b.score-a.score).slice(0,3);
    return {label:'From your notes',content:hits.map(h=>h.s.slice(0,1200)).join('\n\n') || 'No matching passage. Try a keyword from your notes.'};
  }
  const query=q.replace(/^(what(?:'s| is| are)|who (?:is|was)|explain|calculate)\s+/i,'').replace(/\?+$/,'').trim();
  if (/^[\d\s()+*/.×÷-]+$/.test(query) && /\d/.test(query)) {
    try { return {label:'Calculator',content:calculate(query.replaceAll('×','*').replaceAll('÷','/'))}; }
    catch { return {label:'Calculator',content:'Check the expression and avoid dividing by zero.'}; }
  }
  if(/^(?:the )?(?:date|time|current time|time is it|today.s date)$/i.test(query)) return {label:'Device time',content:new Date().toLocaleString()};
  const city=query.match(/^(?:the )?(?:weather|temperature)(?: in| for)? (.+)$/i)?.[1];
  if(city) {
    const loc=(await get('https://geocoding-api.open-meteo.com/v1/search?count=1&name='+encodeURIComponent(city))).results?.[0];
    if(!loc) return {label:'Open-Meteo',content:'City not found. Try a nearby city.'};
    const {current:c}=await get('https://api.open-meteo.com/v1/forecast?current=temperature_2m,relative_humidity_2m,wind_speed_10m&timezone=auto&latitude='+loc.latitude+'&longitude='+loc.longitude);
    return {label:'Open-Meteo · '+c.time.replace('T',' '),content:loc.name+', '+loc.country+'\n'+c.temperature_2m+' °C · '+c.relative_humidity_2m+'% humidity · Wind '+c.wind_speed_10m+' km/h'};
  }
  const result=await get('https://en.wikipedia.org/w/api.php?action=query&origin=*&format=json&generator=search&gsrlimit=3&prop=extracts&exintro=1&explaintext=1&exlimit=3&gsrsearch='+encodeURIComponent(query.slice(0,250)));
  const page=Object.values(result.query?.pages || {}).sort((a,b)=>a.index-b.index).find(p=>p.extract);
  if(!page) return {label:'Wikipedia',content:'No matching article. Try a shorter topic or connect an AI server in Settings.'};
  return {label:page.title+' · Wikipedia (CC BY-SA)',content:page.extract.slice(0,1800),source:'https://en.wikipedia.org/?curid='+page.pageid};
}
async function ask(q) {
  if(pending) { pending.abort(); return; }
  if(!q) return;
  $('query').value='';
  $('query').style.height='';
  const request=pending=new AbortController();
  const timer=setTimeout(()=>request.abort(),60000);
  chat.messages.push({role:'user',content:q});
  draw();
  let reply;
  try { reply=await answer(q,request.signal); }
  catch {
    reply={label:'NeuralOS',error:true,content:request.signal.aborted?'Request stopped.':'Could not reach the service. Check your connection'+(mode==='ai'?', endpoint, key and browser access settings.':'. Math and notes work offline.')};
  } finally { clearTimeout(timer); }
  if(pending!==request) return;
  pending=null;
  chat.messages.push({role:'assistant',...reply});
  if(!temporary) {
    chats=[chat,...chats.filter(c=>c!==chat)];
    saveHistory();
  }
  draw();
}
$('composer').onsubmit=e=>{ e.preventDefault(); ask($('query').value.trim()); };
$('query').oninput=e=>{ e.target.style.height='auto'; e.target.style.height=e.target.scrollHeight+'px'; };
$('query').onkeydown=e=>{
  if(e.key==='Enter' && !e.shiftKey && !e.isComposing && !matchMedia('(pointer:coarse)').matches) {
    e.preventDefault(); ask(e.target.value.trim());
  }
};
document.querySelectorAll('[data-query]').forEach(b=>b.onclick=()=>ask(b.dataset.query));
openChat();
