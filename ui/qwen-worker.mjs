let pipelinePromise;
async function load(){
  const {pipeline,env}=await import("https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.7.6/dist/transformers.min.js");
  env.allowLocalModels=false;
  env.backends.onnx.wasm.numThreads=1;
  return pipeline("text-generation","onnx-community/Qwen2.5-0.5B-Instruct",{
    device:"wasm",dtype:"q8",revision:"22942cb7d7ba4cc81bb4673549ca4d4614469b5e",
    progress_callback(e){
      if(e.status==="progress" && e.file.endsWith(".onnx"))
        postMessage({progress:"Loading Qwen · "+Math.round(e.progress)+"%"});
    }
  });
}
self.onmessage=async ({data})=>{
  try{
    const generate=await (pipelinePromise??=load());
    postMessage({progress:"Writing with Qwen"});
    const messages=[{role:"system",content:"Give a useful best-effort answer. Label guesses and uncertain facts. Style: "+data.style}];
    for(const [q,a] of data.history.slice(-2)){
      messages.push({role:"user",content:q.slice(0,650)},{role:"assistant",content:a.slice(0,900)});
    }
    const notes=(data.attachment||[]).map(f=>f.text).join("\n");
    messages.push({role:"user",content:(notes?"Reference material:\n"+notes.slice(0,5000)+"\n\n":"")+data.text});
    const [out]=await generate(messages,{max_new_tokens:data.style==="Brief"?100:320,do_sample:false});
    const text=out.generated_text.at(-1).content.trim();
    if(!text)throw Error();
    postMessage({text});
  }catch{postMessage({failed:true})}
};
