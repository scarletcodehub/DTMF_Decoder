class MonoCapture extends AudioWorkletProcessor {
  constructor(){super();this.buf=new Float32Array(2048);this.n=0}
  process(inputs){
    const channel=inputs[0][0];
    if(channel)for(const value of channel){
      this.buf[this.n++]=value;
      if(this.n===this.buf.length){this.port.postMessage(this.buf);this.n=0}
    }
    return true;
  }
}
registerProcessor('mono-capture',MonoCapture);
