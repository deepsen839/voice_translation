class PCMCapture extends AudioWorkletProcessor {
  constructor(){ super(); this.buffer=[]; this.samples=0; this.energy=0; this.frameSize=2048; this.energy=0; }
  process(inputs){
    const input=inputs[0]?.[0];
    if(!input) return true;
    let energy=0;
    for(let i=0;i<input.length;i++){ const x=input[i]; this.buffer.push(x); energy += x*x; }
    this.samples += input.length;
    if(this.samples >= this.frameSize){
      this.energy += energy; const rms=Math.sqrt(this.energy/Math.max(1,this.samples));
      this.port.postMessage({samples:new Float32Array(this.buffer),rms});
      this.buffer=[]; this.samples=0; this.energy=0;
    }
    return true;
  }
}
registerProcessor('pcm-capture',PCMCapture);
