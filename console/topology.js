// Orthographic, drag-rotatable chip assembly. Cache the board between state changes.
function scene(){
 const cv=$('topology'),ctx=cv.getContext('2d'),off=document.createElement('canvas'),g=off.getContext('2d');
 let angle=.785,tilt=.425,drag=null,version='',picked=-1,prior=0,paths=[],lastFrame=0;
 let w,h,scale,co,si,dpr;
 const point=(x,z,y=0)=>[w/2+(x*co-z*si)*scale,h*.55+((x*si+z*co)*tilt-y*.91)*scale];
 const colors=['#6d75ff','#ad80ff','#69d6f6','#68e6c0'];
 const coords=[[-3.08,0],[0,-3.08],[0,3.08],[3.08,0]];
 $('nodeLabels').innerHTML=coords.map((_,i)=>'<button class="marker" aria-label="Inspect lane '+(i+1)+'"></button>').join('');
 const markers=[...$('nodeLabels').children];
 const pos=(p,y)=>point(p[0],p[1],y);
 function line(pts,col,size=1,close=false,fill=null){
  g.beginPath();pts.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y));if(close)g.closePath();if(fill){g.fillStyle=fill;g.fill()}if(col){g.lineWidth=size;g.strokeStyle=col;g.stroke()}
 }
 function glow(x,y,rx,ry,c){g.save();g.translate(x,y);g.scale(rx,ry);let grad=g.createRadialGradient(0,0,0,0,0,1);grad.addColorStop(0,c);grad.addColorStop(1,'transparent');g.fillStyle=grad;g.fillRect(-1,-1,2,2);g.restore()}
 function sq(x,z,r,Y){return [[-r,-r],[r,-r],[r,r],[-r,r]].map(([i,j])=>point(x+i,z+j,Y))}
 function chip(x,z,r,base,height,top,lit,dark,border){
  const a=sq(x,z,r,base),b=sq(x,z,r,base+height);
  for(let i=1;i<=2;i++){let j=(i+1)%4;line([a[i],a[j],b[j],b[i]],'#121324',.5,true,i===1?dark:lit)}
  let grad=g.createLinearGradient(b[3][0],b[3][1],b[1][0],b[1][1]);
  if(Array.isArray(top)){grad.addColorStop(0,top[0]);grad.addColorStop(1,top[1])}
  line(b,border,1,true,Array.isArray(top)?grad:top)
 }
 function pins(x,z,r,y,n,on){
  for(let k=0;k<n;k++){let p=(k-(n-1)/2)*1.75*r/n;
   for(let side of [1,-1]){
    let c=on?(k%4===0?'#bbaaff':'#6b658e'):'#514d69';
    line([point(x+p,z+side*r,y),point(x+p,z+side*(r+.095),y-.027)],c,scale*.018);
    line([point(x+side*r,z+p,y),point(x+side*(r+.095),z+p,y-.027)],c,scale*.018);
   }
  }
 }
 function unit(x,z,i){
  const on=i<laneCount(),accent=on?colors[i]:'#625f7c',r=.52;
  let [a,b]=point(x,z);glow(a,b,scale*1.15,scale*.47,on?accent+'44':'#0009');
  chip(x,z,.66,0,.055,'#27273c','#111329','#101123','#4a4464');
  chip(x,z,.585,.06,.08,'#333451','#292741','#141528',accent+'b0');
  pins(x,z,r,.145,10,on);
  chip(x,z,r,.16,.11,on?['#454761','#302f50']:'#2b2c3b','#34314e','#23213b',accent);
  chip(x,z,r-.02,.27,.034,accent,accent,accent,accent);
  chip(x,z,r-.02,.307,.085,on?['#383650','#292441']:'#232332','#373653','#201c32','#696487');
  chip(x,z,.388,.393,.024,on?['#5a537e','#362e57']:'#222435','#212033','#191828',accent+'ac');
  for(let u=-1;u<=1;u++)for(let v=-1;v<=1;v++){
   chip(x+u*.205,z+v*.205,.081,.42,.021,on?accent+((u+v+i)%3===0?'d5':'79'):'#424259','#37374a','#1a1c29',accent+'64')
  }
  let m=markers[i],offset=(x+z>0?.31:-.27)*scale;if(x+z<0)a+=Math.sign(a-w/2)*scale*1.08;
  m.style.left=Math.max(38,Math.min(w-38,a))+'px';m.style.top=Math.min(h-18,Math.max(12,b+offset))+'px';
  m.innerHTML='<span class="led '+(on?'':'idle')+'"></span>W0'+(i+1);m.style.borderColor=picked===i?'#dbd1ff':accent+'77';
 }
 function board(){
  g.clearRect(0,0,w,h);
  const [cx,cy]=point(0,0);
  glow(cx,cy,scale*3.1,scale*1.7,'#6029d845');
  for(let k=-19;k<=19;k++){
   let x=k*.39;
   line([point(x,-9),point(x,9)],'#625c9835',.6);
   line([point(-9,x),point(9,x)],'#625c9835',.6);
   for(let j=-17;j<=17;j++){let [a,b]=point(x,j*.39);g.fillStyle=(j+k)%4?'#7970b045':'#9c8be47a';g.fillRect(a-.7,b-.7,1.4,1.4)}
  }
  for(let t of [1.55,1.67,3.74,3.9]){
   g.setLineDash(t==1.55||t==3.74?[4,6]:[]);
   g.beginPath();g.ellipse(cx,cy,t*scale,t*scale*tilt,0,0,2*Math.PI);g.strokeStyle='#9d83ea36';g.lineWidth=.75;g.stroke()
  }g.setLineDash([]);
  paths=[];
  for(let i=0;i<4;i++){
   let [u,v]=coords[i].map(Math.sign),on=i<laneCount(),c=on?colors[i]:'#635d82';
   let pt=(x,z)=>point(u*x-v*z,v*x+u*z,.045);
   for(let j=-5;j<=5;j++){
    const a=j*.145,b=j*.08,d=1.49+.06*Math.abs(j);
    let z=[pt(1,a),pt(d,a),pt(d+Math.abs(b-a),b),pt(2.65,b)];
    line(z,c+(on?'b0':'70'),j%3===0?1.1:.69);
    if(on&&j%2===0)paths.push({z,c,j,i});
    line([pt(3.4,b),pt(4+Math.abs(a),b),pt(4.5+Math.abs(a),a*1.4),pt(7,a*1.4)],'#685b993f',.85);
    let [px,py]=pt(d,a);g.fillStyle=c;g.fillRect(px-1,py-1,2,2)
   }
   for(let j=0;j<7;j++)for(let sg of [-1,1]){
    let a=sg*(1.18+j*.1),b=2.3+j*.095;
    line([pt(.16,a),pt(b-1.3,a),pt(b-.43,a+sg*.87),pt(6.5,a+sg*.87)],'#8278b537',.85)
   }
  }
  [0,1].forEach(i=>unit(...coords[i],i));
  glow(cx,cy,1.95*scale,.94*scale,'#935aff9c');
  chip(0,0,1.22,.03,.055,['#3c3073','#2e2659'],'#21193e','#18152c','#7967c4');
  chip(0,0,1.12,.09,.10,'#433686','#342659','#231747','#a389fb');
  for(let j=0;j<3;j++){
    let y=.18+j*.126;
    chip(0,0,1.025,y,.037,'#9372ff','#9b7bff','#734bde','#a48bff');
    pins(0,0,1.012,y+.04,20,true);
    chip(0,0,1.04,y+.04,.082,['#6254a3','#3d306c'],'#4a3778','#281f56','#a288ff');
  }
  chip(0,0,1.015,.566,.09,['#8264e1','#463993'],'#7653db','#42318b','#bea3ff');
  chip(0,0,.924,.66,.063,['#b193ff','#6942e5'],'#9d76ff','#7047e6','#e1d2ff');
  chip(0,0,.835,.724,.035,['#8558f1','#5c30d1'],'#6531bf','#412287','#d1bdff');
  line(sq(0,0,.76,.76),'#cdb3ff94',.85,true);
  for(let m=0;m<4;m++){
    let d=sq(0,0,.875,.725)[m];g.beginPath();g.arc(...d,1.5,0,Math.PI*2);g.fillStyle='#f0ddff';g.fill()
  }
  const [tx,ty]=point(0,0,.779);glow(tx,ty,scale*.77,scale*.38,'#efd6ff45');
  g.save();g.translate(tx,ty);g.transform(co,si*tilt,-si,co*tilt,0,0);
  g.font='bold '+scale*.41+'px "Segoe UI",Arial';g.fillStyle='#fff';g.textAlign='center';g.textBaseline='middle';g.shadowColor='#f6deff';g.shadowBlur=8;g.fillText('BD16',0,.025*scale);g.restore();
  [2,3].forEach(i=>unit(...coords[i],i));
  const edge=g.createLinearGradient(0,0,w,0);edge.addColorStop(0,'#11121c');edge.addColorStop(.14,'#11121c00');edge.addColorStop(.86,'#11121c00');edge.addColorStop(1,'#11121c');g.fillStyle=edge;g.fillRect(0,0,w,h)
 }
 function animate(t){
  requestAnimationFrame(animate);if($('live').hidden||document.hidden||t-lastFrame<42)return;
  let b=cv.clientWidth,f=cv.clientHeight,ratio=Math.min(2,devicePixelRatio||1),key=[b,f,ratio,angle,tilt,laneCount(),picked].join(':');
  if(!b||!f)return;
  let moving=run&&run.state==='Running'&&!matchMedia('(prefers-reduced-motion: reduce)').matches;
  if(key===version&&!moving&&prior===0)return;
  lastFrame=t;
  if(version!==key){
    w=b;h=f;dpr=ratio;version=key;
    co=Math.cos(angle);si=Math.sin(angle);scale=Math.min(w/(2.25+6.35*Math.max(si,co)),h/(1.17+6.6*Math.max(si,co)*tilt));
    cv.width=off.width=Math.round(w*dpr);cv.height=off.height=Math.round(h*dpr);
    g.setTransform(dpr,0,0,dpr,0,0);board()
  }
  ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,cv.width,cv.height);ctx.drawImage(off,0,0);
  prior=moving?1:0;if(!moving)return;
  ctx.setTransform(dpr,0,0,dpr,0,0);
  for(let {z,c,j,i} of paths){
   const at=r=>{let k=Math.min(2,Math.floor(r*3)),v=r*3-k;return [0,1].map(n=>z[k][n]*(1-v)+z[k+1][n]*v)};
   let q=(t/1500+j*.14+i*.37+2)%1; if(j<0)q=1-q;
   let [x,y]=at(q);
   ctx.beginPath();ctx.moveTo(...at(Math.min(1,Math.max(0,q+(j<0?.09:-.09)))));ctx.lineTo(x,y);ctx.strokeStyle=c;ctx.lineWidth=2;ctx.shadowColor=c;ctx.shadowBlur=7;ctx.stroke();
   ctx.beginPath();ctx.arc(x,y,1.5,0,7);ctx.fillStyle='#fff';ctx.fill()
  }ctx.shadowBlur=0;
 }
 function inspect(i){
   picked=i===picked?-1:i;$('hover').hidden=picked<0;showLane()
 }
 function showLane(){
   if(picked<0)return;let r=run?.rows.at(-1),x=r?.work[picked];
   $('hover').innerHTML='<b>Worker 0'+(picked+1)+'</b><br>'+(x==null?'No partition in the last batch.':fmt(x,2)+' ms of computation<br>'+Math.floor((picked+1)*r.rows/r.slots-Math.floor(picked*r.rows/r.slots)).toLocaleString('en-US')+' input edges')
 }
 markers.forEach((n,i)=>n.onclick=()=>inspect(i));
 cv.onpointerdown=e=>{drag=[e.clientX,e.clientY,angle,tilt];cv.setPointerCapture(e.pointerId)};
 cv.onpointermove=e=>{if(!drag)return;angle=Math.min(1.17,Math.max(.4,drag[2]+.005*(e.clientX-drag[0])));tilt=Math.max(.32,Math.min(.58,drag[3]+.003*(e.clientY-drag[1])))};
 cv.onpointerup=cv.onpointercancel=()=>drag=null;
 $('resetView').onclick=()=>{angle=.785;tilt=.425;picked=-1;$('hover').hidden=true};
 requestAnimationFrame(animate);
 return {inspect,showLane}
}
