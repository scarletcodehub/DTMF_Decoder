'use strict';
const $=id=>document.getElementById(id);
const paths={
 play:'M6 4l13 8-13 8z',stop:'M6 6h12v12H6z',
 download:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',upload:'M12 15V3m-5 5 5-5 5 5M4 16v4h16v-4',
 mic:'M9 6a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0zM5 11v1a7 7 0 0 0 14 0v-1M12 19v3',
 sound:'M3 9h4l5-5v16l-5-5H3zM16 9q3 3 0 6M19 6q6 6 0 12',
 mute:'M3 9h4l5-5v16l-5-5H3zM16 10l5 5m0-5-5 5',x:'M5 5l14 14M19 5 5 19',
 book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14'
};
function icon(el,name){el.innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+paths[name]+'"/></svg>'}
document.querySelectorAll('[data-i]').forEach(el=>icon(el,el.dataset.i));
const state={mode:'sim',method:'fft',ms:100,db:20,muted:false,keys:'5',sequence:false};
let ctx,player,recording,loading=false,signal,selected=0,chunk,events=[],playingKey,raf;
const display={sim:['Tone simulator','Press a key to hear its two frequencies and see how the decoder reads them.'],file:['Audio decoder','Open a WAV or use your microphone to find the keys in a recording.'],guide:['Recording experiment','Record all 12 keys five times in each of three conditions using a second device.']};
const report=msg=>$('status').textContent=msg;
const active=(el,on)=>el.setAttribute('aria-pressed',String(on));
const list=q=>Array.from(document.querySelectorAll(q));
function save(name,data,type='audio/wav'){
  const a=document.createElement('a');
  a.download=name;a.href=URL.createObjectURL(data instanceof Blob?data:new Blob([data],{type}));
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
function context(){
  if(!ctx)ctx=new AudioContext();
  if(ctx.state==='suspended')ctx.resume().catch(()=>report('Enable audio playback in this browser.'));
  return ctx;
}
function stop(){
  if(player){player.onended=null;player.stop();player.disconnect();player=null}
  cancelAnimationFrame(raf);playingKey=null;
  icon($('listen').firstElementChild,'play');$('listen').title='Play current signal';$('listen').setAttribute('aria-label',$('listen').title);
}
function play(){
  if(!signal||recording)return;
  stop();
  try{
    const c=context(),x=signal.x,b=c.createBuffer(1,x.length,8000),a=b.getChannelData(0);
    let peak=1;for(const v of x)peak=Math.max(peak,Math.abs(v));
    for(let i=0;i<a.length;i++)a[i]=x[i]*.55/peak;
    player=c.createBufferSource();player.buffer=b;player.connect(c.destination);
    const t=c.currentTime;player.start();icon($('listen').firstElementChild,'stop');
    $('listen').title='Stop playback';$('listen').setAttribute('aria-label','Stop playback');
    player.onended=()=>{stop();highlight();draw()};
    function tick(){
      const pos=(c.currentTime-t)*8000;
      if(!player)return;
      const i=events.findIndex(e=>e.start<=pos&&e.end>=pos);
      if(i>=0&&i!==selected)inspect(i);
      playingKey=i<0?null:events[i].key;highlight();drawWave(pos);raf=requestAnimationFrame(tick);
    }
    tick();
  }catch(e){stop();report('Playback unavailable. Try a browser with Web Audio.')}
}
function highlight(){
  for(const el of $('keys').children)active(el,(player?playingKey:!state.sequence?state.keys:null)===el.dataset.key);
}
function chart(id,labels,unit){
  const el=$(id),w=el.clientWidth,h=el.clientHeight,r=window.devicePixelRatio||1;
  if(el.width!==Math.round(w*r)||el.height!==Math.round(h*r)){el.width=Math.round(w*r);el.height=Math.round(h*r)}
  const g=el.getContext('2d');g.setTransform(r,0,0,r,0,0);g.clearRect(0,0,w,h);
  const width=w-10,b=h-23,top=5;
  g.strokeStyle='#aaa6e124';g.lineWidth=1;g.beginPath();
  for(let i=0;i<=4;i++){const y=top+(b-top)*i/4;g.moveTo(5,y);g.lineTo(w-5,y)}
  g.font='11px Consolas,monospace';g.fillStyle='#a8a5c1';
  labels.forEach((label,i)=>{
    const x=5+width*i/(labels.length-1);
    g.moveTo(x,top);g.lineTo(x,b);
    g.textAlign=i===0?'left':i===labels.length-1?'right':'center';
    g.fillText(label+(i===labels.length-1?' '+unit:''),x,h-5);
  });g.stroke();return {g,width,b,top};
}
function drawWave(pos){
  const x=signal?.x,n=x?.length||0,sec=n/8000,long=sec>=1;
  const labels=Array.from({length:5},(_,i)=>+(sec?(long?sec:sec*1000)*i/4:i/4).toFixed(2));
  const {g,width,b,top}=chart('wave',labels,long?'s':'ms');if(!n)return;
  const mid=(b+top)/2,sy=(b-top)*.46/signal.peak;
  if(signal.multi&&events[selected]){
    const e=events[selected];g.fillStyle='#b9a3ff20';g.fillRect(5+width*e.start/n,top,width*(e.end-e.start)/n,b-top);
  }
  g.strokeStyle='#b69cff';g.lineWidth=1.45;g.beginPath();
  if(n<width*4){
    for(let i=0;i<n;i++)g.lineTo(5+width*i/(n-1),mid-sy*x[i]);
  }else{
    for(let i=0;i<width;i++){
      let lo=1e5,hi=-1e5;
      for(let j=Math.floor(i*n/width);j<Math.min(n,Math.floor((i+1)*n/width));j++){
        lo=Math.min(lo,x[j]);hi=Math.max(hi,x[j]);
      }
      g.lineTo(5+i,mid-sy*lo);g.lineTo(5+i,mid-sy*hi);
    }
  }
  g.stroke();
  if(pos!=null){const xx=5+width*pos/n;g.beginPath();g.strokeStyle='white';g.moveTo(xx,top);g.lineTo(xx,b);g.stroke()}
}
function drawSpectrum(){
  const {g,width,b,top}=chart('spectrum',[500,800,1100,1400,1700],'Hz');
  if(!chunk||chunk.length<16)return;
  const bins=DSP.spectrum(chunk),df=4000/(bins.length-1),px=f=>5+width*(f-500)/1200;
  let max=.00001;
  for(let i=Math.ceil(500/df);i*df<=1700;i++)max=Math.max(max,bins[i]);
  const grad=g.createLinearGradient(0,0,0,b);grad.addColorStop(0,'#59ebcf70');grad.addColorStop(1,'#59ebcf05');
  g.beginPath();g.moveTo(5,b);
  for(let i=Math.ceil(500/df);i*df<=1700;i++)g.lineTo(px(i*df),b-bins[i]/max*(b-top-20));
  g.lineTo(width+5,b);g.lineWidth=1.7;g.strokeStyle='#62e5cf';g.stroke();g.fillStyle=grad;g.fill();
  if(events[selected]){
    for(const [i,f] of DSP.pair(events[selected].key).entries()){
      const color=i?'#61e4ce':'#c4aaff';g.strokeStyle=color;g.lineWidth=1;g.setLineDash([3,4]);
      g.beginPath();g.moveTo(px(f),20);g.lineTo(px(f),b);g.stroke();g.setLineDash([]);
      g.fillStyle=color;g.font='bold 11px Consolas,monospace';g.textAlign='center';g.fillText(f+' Hz',px(f),13);
    }
  }
}
function draw(){drawWave();drawSpectrum()}
function inspect(i){
  selected=i;const e=events[i],x=signal?.x;
  const [a,b]=e?DSP.pair(e.key):['—','—'];
  $('key').textContent=e?.key||'–';$('lo').textContent=a;$('hi').textContent=b;
  if(e){
    const middle=(e.start+e.end)>>1,half=Math.min(400,(e.end-e.start)>>1);
    chunk=x.subarray(middle-half,middle+half);
  }else chunk=x?.subarray(0,800);
  list('#events button').forEach((btn,j)=>active(btn,j===i));
  draw();
}
function analyze(){
  const x=signal?.x,bar=$('events');events=[];bar.replaceChildren();bar.hidden=true;
  $('listen').disabled=$('save').disabled=!x||!!recording;
  $('source').textContent=signal?.label||'Waiting';
  $('duration').textContent=x?(x.length>=8000?(x.length/8000).toFixed(2)+' s':Math.round(x.length/8)+' ms'):'—';
  if(x){
    if(signal.multi)events=DSP.decode(x,state.method);
    else{
      const d=DSP.detect(x,state.method);
      if(d.key)events=[{key:d.key,start:0,end:x.length}];
    }
    bar.hidden=!signal.multi&&events.length>0;
    const seq=events.map(e=>e.key).join('');
    bar.append(!seq?'No keys detected':signal.expected&&seq!==signal.expected?'Mismatch · decoded':'Decoded');
    events.slice(0,100).forEach((e,i)=>{
      const btn=document.createElement('button');btn.textContent=e.key;btn.title=(e.start/8000).toFixed(2)+' s';
      btn.onclick=()=>{stop();inspect(i);highlight()};bar.append(btn);
    });
    if(events.length>100)bar.append('Showing first 100 of '+events.length);
  }
  inspect(0);highlight();
}
function setSignal(x,label,multi,expected,raw,rate=8000){
  stop();let peak=.001;for(let v of x)peak=Math.max(peak,Math.abs(v));
  signal={x,label,multi,expected,raw,rate,peak};analyze();
}
function simulate(audible=false){
  report('');const {keys,ms,db,sequence}=state;
  setSignal(DSP.synth(keys,ms,db,150,sequence?300:0),'Synthetic',sequence,keys);
  if(audible&&!state.muted)play();
}
const letters=['','ABC','DEF','GHI','JKL','MNO','PQRS','TUV','WXYZ','','+',''];
for(const [i,k] of [...DSP.keys].entries()){
  const btn=document.createElement('button');btn.dataset.key=k;btn.setAttribute('aria-label','Key '+k);
  btn.append(k);if(letters[i]){const sm=document.createElement('small');sm.textContent=letters[i];btn.append(sm)}
  btn.onclick=()=>{state.keys=k;state.sequence=false;simulate(true)};
  $('keys').append(btn);
  if(i%3===0){const row=$('matrix').insertRow();row.insertCell().textContent=DSP.hz[i/3]}
  $('matrix').lastElementChild.insertCell().textContent=k;
}
$('seqform').onsubmit=e=>{
  e.preventDefault();const s=$('sequence').value.trim();
  if(!/^[0-9*#]{1,40}$/.test(s))return report('Use 1–40 keys from 0–9, * and #.');
  state.keys=s;state.sequence=true;simulate(true);
};
$('clear').onclick=()=>{$('sequence').value='';$('sequence').focus()};
$('all').onclick=()=>{$('sequence').value=DSP.keys;$('seqform').requestSubmit()};
$('mute').onclick=()=>{
  state.muted=!state.muted;active($('mute'),state.muted);
  $('soundText').textContent=state.muted?'Sound off':'Sound on';
  $('run').lastChild.textContent=state.muted?'Decode sequence':'Play & decode';
  icon($('mute').firstElementChild,state.muted?'mute':'sound');stop();highlight();draw();
};
$('listen').onclick=()=>{if(player){stop();highlight();draw()}else play()};
$('save').onclick=()=>save(signal.raw?'audio-input.wav':'synthetic-'+state.keys.replaceAll('*','star').replaceAll('#','hash')+'.wav',DSP.wav(signal.raw||signal.x,signal.rate,!!signal.raw));
$('samples').onclick=()=>save('DTMF-12-synthetic-tones.zip',DSP.zip([...DSP.keys].map(k=>['synthetic-'+(k==='*'?'star':k==='#'?'hash':k)+'.wav',DSP.wav(DSP.synth(k,state.ms))])));
$('snr').oninput=()=>{state.db=+$('snr').value;$('db').textContent=state.db+' dB';simulate()};
list('[data-t]').forEach(el=>el.onclick=()=>{state.ms=+el.dataset.t;list('[data-t]').forEach(b=>active(b,b===el));simulate()});
list('[data-m]').forEach(el=>el.onclick=()=>{state.method=el.dataset.m;list('[data-m]').forEach(b=>active(b,b===el));stop();analyze()});
$('help').onclick=()=>$('info').showModal();$('close').onclick=()=>$('info').close();
document.addEventListener('keydown',e=>{
  if(!e.repeat&&!e.ctrlKey&&!e.altKey&&!e.metaKey&&!$('info').open&&state.mode==='sim'&&e.target.tagName!=='INPUT'&&e.key.length===1&&DSP.keys.includes(e.key)){
    e.preventDefault();$('keys').children[DSP.keys.indexOf(e.key)].click();
  }
});
const sources={};
list('[data-mode]').forEach(el=>el.onclick=()=>{
  if(recording||loading||state.mode===el.dataset.mode)return;
  stop();report('');sources[state.mode]=signal;state.mode=el.dataset.mode;
  list('[data-mode]').forEach(b=>{active(b,b===el);$(b.dataset.mode).hidden=b!==el});
  list('.simonly').forEach(b=>b.hidden=state.mode!=='sim');$('privacy').hidden=state.mode==='sim';
  [$('title').textContent,$('subtitle').textContent]=display[state.mode];
  signal=sources[state.mode];analyze();
});
new ResizeObserver(draw).observe($('wave'));
simulate();

async function resample(raw,rate){
  if(rate===8000)return raw;
  const offline=new OfflineAudioContext(1,Math.round(raw.length*8000/rate),8000);
  const src=offline.createBufferSource(),buf=offline.createBuffer(1,raw.length,rate);
  buf.copyToChannel(raw,0);src.buffer=buf;src.connect(offline.destination);src.start();
  return (await offline.startRendering()).getChannelData(0);
}
async function openWav(file){
  if(!file||loading||recording||state.mode!=='file')return;
  stop();loading=true;report('Reading WAV…');
  try{
    if(file.size>32*1024*1024)throw Error('Choose a WAV under 32 MB.');
    const bytes=await file.arrayBuffer();
    if(new TextDecoder().decode(bytes.slice(8,12))!=='WAVE')throw Error('Choose a WAV audio file.');
    const rate=new DataView(bytes).getUint32(24,true);
    if(rate<8000||rate>96000)throw Error('Use a WAV between 8 and 96 kHz.');
    const offline=new OfflineAudioContext(1,1,rate);
    const buf=await offline.decodeAudioData(bytes);
    if(buf.duration>60||buf.duration<.04)throw Error('Use 40 ms to 60 seconds of audio.');
    const raw=new Float32Array(buf.length);
    for(let i=0;i<buf.numberOfChannels;i++){const ch=buf.getChannelData(i);for(let j=0;j<raw.length;j++)raw[j]+=ch[j]/buf.numberOfChannels}
    const x=await resample(raw,rate);
    setSignal(x,'WAV',true,null,raw,rate);report(file.name+' · '+events.length+' detected');
  }catch(e){report(e.message||'Could not read this WAV.')}
  finally{loading=false;$('wav').value=''}
}
$('wav').onchange=e=>openWav(e.target.files[0]);
$('drop').ondragover=e=>e.preventDefault();
$('drop').ondrop=e=>{e.preventDefault();openWav(e.dataTransfer.files[0])};
const conditions=[['quiet_near',20,'Quiet'],['quiet_far',100,'Quiet'],['noisy_far',100,'Background noise']];
const takes=[],unlabelled=[];let pending=null,cue='',serial=0;
function step(){
  const n=takes.length,done=n===15;
  $('progress').textContent=n+' / 15';$('meter').value=n;$('export').disabled=!n&&!unlabelled.length;
  $('take').hidden=done||!!pending;$('review').hidden=!pending;
  for(const id of ['cue','tip','device','notes'])$(id).hidden=done;
  list('#guide label').forEach(el=>el.hidden=done);
  if(done){
    $('condition').textContent='Complete';$('directions').textContent='All 180 key presses are labelled. Download the ZIP to save your experiment.';return;
  }
  const [,cm,room]=conditions[Math.floor(n/5)];
  $('condition').textContent=room+' · '+cm+' cm';
  $('directions').textContent='Take '+(n%5+1)+' of 5. Place your phone '+cm+' cm from the microphone. '+(n>=10?'Keep a fan or other background noise on.':'Choose a quiet room.');
  if(!cue){
    const a=[...DSP.keys];for(let i=11;i>0;i--){let j=Math.floor(Math.random()*(i+1));[a[i],a[j]]=[a[j],a[i]]}
    cue=a.join('');
  }
  $('cue').textContent=cue.match(/.{3}/g).join(' ');
}
function lock(on){
  for(const el of list('nav button,#wav,#seconds,#device,#notes,#export,#method button,#save,#listen'))el.disabled=on;
  if(!on){step();$('listen').disabled=$('save').disabled=!signal}
}
function release(r){
  clearTimeout(r.timeout);r.stream?.getTracks().forEach(t=>t.stop());r.node?.disconnect();r.source?.disconnect();
  if(r.node)r.node.port.onmessage=null;
}
async function finish(r,error){
  if(r!==recording||r.finished)return;
  r.finished=true;release(r);r.btn.disabled=true;
  try{
    if(error)throw error;
    if(r.used<.1*r.rate)throw Error('No microphone signal. Try again.');
    const raw=r.data.slice(0,r.used),x=await resample(raw,r.rate);
    if(!raw.some(v=>Math.abs(v)>1e-6))throw Error('Silent microphone. Check the selected device.');
    setSignal(x,'Microphone',true,r.guide?cue:null,raw,r.rate);
    if(r.guide){
      const [condition,dist]=conditions[Math.floor(takes.length/5)];
      const name=condition+'_'+(takes.length%5+1)+'_'+Date.now()+'_'+(++serial)+'.wav';
      pending={name,bytes:DSP.wav(raw,r.rate,true),row:[name,condition,cue,.8,dist,$('device').value.trim(),$('notes').value.trim()]};
    }
    report(events.length+' keys detected. '+(signal.peak>=.999?'Possible clipping. Check your levels.':''));
  }catch(e){
    signal=r.previous;analyze();
    report(e.name==='NotAllowedError'?'Microphone permission was denied. Allow it in your browser or open a WAV.':e.message||'Microphone unavailable.');
  }finally{
    r.btn.innerHTML=r.old;r.btn.disabled=false;recording=null;lock(false);
    analyze();
  }
}
async function capture(guide){
  if(loading)return;
  if(recording){if(!guide)finish(recording);return}
  if(guide&&!$('device').value.trim()){report('Enter your phone and tone app first.');$('device').focus();return}
  if(!navigator.mediaDevices?.getUserMedia||!window.AudioWorkletNode)return report('Use HTTPS or localhost with microphone support.');
  stop();const btn=$(guide?'take':'rec');
  const r=recording={guide,btn,old:btn.innerHTML,used:0,previous:signal};
  lock(true);report('Waiting for microphone…');btn.disabled=true;
  try{
    const c=context();await c.resume();
    if(!c.audioWorklet)throw Error('Audio recording requires HTTPS or localhost.');
    if(!capture.ready){await c.audioWorklet.addModule('./capture.js');capture.ready=true}
    r.stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:false,channelCount:1}});
    r.rate=c.sampleRate;r.data=new Float32Array(r.rate*(guide?15:+$('seconds').value));
    r.source=c.createMediaStreamSource(r.stream);r.node=new AudioWorkletNode(c,'mono-capture');
    r.node.port.onmessage=({data})=>{
      if(r.finished)return;
      const part=data.subarray(0,r.data.length-r.used);r.data.set(part,r.used);r.used+=part.length;
      if(r.used===r.data.length){finish(r);return}
      const remaining=Math.ceil((r.data.length-r.used)/r.rate);
      btn.textContent=(guide?'Recording':'Stop')+' · '+remaining+' s';
      report(guide&&r.used<r.rate?'Wait · no tones yet':'Recording · play the keys now');
      signal={x:r.data.subarray(Math.max(0,r.used-4096),r.used),peak:Math.max(.01,...part.map(Math.abs)),label:'Live',multi:false};
      chunk=part.subarray(0,800);events=[];$('source').textContent='Live';$('duration').textContent='Live';$('events').hidden=true;
      const d=DSP.detect(chunk,state.method);$('key').textContent=d.key||'–';$('lo').textContent=d.key?d.low:'—';$('hi').textContent=d.key?d.high:'—';draw();
    };
    r.source.connect(r.node);r.node.connect(c.destination);btn.disabled=guide;
    r.timeout=setTimeout(()=>finish(r,Error('Recording interrupted. Keep this tab active and retry.')),r.data.length/r.rate*1000+6000);
  }catch(e){finish(r,e)}
}
$('rec').onclick=()=>capture(false);$('take').onclick=()=>capture(true);
window.addEventListener('pagehide',()=>{if(recording)release(recording)});
$('keep').onclick=()=>{
  if(!pending)return;takes.push(pending);pending=null;cue='';if(takes.length%5===0)$('notes').value='';
  report('Take accepted. Download a backup before leaving.');step();
};
$('retry').onclick=()=>{if(!pending)return;unlabelled.push(pending);pending=null;report('Unlabelled take retained in the ZIP. Repeat the same sequence.');step()};
$('export').onclick=()=>{
  const quote=s=>'"'+String(s).replaceAll('"','""')+'"';
  const csv=['file,condition,expected,quiet_seconds,distance_cm,device,notes',...takes.map(t=>t.row.map(quote).join(','))].join('\r\n')+'\r\n';
  const files=[...takes,...unlabelled].map(t=>['data/raw/'+t.name,t.bytes]);
  files.push(['data/raw/manifest.csv',new TextEncoder().encode(csv)]);
  save('DTMF-experiment-'+takes.length+'-takes.zip',DSP.zip(files));
};
step();
