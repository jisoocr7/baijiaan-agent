// Group 16 kHz mono input into 32 ms blocks. The output stays silent.
class InputFrames extends AudioWorkletProcessor {
  constructor(){super(); this.chunk=new Float32Array(512);this.n=0}
  process(inputs){
    const input=inputs[0][0];
    if(input)for(const x of input){
      this.chunk[this.n++]=x;
      if(this.n===512){
        this.port.postMessage(this.chunk);
        this.n=0;
      }
    }
    return true;
  }
}
registerProcessor('input-frames',InputFrames);
