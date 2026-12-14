/* 8 kHz analysis port of src/dsp.py and src/audio.py. No network dependency. */
'use strict';
const DSP = (() => {
  const keys='123456789*0#', fs=8000, hz=[697,770,852,941,1209,1336,1477,1633];
  const grid=['123A','456B','789C','*0#D'], tau=2*Math.PI;
  function pair(key){
    const i=keys.indexOf(key);
    if(i<0)throw Error('Unknown key');
    return [hz[Math.floor(i/3)],hz[4+i%3]];
  }
  function synth(str,ms,db=Infinity,gap=150,lead=0){
    const n=ms*8,step=n+gap*8, x=new Float32Array(lead*8+step*(str.length-1)+n);
    let power=0;
    for(let i=0;i<str.length;i++){
      const [a,b]=pair(str[i]);
      for(let j=0;j<n;j++){
        const v=.4*(Math.sin(tau*a*j/fs)+Math.sin(tau*b*j/fs));
        power+=v*v;x[lead*8+i*step+j]=v;
      }
    }
    const sd=Math.sqrt(power/(n*str.length)*10**(-db/10));
    if(sd)for(let i=0;i<x.length;i+=2){
      const r=sd*Math.sqrt(-2*Math.log(1-Math.random())), theta=tau*Math.random();
      x[i]+=r*Math.cos(theta); if(i+1<x.length)x[i+1]+=r*Math.sin(theta);
    }
    return x;
  }
  const cache=new Map();
  function frame(x){
    const n=x.length;
    if(!cache.has(n)){
      const win=Float64Array.from({length:n},(_,i)=>.5-.5*Math.cos(tau*i/(n-1)));
      if(cache.size>16)cache.clear();
      cache.set(n,{win,sum:(n-1)/2});
    }
    const {win,sum}=cache.get(n),y=new Float64Array(n);
    let mean=0,p=0;
    for(let v of x)mean+=v/n;
    for(let i=0;i<n;i++){const v=x[i]-mean;p+=v*v;y[i]=v*win[i]}
    return {y,sum,p:p/n};
  }
  // In-place radix-2 FFT with a 4x minimum zero pad. Return positive-bin powers.
  const plans=new Map();
  function fft(y){
    const n=2**Math.ceil(Math.log2(y.length*4)),re=new Float64Array(n),im=new Float64Array(n);
    if(!plans.has(n)){
      const rev=new Int32Array(n),c=new Float64Array(n/2),s=new Float64Array(n/2);
      for(let i=0;i<n;i++)rev[i]=(rev[i>>1]>>1)|((i&1)?n>>1:0);
      for(let i=0;i<n/2;i++){c[i]=Math.cos(tau*i/n);s[i]=-Math.sin(tau*i/n)}
      plans.set(n,{rev,c,s});
    }
    const {rev,c,s}=plans.get(n);
    for(let i=0;i<y.length;i++)re[rev[i]]=y[i];
    for(let m=2;m<=n;m*=2)for(let start=0;start<n;start+=m){
      for(let j=0;j<m/2;j++){
        const a=start+j,b=a+m/2,t=j*n/m,u=c[t]*re[b]-s[t]*im[b],v=c[t]*im[b]+s[t]*re[b];
        re[b]=re[a]-u;im[b]=im[a]-v;re[a]+=u;im[a]+=v;
      }
    }
    for(let i=0;i<=n/2;i++)re[i]=re[i]**2+im[i]**2;
    return re.subarray(0,n/2+1);
  }
  function spectrum(x){
    const {y,sum}=frame(x),f=fft(y);
    return f.map(p=>2*Math.sqrt(p)/sum);
  }
  const coeff=hz.map(v=>2*Math.cos(tau*v/fs));
  function detect(x,method){
    if(x.length<16)return {key:null,reason:'Short signal'};
    const {y,p,sum}=frame(x);
    if(!(p>=.004**2))return {key:null,reason:'Silence'};
    const f=method==='fft'?fft(y):null;
    const e=hz.map((h,i)=>{
      let power;
      if(f){
        const bin=h*2*(f.length-1)/fs,k=Math.floor(bin);
        power=f[k]+(bin-k)*(f[k+1]-f[k]);
      }else{
        let u=0,v=0,c=coeff[i];
        for(let j=0;j<y.length;j++){const w=y[j]+c*u-v;v=u;u=w}
        power=Math.max(0,u*u+v*v-c*u*v);
      }
      return 2*power/(sum*sum*p);
    });
    const [a,a2]=[0,1,2,3].sort((i,j)=>e[j]-e[i]),[b,b2]=[4,5,6,7].sort((i,j)=>e[j]-e[i]);
    const db=(i,j)=>10*Math.log10((e[i]+1e-15)/(e[j]+1e-15));
    const key=grid[a][b-4],twist=db(a,b);
    const reason=Math.min(e[a],e[b])<.075?'Weak component':Math.min(db(a,a2),db(b,b2))<6?'Ambiguous peaks':Math.abs(twist)>8?'Unbalanced tones':!keys.includes(key)?'Unsupported key':'';
    return {key:reason?null:key,reason,low:hz[a],high:hz[b],twist};
  }
  function decode(x,method){
    const events=[];let active=null,candidate=null,count=0,miss=0;
    for(let i=0;i+320<=x.length;i+=80){
      const k=detect(x.subarray(i,i+320),method).key;
      if(active&&active.key===k){active.end=i+320;candidate=null;miss=count=0;continue}
      if(active&&++miss>=2){active=null;miss=0}
      if(!k){candidate=null;count=0;continue}
      if(k===candidate)count++;else {candidate=k;count=1}
      if(count>=2&&!active){active={key:k,start:i-80,end:i+320};events.push(active);candidate=null;count=0}
    }
    return events;
  }
  function wav(x,rate=fs,raw=false){
    const step=raw?4:2,buf=new Uint8Array(44+step*x.length),v=new DataView(buf.buffer);
    const str=(i,s)=>buf.set(new TextEncoder().encode(s),i),u=(i,n)=>v.setUint32(i,n,true),h=(i,n)=>v.setUint16(i,n,true);
    str(0,'RIFF');u(4,buf.length-8);str(8,'WAVEfmt ');u(16,16);h(20,raw?3:1);h(22,1);u(24,rate);u(28,rate*step);h(32,step);h(34,8*step);str(36,'data');u(40,buf.length-44);
    let scale=1;if(!raw)for(let z of x)scale=Math.max(scale,Math.abs(z));
    for(let i=0;i<x.length;i++)if(raw)v.setFloat32(44+4*i,x[i],true);else v.setInt16(44+2*i,Math.round(x[i]*32767/scale),true);
    return buf;
  }
  // Store entries without compression to preserve raw PCM exactly.
  function zip(entries){
    const chunks=[],dir=[],table=Uint32Array.from({length:256},(_,r)=>{
      for(let j=0;j<8;j++)r=r&1?0xedb88320^(r>>>1):r>>>1;return r;
    });
    const le=(...a)=>new Uint8Array(a.flatMap(([n,w])=>Array.from({length:w},(_,i)=>(n>>>(8*i))&255)));
    let offset=0,size=0;
    for(const [name,data] of entries){
      const file=new TextEncoder().encode(name);let crc=-1;
      for(let b of data)crc=table[(crc^b)&255]^(crc>>>8);
      const fields=[[20,2],[0,2],[0,2],[0,2],[33,2],[~crc,4],[data.length,4],[data.length,4],[file.length,2],[0,2]];
      const header=le([0x04034b50,4],...fields),record=le([0x02014b50,4],[20,2],...fields,[0,2],[0,2],[0,2],[0,4],[offset,4]);
      chunks.push(header,file,data);dir.push(record,file);size+=record.length+file.length;offset+=header.length+file.length+data.length;
    }
    return new Blob([...chunks,...dir,le([0x06054b50,4],[0,4],[entries.length,2],[entries.length,2],[size,4],[offset,4],[0,2])],{type:'application/zip'});
  }
  return {fs,keys,hz,pair,synth,detect,decode,spectrum,wav,zip};
})();
if(typeof module!=='undefined')module.exports=DSP;
