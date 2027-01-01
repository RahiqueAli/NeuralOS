import assert from "node:assert/strict";
import {browserAnswer} from "./ui/browser-model.mjs";
let closed=0;
const api={create:async()=>({prompt:async q=>q,destroy(){closed++}})};
const args={text:"Follow up",style:"Brief",history:[["context","previous answer"]]};
assert.match((await browserAnswer(api,args,()=>{})).text,/previous answer/);
await assert.rejects(browserAnswer(api,{...args,attachment:[{text:"a".repeat(16001)}]},()=>{}));
assert.equal(closed,2);
import {readChat} from "./ui/transfer.mjs";
const history={currentId:"b",messages:{
  a:{role:"user",content:"Question"},
  b:{role:"assistant",content:"Chosen",parentId:"a"},
  c:{role:"assistant",content:"Alternative",parentId:"a"}
}};
const result=readChat([{chat:{title:"Example",history}}]);
assert.deepEqual(result,{title:"Example",turns:[{text:"Question",answer:"Chosen"}]});
assert.deepEqual(readChat(JSON.parse(JSON.stringify(result))),result);
history.messages.a.parentId="b";
assert.throws(()=>readChat({history}));
assert.throws(()=>readChat([result,result]));
assert.throws(()=>readChat({messages:[{role:"user",content:"Incomplete"}]}));
