// CPU work is isolated from chart painting. The same deterministic graph is used by all engines.
function graphThread(){
 let src,dst,vertices;
 function mix(x){x^=x>>>16;x=Math.imul(x,0x7feb352d);x^=x>>>15;x=Math.imul(x,0x846ca68b);return (x^(x>>>16))>>>0}
 onmessage=async ({data:q})=>{
  try{
   if(q.parse){
    const ids=new Map(),key=(k)=>{if(!ids.has(k)){if(ids.size>=250000)throw Error('The graph exceeds 250,000 nodes.');ids.set(k,ids.size)}return ids.get(k)};
    const a=new Uint32Array(2000000),b=new Uint32Array(2000000);
    let n=0,lineNo=0;
    for(let l of (await q.parse.text()).split(/\r?\n/)){
     lineNo++;l=l.trim();if(!l||l.startsWith('#'))continue;
     let pair=l.split(/\s*,\s*|\s+/);
     if(!n&&/^(source|src|from)$/i.test(pair[0]))continue;
     if(pair.length!==2||!pair.every(v=>/^\d+$/.test(v)&&Number.isSafeInteger(+v)))throw Error('Expected two non-negative integer IDs at row '+lineNo+'.');
     if(n>=2000000)throw Error('The graph exceeds two million edges.');
     a[n]=key(+pair[0]);b[n]=key(+pair[1]);n++
    }
    if(!n)throw Error('No edges found.');
    let x=a.slice(0,n),y=b.slice(0,n),names=Array.from(ids.keys());
    postMessage({a:x,b:y,names},[x.buffer,y.buffer]);return
   }
   if(q.init){
    vertices=q.vertices;src=q.a;dst=q.b;
    if(!src){
     src=new Uint32Array(q.end-q.begin);dst=new Uint32Array(src.length);
     for(let i=q.begin,j=0;i<q.end;i++,j++){src[j]=i%vertices;dst[j]=mix(i+37)%(i%5?vertices:64)}
    }
    postMessage({ready:true});return
   }
   const t=performance.now(),n=src.length;
   if(q.job==='CrossBlock'){
    let sum=0;
    for(let i=0;i<n;i++)if(Math.floor(src[i]*8/vertices)!==Math.floor(dst[i]*8/vertices))sum++;
    postMessage({sum,ms:performance.now()-t,n});return
   }
   const weights=q.weights,out=new Float64Array(vertices);
   if(weights){for(let i=0;i<n;i++)out[dst[i]]+=weights[src[i]]}
   else for(let i=0;i<n;i++)out[dst[i]]++;
   postMessage({out,ms:performance.now()-t,n},[out.buffer])
  }catch(e){postMessage({error:e.message})}
 }
}
const workerURL=URL.createObjectURL(new Blob(['('+graphThread.toString()+')()'],{type:'application/javascript'}));
function send(w,data,transfer=[]){
 return new Promise((resolve,reject)=>{
  w.onmessage=e=>e.data.error?reject(Error(e.data.error)):resolve(e.data);
  w.onerror=e=>reject(Error(e.message||'Worker unavailable. Open the saved file in Chrome or Edge.'));
  w.postMessage(data,transfer)
 })
}
async function parseGraph(file){
 if(!file)throw Error('Choose a CSV or TSV first.');
 if(file.size>40000000)throw Error('This file exceeds 40 MB.');
 const w=new Worker(workerURL);try{return await send(w,{parse:file})}finally{w.terminate()}
}
class BrowserPool{
 constructor(n,input){
  this.n=n;this.input=input;this.vertices=input?input.names.length:8192;
  this.workers=Array.from({length:4},()=>new Worker(workerURL));this.slots=0
 }
 async prepare(slots){
  if(this.slots===slots)return;
  const v=this.vertices,d=this.input;
  if(!this.degree){
   this.degree=new Uint32Array(v);
   if(d){for(const a of d.a)this.degree[a]++}
   else for(let i=0;i<v;i++)this.degree[i]=Math.floor(this.n/v)+(i<this.n%v?1:0)
  }
  await Promise.all(this.workers.slice(0,slots).map((w,k)=>{
   const begin=Math.floor(k*this.n/slots),end=Math.floor((k+1)*this.n/slots),a=d?.a.slice(begin,end),b=d?.b.slice(begin,end);
   return send(w,{init:true,vertices:v,begin,end,a,b},d?[a.buffer,b.buffer]:[])
  }));
  this.slots=slots
 }
 close(){this.workers.forEach(w=>w.terminate())}
 async batch(job,slots){
  await this.prepare(slots);
  let v=this.vertices,weights,rank,answer,detail,work=Array(slots).fill(0),steps=[],rounds=job==='PageRank'?3:1;
  const t=performance.now();
  if(job==='PageRank'){rank=new Float64Array(v).fill(1/v);weights=new Float64Array(v)}
  for(let k=0;k<rounds;k++){
   let start=performance.now(),lost=0;
   if(rank)for(let i=0;i<v;i++){if(this.degree[i])weights[i]=rank[i]/this.degree[i];else lost+=rank[i]}
   const a=await Promise.all(this.workers.slice(0,slots).map(w=>send(w,{job,weights})));
   if(a.reduce((sum,q)=>sum+q.n,0)!==this.n)throw Error('Partition size mismatch');
   a.forEach((x,i)=>work[i]+=x.ms);
   if(job==='CrossBlock'){
    answer=a.reduce((sum,x)=>sum+x.sum,0);
    detail=answer.toLocaleString('en-US')+' links cross blocks'
   }else{
    const out=a[0].out;
    for(let j=1;j<slots;j++)for(let i=0;i<v;i++)out[i]+=a[j].out[i];
    let total=0,top=0;
    for(let i=0;i<v;i++){
     if(rank)rank[i]=.15/v+.85*(out[i]+lost/v);
     total+=rank?rank[i]:out[i];
     if(rank?rank[i]>rank[top]:out[i]>out[top])top=i
    }
    if(!Number.isFinite(total)||Math.abs(total-(rank?1:this.n))>1e-6)throw Error('Graph result failed validation');
    answer=rank?(this.input?.names[top]??top):out[top];
    detail=rank?'Top node '+answer+' · mass '+total.toFixed(6):'Peak in-degree '+answer.toLocaleString('en-US')
   }
   steps.push(performance.now()-start)
  }
  return {ms:Math.max(.001,performance.now()-t),steps,work,detail,answer,rows:this.n,slots,engine:'Browser',jobs:[]}
 }
}
async function backendBatch(r,slots){
 let res=await fetch('/api/batch',{method:'POST',headers:{'Content-Type':'application/json','X-BD16':D.connection.key},body:JSON.stringify({n:r.n,job:r.job,slots})});
 const out=await res.json();if(!res.ok)throw Error(out.error||'Cannot run this batch. Restart the local server.');
 return out
}
