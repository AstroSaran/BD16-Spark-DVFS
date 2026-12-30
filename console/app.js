const glyphs={
 pulse:'M2 12h5l3-8 4 16 3-8h5',replay:'M3 10a9 9 0 1 1 2 8M3 4v6h6M11 8v8l6-4z',
 layers:'m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l4 2',
 help:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M9 9a3 3 0 1 1 4 3c-1 .5-1 1-1 2M12 17h.01',
 expand:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',fit:'M14 4h6v6M20 4l-7 7M4 14v6h6M4 20l7-7',
 sliders:'M3 7h4m4 0h10M3 17h10m4 0h4M7 5h4v4H7zM13 15h4v4h-4z',stop:'M5 5h14v14H5z',
 play:'M6 4v16l13-8z',pause:'M7 5h3v14H7zM14 5h3v14h-3z',close:'M5 5l14 14M19 5 5 19',
 network:'M9 3h6v5H9zM2 16h6v5H2zM16 16h6v5h-6zM12 8v4M5 16v-4h14v4',
 rotate:'M4 10a8 8 0 1 1 1 7M4 4v6h6',
 cpu:'M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3M19 9h3m-3 6h3',
 spark:'M10 3q0 9 8 10-8 0-8 9 0-9-8-9 8-1 8-10zM19 2v6M16 5h6',
 terminal:'M4 5l7 7-7 7M12 19h8',arrow:'M4 12h16m-6-6 6 6-6 6',
 download:'M12 3v11m-4-4 4 4 4-4M4 15v5h16v-5',speed:'M3 17a10 10 0 1 1 18 0M12 14l5-6M5 13h1M12 5v1M18 13h1',
 check:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l3 3 5-6',
 database:'M3 6a9 3.5 0 1 1 18 0 9 3.5 0 1 1-18 0M3 6v12a9 3.5 0 0 0 18 0V6M3 12a9 3.5 0 0 0 18 0'
};
function icon(id){return '<i><svg viewBox="0 0 24 24" fill="'+(['stop','pause','play'].includes(id)?'currentColor':'none')+'" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7" aria-hidden="true"><path d="'+glyphs[id]+'"/></svg></i>'}
document.querySelectorAll('[data-icon]').forEach(el=>el.outerHTML=icon(el.dataset.icon));
const fmt=(x,d=1)=>Number(x).toFixed(d),num=x=>Number(x).toLocaleString('en-US'),pct=x=>fmt(x)+'%',mono=x=>'<span class="mono">'+x+'</span>',
 short=n=>n>=1e9?fmt(n/1e9,2)+'B':n>=1e6?fmt(n/1e6,2)+'M':n>=1000?fmt(n/1000,1)+'K':fmt(n,0),
 label=x=>({InDegree:'In-degree count',CrossBlock:'Cross-block links'}[x]||x),
 clock=()=>new Date().toLocaleTimeString('en-GB',{hour12:false}),palette=['#ad92ff','#6ab4ff','#57dfba','#ffae73','#ee83c2','#e3d16a'],
 head=(title,cells)=>'<table><thead><tr>'+title.map(t=>'<th>'+t+'</th>').join('')+'</tr></thead><tbody>'+cells.join('')+'</tbody></table>',
 row=(values,attrs='')=>'<tr '+attrs+'>'+values.map(t=>'<td>'+t+'</td>').join('')+'</tr>',
 mean=xs=>xs.reduce((a,b)=>a+b,0)/Math.max(xs.length,1),percentile=(xs,v)=>xs.slice().sort((a,b)=>a-b)[Math.max(0,Math.ceil(v*xs.length)-1)]||0;
let run=null,board,historyRows=[],messageTimer,timerReplay,playIndex=0,sparkRequest=0;
const storageKey='bd16-live-2';
try{const a=JSON.parse(localStorage.getItem(storageKey)||'[]');if(Array.isArray(a))historyRows=a.filter(x=>x.rows&&x.job&&x.id).slice(0,12)}catch{}
function toast(s){$('notice').textContent=s;$('notice').hidden=false;clearTimeout(messageTimer);messageTimer=setTimeout(()=>$('notice').hidden=true,4000)}
function message(type,s){run.events.unshift([clock(),type,s]);run.events.length=Math.min(run.events.length,5);$('events').innerHTML=run.events.map(([t,k,s])=>'<div class="event">'+icon(k)+'<span>'+s+'</span><time>'+t+'</time></div>').join('')}
const esc=s=>String(s).replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
function select(id,items,v){const e=$(id);e.replaceChildren(...items.map(([k,t])=>new Option(t,k)));if(items.some(x=>x[0]==v))e.value=v}
function graphSmall(ys,i){
 if(ys.length<2)return '';
 ys=ys.slice(-24);let min=Math.min(...ys),range=Math.max(.0000001,Math.max(...ys)-min),c=palette[i];
 let points=ys.map((v,j)=>[100*j/(ys.length-1),range<.000001?20:35-31*(v-min)/range]);
 let d='M'+points.map(x=>x.join(',')).join(' L');
 return '<svg viewBox="0 0 102 42" preserveAspectRatio="none" class="sparkline"><defs><linearGradient id="line'+i+'" x1="0" y1="0" x2="0" y2="1"><stop stop-color="'+c+'" stop-opacity=".27"/><stop offset="1" stop-color="'+c+'" stop-opacity="0"/></linearGradient></defs><path d="'+d+' V42 H0Z" fill="url(#line'+i+')"/><path d="'+d+'" stroke="'+c+'" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" vector-effect="non-scaling-stroke" fill="none"/><circle cx="100" cy="'+points.at(-1)[1]+'" r="2.1" fill="'+c+'"/></svg>'
}
function stat(i,s,v,unit,hint,series=[],symbol=''){
 return '<div class="metric" style="--accent:'+palette[i]+'"><div class="name">'+icon(symbol||['speed','clock','check','database'][i])+s+'</div><div class="value">'+v+'<small>'+unit+'</small></div><div class="hint">'+hint+'</div>'+graphSmall(series,i)+'</div>'
}
function laneCount(){return run?(run.state==='Stopped'?0:run.active||run.rows.at(-1)?.slots||2):0}
function elapsed(r){return r.activeTime+(r.state==='Running'?performance.now()-r.since:0)}
function renderLanes(){
 const k=laneCount(),work=run.rows.at(-1)?.work||[],m=Math.max(.1,...work);
 $('workers').innerHTML=[0,1,2,3].map(i=>'<button aria-label="Worker '+(i+1)+' details"><div class="split"><span class="flex"><span class="led '+(i<k?'':'idle')+'"></span>W0'+(i+1)+'</span><span class="mono">'+(i>=k?'Idle':work[i]==null?'…':fmt(work[i])+' ms')+'</span></div><div class="track"><div style="width:'+(i<k&&work[i]!=null?work[i]*100/m:0)+'%"></div></div></button>').join('');
 [...$('workers').children].forEach((b,i)=>b.onclick=()=>board.inspect(i));
 board?.showLane()
}
function results(xs){
 return head(['Batch','Time','Workers','Edges','Latency','Deadline','Status','Output'],xs.map(x=>row([mono('#'+String(+x.id).padStart(3,'0')),esc(x.t),Number(x.slots),esc(num(+x.rows)),fmt(x.ms,2)+' ms',Number(x.target)+' ms',x.ok?'<span class="green">On time</span>':'<span class="orange">Late</span>',esc(x.detail)+(x.jobs?.length?' · Spark jobs '+esc(x.jobs.join(', ')):'')])) )
}
function drawChart(){
 const a=run.rows.slice(-36),w=Math.max(300,$('chart').clientWidth),h=$('chart').clientHeight||170,sw=w-62,sh=h-38;
 const peak=Math.max(...a.map(x=>Math.max(x.target,x.ms)),1)*1.1;
 let x=i=>48+sw*i/Math.max(9,a.length-1),y=v=>sh+9-sh*v/peak;
 let s='<defs><linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#a386ff" stop-opacity=".34"/><stop offset="1" stop-color="#a386ff" stop-opacity="0"/></linearGradient></defs>';
 for(let i=0;i<=4;i++){let v=peak*(1-i/4);s+='<path d="M48 '+y(v)+'h'+sw+'" stroke="#292b39" stroke-dasharray="3 4"/><text x="39" y="'+(y(v)+3)+'" text-anchor="end">'+fmt(v,0)+'</text>'}
 if(a.length){
 let line=a.map((v,i)=>x(i)+','+y(v.ms)).join(' '),target=a.map((v,i)=>x(i)+','+y(v.target)).join(' ');
 s+='<polygon points="48,'+y(0)+' '+line+' '+x(a.length-1)+','+y(0)+'" fill="url(#area)"/><polyline points="'+line+'" fill="none" stroke="#b398ff" stroke-linejoin="round" stroke-width="2"/><polyline points="'+target+'" fill="none" stroke="#ffb17e" stroke-width="1.6" stroke-dasharray="5 4"/>';
 a.forEach((r,i)=>{s+='<circle cx="'+x(i)+'" cy="'+y(r.ms)+'" r="'+(r.ok&&i!==a.length-1?1.8:3.6)+'" fill="'+(r.ok?'#c1aaff':'#ffad7d')+'"/>';if(i%Math.ceil(Math.max(10,a.length)/(w<480?5:9))===0)s+='<text x="'+x(i)+'" y="'+(h-5)+'" text-anchor="middle">#'+r.id+'</text>'})
 }
 const svg=$('latency');svg.setAttribute('viewBox','0 0 '+w+' '+h);svg.innerHTML='<g font-size="10" fill="#8b8fa9" font-family="monospace">'+s+'</g>';
 svg.onpointermove=e=>{if(!a.length)return;let i=Math.max(0,Math.min(a.length-1,Math.round((e.clientX-svg.getBoundingClientRect().left-48)/sw*Math.max(9,a.length-1))));$('tip').hidden=false;$('tip').style.left=Math.min(w-145,x(i))+'px';$('tip').textContent='#'+a[i].id+' · '+fmt(a[i].ms,2)+' / '+a[i].target+' ms'};
 svg.onpointerleave=()=>$('tip').hidden=true;
 const ys=run.rows.map(q=>q.ms);
 $('percentiles').innerHTML=['Median','P95','Peak'].map((k,i)=>'<span>'+k+' &nbsp;<b>'+(ys.length?fmt([percentile(ys,.5),percentile(ys,.95),Math.max(...ys)][i])+' ms':'—')+'</b></span>').join('')
}
const raceSequence=[2,4,2,4,4,2,2,4,4,2,2,4];
function showComparison(){
 if(!run?.race)return;
 const a=run.rows.slice(2),sets=[2,4].map(k=>a.filter(x=>x.slots===k)),med=sets.map(z=>percentile(z.map(x=>x.ms),.5)),n=a.length;
 const max=Math.max(.001,...med);
 let title=run.count<12?(run.state==='Stopped'?'Comparison stopped':'Comparing worker counts'):'Comparison complete';
 let outcome=n===10?(med[0]===med[1]?'Equal median latency.':(med[0]<med[1]?'Two':'Four')+' workers reduced median latency by '+pct(100*(1-Math.min(...med)/max))+'.'):'Two warm-ups excluded. '+n+' of 10 timed batches complete.';
 $('race').innerHTML='<div class="split"><h2>'+title+'</h2><span class="muted">'+outcome+'</span></div><div class="raceGrid">'+[2,4].map((k,i)=>'<div><div class="split"><span>'+k+' workers</span><span class="num">'+(sets[i].length?fmt(med[i],2)+' ms':'—')+'</span><span class="small">'+sets[i].filter(x=>x.ok).length+'/'+sets[i].length+' on time</span></div><div class="track"><div style="width:'+100*med[i]/max+'%"></div></div></div>').join('')+'</div>'
}
$('compare').onclick=()=>{
 const {job,n,engine,input}=run;
 start({job,n,engine,input,limit:12,race:true,target:+$('budget').value})
};
function metrics(){
 let a=run.rows,q=a.at(-1),n=run.count,rate=run.total*1000/Math.max(1,elapsed(run)),late=n-run.hits;
 $('stats').innerHTML=stat(0,'Throughput',n?short(rate):'—','edges/s','Including batch interval',a.map(x=>x.rate))+
 stat(1,'Batch latency',q?fmt(q.ms):'—','ms',q?'Last target '+q.target+' ms':'Waiting for batch 1',a.map(x=>x.ms))+
 stat(2,'Deadline hits',n?fmt(100*run.hits/n):'—','%',late+' late / '+n+' batches',a.map(x=>x.pct))+
 stat(3,'Edges processed',short(run.total),'',num(run.n)+' per batch',a.map(x=>x.id*x.rows));
 $('download').disabled=!n;$('results').innerHTML=n?results(a.slice(-8).reverse()):'<p style="padding:16px">Preparing the graph…</p>';
 renderLanes();drawChart()
}
function decision(r){
 const a=r.times[2],b=r.times[4],n=r.count,target=+$('budget').value;
 if(r.race)return [raceSequence[n]||2,'Paired worker test',n<2?'First warming up both worker counts.':'Alternating the order of each two- and four-worker pair. The target is fixed for all 12 batches.'];
 if(r.policy==='ml'&&a&&b&&D.priors?.[r.job]?.length){
  const p=D.priors[r.job].slice().sort((i,j)=>Math.abs(i.n-r.n)-Math.abs(j.n-r.n))[0],ratio=p.pair[0]/p.pair[1],weight=Math.min(.5,2/(n+1));
  let two=(1-weight)*a+weight*b*ratio,four=(1-weight)*b+weight*a/ratio;
  let chosen=two*(1+D.spec.guard)<=target||two<four?2:4;
  if(n%10===0)chosen=6-chosen;
  return [chosen,D.spec.name+' assist · '+fmt(weight*100,0)+'% prior',p.workload+' at '+short(p.n)+' edges. Local blend for 2 / 4 lanes is '+fmt(two)+' / '+fmt(four)+' ms. '+(n%10===0?'Probe batch.':'Experimental forecast.')];
 }
 if(r.policy!=='auto'&&r.policy!=='ml')return [+r.policy,'Manual allocation','The next batch is split into '+r.policy+' partitions. The deadline still determines whether it finishes on time.'];
 if(!a||!b)return [!a?2:4,'Calibrating workers','Measuring both pool sizes on the same input before choosing a worker count.'];
 const fit=a*1.15<=target,chosen=fit?2:(a<=b?2:4);
 if(n>0&&n%10===0)return [6-chosen,'Checking the alternative','One probe every ten batches keeps both timing estimates current.'];
 const why=fit?'Two workers fit the target with 15% headroom.':Math.min(a,b)>target?'Both estimates exceed the deadline. Choosing the faster pool.':'The faster pool protects the remaining time.';
 return [chosen,chosen===2?'Using two workers':'Using four workers',why+' Estimates for 2 / 4 workers are '+fmt(a)+' / '+fmt(b)+' ms.']
}
function plan(){
 let [slots,title,s]=decision(run);$('decisionTitle').textContent=title;$('reason').textContent=s;
 $('nextSlots').textContent=run.state==='Stopped'?'Finished':'Next · '+slots+' workers';
 $('budgetText').textContent=$('budget').value+' ms';const b=$('budget'),x=100*(b.value-b.min)/(b.max-b.min);
 b.style.background='linear-gradient(90deg,#ab8fff '+x+'%,#323347 '+x+'%)';
 Array.from($('policy').children).forEach(k=>k.classList.toggle('on',k.dataset.plan===run.policy))
}
function state(s){
 if(run.state==='Running')run.activeTime=elapsed(run);run.state=s;run.since=performance.now();
 $('status').textContent=s;$('status').classList.toggle('rest',s!=='Running');
 $('toggle').innerHTML=s==='Running'?icon('pause')+'Pause':icon('play')+(s==='Paused'?'Resume':'Run again');
 $('stop').disabled=s==='Stopped';
 const lock=!!run.race&&s!=='Stopped';
 $('compare').disabled=lock||run.busy;$('budget').disabled=lock;
 document.querySelectorAll('[data-plan]').forEach(x=>x.disabled=lock);
 $('phase').textContent=s+' · '+run.count+' batches';renderLanes();plan()
}
function snapshot(r){
 if(!r||!r.count)return;
 let entry={id:r.id,job:r.job,engine:r.engine,n:r.n,input:r.input?'Local file':'Generated',date:r.date,count:r.count,hits:r.hits,rows:r.rows.slice(-500)};
 historyRows=[entry,...historyRows.filter(x=>x.id!==r.id)].slice(0,12);
 try{localStorage.setItem(storageKey,JSON.stringify(historyRows))}catch{toast('History is available in this tab only. Export a CSV to keep it.')}
}
function stopRun(){
 if(!run||run.state==='Stopped')return;
 clearTimeout(run.timer);state('Stopped');run.pool?.close();run.active=0;if(run.race)showComparison();snapshot(run);message('stop','Run stopped after '+run.count+' batches');metrics()
}
function pause(){
 if(run.state!=='Running')return;
 clearTimeout(run.timer);state('Paused');message('pause','Paused at the next batch boundary')
}
function start(config){
 stopRun();
 run={...config,policy:config.policy||'auto',id:Date.now(),date:new Date().toLocaleString(),rows:[],events:[],count:0,hits:0,total:0,times:{},busy:false,active:0,activeTime:0,state:'Ready'};
 if(config.engine==='Browser')run.pool=new BrowserPool(config.n,config.input);
 let b=$('budget'),python=config.engine!=='Browser';b.min=python?50:5;b.max=python?8000:250;b.step=python?50:5;b.value=config.target??(python?config.engine==='Spark'?1500:500:35);
 $('minTime').textContent=b.min+' ms';$('maxTime').textContent=b.max+' ms';
 $('subtitle').innerHTML=[label(run.job),run.input?'Imported graph':'Generated graph',num(run.n)+' edges',run.limit?run.limit+' batches':'Manual stop'].join('<span>/</span>');
 $('liveTitle').textContent=({'Browser':'Browser benchmark','Spark':'Spark local[4] benchmark','Python':'Local Python benchmark'})[config.engine];
 $('scopeEngine').textContent=({'Browser':'Web Workers','Spark':'Local Spark','Python':'Python pool'})[config.engine];
 $('engineTag').textContent=config.engine==='Browser'?'Web Workers':config.engine==='Spark'?'Spark local[4]':'Python pool';
 $('race').hidden=!run.race;showComparison();
 state('Running');metrics();message('play','Started '+label(run.job)+' on '+run.engine);
 processBatch(run)
}
async function processBatch(r){
 if(r!==run||r.state!=='Running'||r.busy)return;
 r.busy=true;
 const [slots]=decision(r),target=+$('budget').value,begin=performance.now(),last=r.rows.at(-1);
 r.active=slots;renderLanes();
 $('phase').textContent='Computing batch '+(r.count+1);
 if(!last||last.slots!==slots)message('cpu','Assigned '+slots+' workers to batch '+(r.count+1));
 let progress;
 if(r.engine==='Spark')progress=setInterval(async()=>{try{
 let info=await (await fetch('/api/progress')).json();
 if(r===run&&r.busy&&r.state==='Running')$('phase').textContent=info.phase+(info.step?' '+info.step+'/'+info.total:'')+(info.stages?.length?' · stage '+info.stages[0][0]:'')
 }catch{}},550);
 try{
  let result=await (r.pool?r.pool.batch(r.job,slots):backendBatch(r,slots));
  if(r!==run||r.state==='Stopped')return;
  r.count++;r.total+=r.n;const ok=result.ms<=target;if(ok)r.hits++;
  r.times[slots]=r.times[slots]===undefined?result.ms:.68*r.times[slots]+.32*result.ms;
  r.rows.push({...result,id:r.count,t:clock(),ok,target,rate:r.total*1000/Math.max(1,elapsed(r)),pct:r.hits*100/r.count,policy:r.race?(r.count<=2?'warmup':'paired'):r.policy});
  if(r.rows.length>2000)r.rows.shift();
  r.active=0;
  if(r.state==='Running')$('phase').textContent='Batch '+r.count+' · '+(r.limit||'∞')+' total';
  message(ok?'check':'clock','#'+r.count+' · '+fmt(result.ms)+' ms · '+(ok?'On time':'Late by '+fmt(result.ms-target)+' ms'));
  if(r.count===1)message('database',result.detail);
  metrics();plan();
  if(r.race)showComparison();if(r.limit&&r.count>=r.limit){stopRun();return}
 }catch(e){
  if(r!==run||r.state==='Stopped')return;
  stopRun();message('help','Batch failed. Check the connection or input.');toast(e.message)
  }finally{r.busy=false;clearInterval(progress);if(run===r)$('compare').disabled=!!r.race&&r.state!=='Stopped'}
 if(r.state==='Running'&&r===run)r.timer=setTimeout(()=>processBatch(r),Math.max(20,+$('cadence').value-(performance.now()-begin)))
}
function download(a){
 let keys=['id','t','engine','job','rows','slots','policy','ms','target','ok','answer','detail','work','steps','cpu','jobs'];
 const enc=v=>'"'+String(v??'').replaceAll('"','""')+'"';
 let blob=new Blob([keys.join(',')+'\n'+a.rows.map(r=>keys.map(k=>enc(k==='job'?a.job:r[k])).join(',')).join('\n')],{type:'text/csv'});
 const el=document.createElement('a');el.href=URL.createObjectURL(blob);el.download='BD16_'+a.job+'_'+a.id+'.csv';el.click();setTimeout(()=>URL.revokeObjectURL(el.href),1500)
}
function archive(){
 $('archive').innerHTML=historyRows.map((r,i)=>'<article class="arch"><details><summary><div class="split"><b>'+esc(label(r.job))+' · '+esc(r.engine)+'</b><span class="muted">'+esc(r.date)+'</span><span>'+esc(num(r.n))+' edges · '+esc(r.count)+' batches</span><span class="green">'+pct(100*r.hits/r.count)+' on time</span></div></summary><div class="split"><p>Last '+r.rows.length+' recorded batches</p><button data-dl="'+i+'">Export CSV</button></div><div class="scroll"></div></details></article>').join('')||'<article class="inner">No saved runs. Take a snapshot or stop a live run to save it.</article>';
 Array.from($('archive').querySelectorAll('details')).forEach((el,i)=>{el.ontoggle=()=>{if(el.open)el.querySelector('.scroll').innerHTML=results(historyRows[i].rows.slice().reverse())};el.querySelector('button').onclick=()=>download(historyRows[i])})
}
const policies={Fixed:'Fixed',Size:'Sizing only',Joint:'Original joint',Margin:'Median + margin',Forecast:D.spec.forecast+' forecast',Selected:D.spec.name+' + '+fmt(D.spec.guard*100,0)+'%'};
const sets={Workers:'Two workers',Full:'Full graph',Later:'Later repeats',Unseen:'Unseen jobs'};
const values=()=>['split','workload','stride','repeat','beta','strategy'].map(k=>$(k).value);
$('filters').innerHTML=['Evaluation set','Workload','Edges','Repeat','Deadline','Policy'].map((v,i)=>'<label>'+v+'<select id="'+['split','workload','stride','repeat','beta','strategy'][i]+'"></select></label>').join('');
select('split',Object.keys(D.metadata).map(k=>[k,sets[k]]),'Workers');select('beta',['1.2','1.5','2.0'].map(x=>[x,x+'×']),'1.5');select('strategy',D.policies.map(k=>[k,policies[k]]),'Selected');
function filters(from=0){
 let items=D.metadata[$('split').value];
 if(from<=0)select('workload',[...new Set(items.map(x=>x[0]))].map(j=>[j,j]),'PageRank');
 if(from<=1)select('stride',items.filter(x=>x[0]==$('workload').value).map(x=>[x[1],num(Math.ceil(5105039/x[1]))]),10);
 if(from<=2)select('repeat',items.find(x=>x[0]==$('workload').value&&x[1]==$('stride').value)[2].map(n=>[n,'Run '+n]),$('repeat').value);
}
['split','workload','stride','repeat','beta','strategy'].forEach((k,i)=>$(k).onchange=()=>{filters(i);replay()});
function stopReplay(){clearInterval(timerReplay);timerReplay=null;$('play').innerHTML=icon('play')+'Play'}
async function replay(){
 stopReplay();const k=values(),here=++sparkRequest;let result=D.trials[k.join('|')];
 $('replayMode').textContent=D.connection?'Model inference + replay':'Offline simulation';
 if(!result){
  let query=new URLSearchParams(Object.fromEntries(['split','workload','stride','repeat','beta','policy'].map((key,i)=>[key,k[i]])));
  try{let resp=await fetch('/api/replay?'+query);if(!resp.ok)throw Error();result=await resp.json()}catch{toast('Cannot load the selected run. Open the standalone file to replay it offline.');return}
 }
 if(here!==sparkRequest)return;
 const [deadline,ref,stages]=result,steps=stages.map(s=>Object.fromEntries(s.map((x,i)=>[D.fields[i],x]))),last=steps.at(-1),energy=steps.reduce((a,s)=>a+s.stage_j,0);
 $('savedStats').innerHTML=stat(0,'Estimated energy',fmt(energy,2),'J','Fixed reference '+fmt(ref,2)+' J')+stat(1,'Replayed duration',fmt(last.elapsed_ms),'ms','Includes simulated switches')+stat(2,'Estimated saving',pct(100*(1-energy/ref)),'','Compared with fixed settings')+stat(3,'Deadline slack',fmt(last.slack_ms),'ms',last.slack_ms>=0?'Within budget':'Missed deadline');
 const records=D.summary.filter(x=>x.split===k[0]&&x.beta===k[4]);
 $('setLabel').textContent=records[0].n+' runs per policy · '+k[4]+'× deadline';
 $('comparison').innerHTML=head(['Policy','Mean J','Saved','Late'],records.map(x=>row([policies[x.policy],fmt(x.mean_j,2),pct(x.saving_pct),x.misses+'/'+x.n],'class="'+(x.policy===k[5]?'selected':'')+'" data-policy="'+x.policy+'"')));
 document.querySelectorAll('[data-policy]').forEach(b=>b.onclick=()=>{$('strategy').value=b.dataset.policy;replay()});
 function stage(idx){
  playIndex=idx;let s=steps[idx];
  $('timeline').innerHTML=steps.map((a,j)=>'<button class="'+(idx===j?'current':'')+'">S'+(j+1)+'<br><small>'+fmt(a.stage_ms,0)+' ms</small></button>').join('');
  [...$('timeline').children].forEach((b,j)=>b.onclick=()=>{stopReplay();stage(j)});
  $('stageInfo').innerHTML='<div class="stats">'+stat(0,'Cores',s.slots,'','Virtual allocation','', 'cpu')+stat(1,'Heap',s.heap_mib,'MiB','Modeled allocation')+stat(2,'Simulated speed',pct(s.f*100),'','Relative to reference')+stat(3,'Forecast',fmt(s.predicted_ms),'ms','Before time margin')+stat(0,'Measured',fmt(s.observed_ms),'ms','At reference speed')+stat(1,'Slack',fmt(s.slack_ms),'ms','After this stage')+'</div><div class="split"><span>Time used</span><span>'+fmt(s.elapsed_ms)+' / '+fmt(deadline)+' ms</span></div><div class="track"><div style="width:'+Math.min(100,s.elapsed_ms/deadline*100)+'%"></div></div><p>'+(s.fallback?'The fastest remaining path was selected because the reserved budget was too small.':'The chosen setting met the forecast budget.')+' Switching added '+fmt(s.change_ms)+' ms. The stage cost an estimated '+fmt(s.stage_j,2)+' J.</p>'
 }
 stage(0);$('play').disabled=steps.length<2;
 $('play').onclick=()=>{if(timerReplay)return stopReplay();if(playIndex===steps.length-1)stage(0);$('play').innerHTML=icon('pause')+'Pause';timerReplay=setInterval(()=>{stage(playIndex+1);if(playIndex===steps.length-1)stopReplay()},1200)}
}
function models(){
 $('runid').textContent='Run '+D.spec.run;
 $('modelStats').innerHTML=stat(0,'Optuna trials',D.train.trials,'','Grouped validation')+stat(1,'Training profiles',D.train.rows/5,'','Five repeats per profile')+stat(2,'Forecast winner',D.spec.forecast,'','Development loss')+stat(3,'Planner choice',D.spec.name,'','Margin '+pct(D.spec.guard*100));
 let keys=Object.keys(D.metadata);
 $('heat').innerHTML=head(['Model',...keys.map(x=>sets[x])],D.cv.map(r=>row([r.model,...keys.map(s=>{let v=D.scores.filter(x=>x.split===s),score=v.find(x=>x.model===r.model);return '<span class="'+(+score.wape_pct===Math.min(...v.map(x=>+x.wape_pct))?'green':'')+'">'+fmt(score.wape_pct,2)+'%</span>'})])));
 $('overhead').innerHTML=head(['Model','CV WAPE','MAE (ms)','Model bytes','µs / stage'],D.cv.map(r=>{let t=D.cost.find(x=>x.model===r.model);return row([r.model,pct(r.wape_pct),fmt(r.mae_ms,2),num(t.bytes),fmt(t.portable_us_per_stage,2)])}));
 $('method').textContent='The Spark study ranked policies by estimated energy relative to fixed settings, twice the miss fraction, grouped prediction loss and a small inference cost. Each of four folds held out one workload family. '+D.spec.name+' won that development comparison with a '+pct(D.spec.guard*100)+' time margin. Other policies can win on new workloads. The live console uses its own measurements because its execution engine differs from this benchmark.';
 const names=[...new Set(D.search.map(x=>x.model))],series=names.map(m=>{let b=Infinity;return D.search.filter(x=>x.model===m).map(x=>b=Math.min(b,+x.loss))}),lo=Math.min(...series.flat())-.002,hi=Math.max(...series.flat())+.002;
 let svg='<svg viewBox="0 0 440 222" font-size="11" fill="#a7a7bc">';
 for(let i=0;i<5;i++){let y=24+39*i;svg+='<path d="M46 '+y+'h376" stroke="#323349"/><text x="4" y="'+(y+3)+'">'+fmt(hi-i*(hi-lo)/4,3)+'</text>'}
 series.forEach((vs,i)=>{const pts=vs.map((v,j)=>(46+376*j/Math.max(1,vs.length-1))+','+(24+156*(hi-v)/(hi-lo)));svg+='<polyline points="'+pts.join(' ')+'" fill="none" stroke="'+palette[i]+'" stroke-width="2"/>'});
 $('curves').innerHTML=svg+'<text x="44" y="202">1</text><text x="224" y="202" text-anchor="middle">Trial</text><text x="425" y="202" text-anchor="end">'+series[0].length+'</text></svg><div class="flex">'+names.map((m,i)=>'<span style="color:'+palette[i]+'">● '+m+'</span>').join('')+'</div>'
}
function page(target){
 stopReplay();document.querySelectorAll('main>section').forEach(e=>e.hidden=e.id!==target);
 document.querySelectorAll('[data-page]').forEach(b=>b.classList.toggle('active',b.dataset.page===target));
 if(target==='yarn')showYarn();if(target==='replay')replay();if(target==='history')archive();if(target==='live')drawChart();
 window.scrollTo(0,0)
}
function cfg(){
 select('engine',[['Browser','Browser · Web Workers'],...(D.connection?[[D.connection.engine,D.connection.engine==='Spark'?'Apache Spark · local[4]':'Python · process pool']]:[])],run.engine);
 $('job').value=run.job;$('size').value=run.input?'510504':run.n;$('limit').value=run.limit;
 $('inputFile').value='';$('source').value=run.input?'file':'gen';$('fileError').textContent='';source();$('config').showModal()
}
function source(){
 const browser=$('engine').value==='Browser';
 if(!browser)$('source').value='gen';
 $('source').options[1].disabled=!browser;
 $('fileWrap').hidden=$('source').value!=='file';$('sizeWrap').hidden=!$('fileWrap').hidden;
 $('engineHint').textContent=browser?'Runs on this device. PageRank performs three iterations per batch.':$('engine').value==='Spark'?'Starts a local Spark session with four cores on demand. The first batch can take longer.':'Dispatches partitions to a local Python process pool. The first batch includes process startup.'
}
$('engine').onchange=$('source').onchange=source;
$('setup').onsubmit=async e=>{
 e.preventDefault();$('start').disabled=true;
 try{let input=$('source').value==='file'?await parseGraph($('inputFile').files[0]):null;
 if(!$('config').open)return;
 start({job:$('job').value,n:input?input.a.length:+$('size').value,engine:$('engine').value,limit:+$('limit').value,input});
 $('config').close()
 }catch(e){$('fileError').textContent=e.message}finally{$('start').disabled=false}
};
$('configure').onclick=$('settings').onclick=cfg;$('help').onclick=()=>$('guide').showModal();
document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>$(b.dataset.close).close());
document.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>page(b.dataset.page));
document.querySelectorAll('[data-plan]').forEach(b=>b.onclick=()=>{run.policy=b.dataset.plan;plan();message('sliders','Policy set to '+b.textContent.trim())});
$('budget').oninput=plan;$('budget').onchange=()=>message('clock','Target changed to '+$('budget').value+' ms');
$('cadence').onchange=()=>message('pulse','Batch interval set to '+$('cadence').value+' ms');
$('stop').onclick=stopRun;
$('toggle').onclick=()=>{
 if(run.state==='Running')pause();else if(run.state==='Paused'){state('Running');message('play','Resumed');processBatch(run)}
 else{let {job,n,engine,input,limit,policy}=run,target=$('budget').value;start({job,n,engine,input,limit:run.race?120:limit,target,policy})}
};
$('download').onclick=()=>download(run);$('seeAll').onclick=()=>{snapshot(run);page('history')};
$('saveRun').onclick=()=>{snapshot(run);archive();toast('Snapshot saved to this browser')};
async function full(el){try{if(document.fullscreenElement)await document.exitFullscreen();else await el.requestFullscreen()}catch{toast('Fullscreen is unavailable in this window.')}}
$('expand').onclick=()=>full(document.documentElement);$('wide').onclick=()=>full($('scene'));
$('connect').textContent=D.connection?D.connection.engine+' connected':'On device';
$('privacy').textContent=D.connection?'Local inference · Loopback only':'Local processing · No external requests';
window.onresize=()=>{if(run)drawChart()};window.onpagehide=()=>{if(run)snapshot(run)};
function drawDelays(){
 const rows=(D.transition||[]).filter(x=>Number(x.beta)===Number($('dbeta').value)&&x.policy===$('dpolicy').value&&x.mode===$('dmode').value);
 $('stress').hidden=!rows.length;
 if(!rows.length)return;
 $('delayResults').innerHTML='<table><thead><tr><th>Assumed resize</th><th>Estimated saving</th><th>Late jobs</th><th>Resizes</th></tr></thead><tbody>'+rows.map(x=>'<tr><td>'+num(x.cost_ms)+' ms</td><td style="color:var('+(x.estimated_saving_pct<0?'--orange':'--green')+')">'+fmt(x.estimated_saving_pct,2)+'%</td><td>'+x.misses+' / '+x.n+'</td><td>'+x.changes+'</td></tr>').join('')+'</tbody></table>';
 $('delayNote').textContent=$('dmode').value==='replanned'?'The planner sees each assumed cost before it acts. With zero resizes, any remaining saving comes from simulated frequency scaling.':'This counterfactual keeps the actions from the 2 ms run. Negative savings mean the added delay makes this plan more costly than fixed settings.';
}
$('openStudy').onclick=()=>page('replay');
for(const k of ['dbeta','dpolicy','dmode'])$(k).onchange=drawDelays;
drawDelays();filters();models();board=scene();start({job:'PageRank',n:510504,engine:'Browser',input:null,limit:120});

function showYarn(){
 const jobs=D.yarn||[];
 if(!jobs.length){$('yarn').textContent='No YARN application records installed.';return}
 const box=$('yShape');
 if(!box.options.length)jobs.forEach((t,i)=>box.add(new Option((t.partitions||[16,8,24]).join(' → '),i)));
 $('yPair').onchange=box.onchange=showYarn;
 const t=jobs[+box.value], n=+$('yPair').value;
 const pair=['fixed','sizing'].map(p=>t.jobs.find(j=>j.policy===p&&j.repeat===n));
 const width=Math.max(pair[0].deadline_ms,...pair.map(j=>j.wall_ms));
 const table=(el,cols,rows)=>{
   const table=document.createElement('table');
   for(const [i,r] of [cols,...rows].entries()){
     const tr=(i===0?table.createTHead():i===1?table.createTBody():table.tBodies[0]).insertRow();
     for(const cell of r){const td=document.createElement(i?'td':'th');td.textContent=cell;tr.append(td)}
   }
   $(el).replaceChildren(table)
 };
 $('yApp').textContent=t.app+'   ·   Deadline '+pair[0].deadline_ms.toFixed(1)+' ms';
 $('ySource').href='https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/'+Number(t.source_run);
 $('yTiming').replaceChildren();
 function inspect(a,b){
   $('yTiming').querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',x===b?'true':'false'));
   table('yReceipt',['Stage','Time (ms)','Participating container','Node','vcores','MiB','Result'],a.containers.map(id=>[a.id,a.elapsed.toFixed(2),id,...t.containers[id],a.value]));
 }
 for(const [i,j] of pair.entries()){
   const label=document.createElement('strong');
   label.textContent=(i?'Adaptive sizing':'Fixed large')+'   ·   '+j.wall_ms.toFixed(1)+' ms   ·   '+(j.late?'Late':'On time');
   const track=document.createElement('div');track.className='yTrack';
   j.actions.forEach((a,k)=>{
     const b=document.createElement('button');
     b.className=a.index?'yLarge':'ySmall';
     b.style.width=(a.elapsed/width*100)+'%';
     const full=(a.index?'L':'S')+' · '+Math.round(a.elapsed)+' ms';
     b.textContent=(a.elapsed/width*$('yTiming').clientWidth<110)?(a.index?'L':'S'):full;
     b.setAttribute('aria-label',full);
     b.title=['Find source block','Find target block','Count reverse edges'][k]+' · stage '+a.id+' · '+full;
     b.onclick=()=>inspect(a,b);track.appendChild(b);
   });
   $('yTiming').append(label,track)
 }
 $('yTiming').querySelectorAll('button')[4].click();
 const chosen=t.jobs.filter(j=>j.policy==='sizing'), actions=chosen.flatMap(j=>j.actions);
 $('ySummary').textContent='Across five adaptive tests, '+actions.filter(a=>!a.index).length+' of 15 stages used small executors. '+chosen.filter(j=>j.late).length+' jobs were late. S = 1 vcore, 1,024 MiB. L = 2 vcores, 1,536 MiB.';
 if(D.shuffle)showShuffle(table);
 table('yCold',['Stage','Profile','Action (ms)','Participants','Crossing edges'],D.alloc.experiments.map((a,i)=>[a.stage,['Small · first','Small · repeat','Large · first','Large · repeat','Small · return'][i],a.duration_ms.toFixed(2),a.containers.length,a.cut]));
}

function showShuffle(table){
 const trace=D.shuffle;
 $('dagPanel').hidden=false;
 $('dagSource').href='https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/'+Number(trace.source_run);
 const pair=$('dagPair'),path=$('dagPath');
 if(!pair.options.length)for(let n=1;n<=8;n++)pair.add(new Option('Pair '+n,n-1));
 const measured=trace.jobs.filter(x=>x.rep>=0);
 const ms=x=>Number(x).toLocaleString('en-US',{maximumFractionDigits:2})+' ms';
 const kib=x=>(x/1024).toFixed(1)+' KiB';
 function display(){
   const r=measured.find(x=>x.rep===Number(pair.value)&&x.path===path.value);
   const other=measured.find(x=>x.rep===r.rep&&x.path!==r.path);
   const peak=Math.max(...r.stages.map(s=>s.stage_ms));
   $('dagSummary').textContent='Job '+r.job+' · '+ms(r.wall_ms)+' · '+(r.late?'Late':'On time')+' against '+ms(trace.deadline_ms)+'. Paired '+other.path+' job '+other.job+' took '+ms(other.wall_ms)+'.';
   const zone=$('dagCards');
   zone.replaceChildren();
   for(const [i,s] of r.stages.entries()){
     const button=document.createElement('button');
     const title=document.createElement('strong'),label=document.createElement('span'),bar=document.createElement('i');
     title.textContent=['Count outgoing links','Group by out-degree','Collect histogram'][i];
     label.textContent='Stage '+s.stage+' · '+(r.path[i]==='L'?'Large':'Small')+' · '+ms(s.stage_ms);
     bar.style.width=100*s.stage_ms/peak+'%';
     button.append(title,label,bar);
     button.onclick=()=>{
        for(const b of zone.children)b.setAttribute('aria-pressed',String(button===b));
        $('dagDetail').textContent='Stage '+s.stage+' · '+kib(s.shuffle_read)+' shuffle read · '+kib(s.shuffle_write)+' shuffle written. The table lists the containers that ran tasks in this stage.';
        table('dagContainers',['Node','vcores','MiB','Tasks','Container'],Object.entries(s.tasks).map(([cid,n])=>[...trace.containers[cid],n,cid]));
     };
     zone.appendChild(button);
   }
   zone.children[1].click();
   const snapshots=r.allocated_mib==null?'':('Only nm2 processed this histogram in the recorded run. After the job, YARN reported '+r.allocated_vcores+' vcores and '+r.allocated_mib+' MiB for the application, including its master and idle executors. ');
   $('dagFoot').textContent=snapshots+'All '+trace.vertices_with_outgoing_edges.toLocaleString('en-US')+' source vertices were accounted for. Stage bars use listener timestamps relative to the longest stage. Job times also include driver work. These records contain no power readings.';
 }
 pair.onchange=path.onchange=display;
 display()
}
