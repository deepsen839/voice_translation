const $ = id => document.getElementById(id);
let socket=null, audioContext=null, processor=null, sourceNode=null, stream=null;
let running=false, utterances=0, startedAt=0, timerHandle=null, reconnecting=false, sentFrames=0;
const sampleRate=16000;
function setStatus(text,online=false){$('status').textContent=text;$('connection').textContent=online?'Connected':'Disconnected';$('connection').className='pill '+(online?'online':'offline');$('dot').className='dot '+(running?'live':'');}
function wsUrl(){return `${location.protocol==='https:'?'wss':'ws'}://${location.host}/ws/audio`;}
function connect(){return new Promise((resolve,reject)=>{socket=new WebSocket(wsUrl());socket.binaryType='arraybuffer';socket.onopen=()=>{setStatus('Connected — listening for speech',true);resolve();};socket.onerror=()=>reject(new Error('WebSocket connection failed'));socket.onclose=()=>{if(running&&!reconnecting){setStatus('Connection lost — attempting recovery');reconnect();}};socket.onmessage=e=>{const d=JSON.parse(e.data);handleMessage(d);};});}
async function reconnect(){if(reconnecting||!running)return;reconnecting=true;for(let i=0;i<5&&running;i++){try{await new Promise(r=>setTimeout(r,700*i+300));await connect();reconnecting=false;return;}catch(e){}}reconnecting=false;setStatus('Reconnect failed — press Start again');await stop(false);}
function handleMessage(d){if(d.type==='ready'){setStatus(d.message,true);return;}if(d.type==='interim'||d.type==='partial_final'){if(d.transcript){$('source').textContent=d.transcript;$('source').classList.remove('placeholder');}return;}if(d.type==='speech_started'||d.type==='utterance_end'||d.type==='barge_in_ack')return;if(d.type==='error'){setStatus(`Recoverable error: ${d.message}`,true);return;}if(d.type==='translation'){utterances++;$('count').textContent=utterances;$('source').textContent=d.source_text;$('source').classList.remove('placeholder');$('translation').textContent=d.translated_text||'Language not supported in this prototype';$('translation').classList.remove('placeholder');$('detected').textContent=d.source_language;$('target').textContent=d.target_language;$('asr').textContent='Cloud stream';$('mt').textContent=`${Math.round(d.translation_ms)} ms`;$('e2e').textContent=`${Math.round(d.server_turn_ms)} ms`;$('history').querySelector('.placeholder')?.remove();const item=document.createElement('div');item.className='turn';const stamp=new Date().toLocaleTimeString();const a=document.createElement('small');a.textContent=`${stamp} · ${d.source_language} → ${d.target_language} · local translation ${Math.round(d.translation_ms)} ms · server turn ${Math.round(d.server_turn_ms)} ms`;const p=document.createElement('p');p.textContent=d.source_text;const q=document.createElement('p');q.className='translated-text';q.textContent=d.translated_text||'No translation generated';item.append(a,p,q);$('history').prepend(item);if(d.translated_text&&$('speak').checked)speak(d.translated_text,d.target_language);}}
let speechController=null, activeAudio=null, speechFrames=0, lastBargeIn=0, muteNode=null;
const VAD_RMS_THRESHOLD=0.025; // Tune for your microphone; typical useful range 0.015–0.045
function onMicrophoneLevel(rms){
  const meter=$('mic-level'); if(meter) meter.style.width=`${Math.min(100, Math.round(rms*500))}%`;
  const state=$('audio-state'); if(state) state.textContent=rms>0.008?'Microphone detecting sound':'Microphone is quiet';
  if(rms>VAD_RMS_THRESHOLD) speechFrames++; else speechFrames=Math.max(0,speechFrames-1);
  const now=performance.now();
  if(speechFrames>=2 && (activeAudio || speechController || window.speechSynthesis?.speaking) && now-lastBargeIn>900){
    lastBargeIn=now; interruptSpeech();
    if(socket?.readyState===WebSocket.OPEN) socket.send(JSON.stringify({action:'barge_in'}));
    setStatus('You interrupted — listening to your voice',true);
  }
}
async function speak(text,language){
  interruptSpeech(); $('interrupt').disabled=false;
  try{
    speechController=new AbortController();
    const response=await fetch('/api/tts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text,language}),signal:speechController.signal});
    if(!response.ok) throw new Error(await response.text());
    const blob=await response.blob(); const url=URL.createObjectURL(blob); activeAudio=new Audio(url);
    activeAudio.onended=()=>{URL.revokeObjectURL(url);activeAudio=null;$('interrupt').disabled=true;};
    await activeAudio.play();
  }catch(err){
    if(err.name==='AbortError')return;
    $('status').textContent='Local Piper TTS unavailable: '+err.message+' — install the offline voice models.';
    $('interrupt').disabled=true;
  }
}
function interruptSpeech(){speechController?.abort();speechController=null;if(activeAudio){activeAudio.pause();activeAudio.currentTime=0;activeAudio=null;}$('interrupt').disabled=true;}
function resample(input,fromRate,toRate){if(fromRate===toRate)return input;const ratio=fromRate/toRate;const length=Math.round(input.length/ratio);const output=new Float32Array(length);for(let i=0;i<length;i++){const pos=i*ratio;const left=Math.floor(pos),right=Math.min(left+1,input.length-1),frac=pos-left;output[i]=input[left]*(1-frac)+input[right]*frac;}return output;}
function toPCM16(float32){const out=new Int16Array(float32.length);for(let i=0;i<float32.length;i++){const s=Math.max(-1,Math.min(1,float32[i]));out[i]=s<0?s*32768:s*32767;}return out.buffer;}
async function start(){if(running)return;try{setStatus('Requesting microphone…');stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true,autoGainControl:true}});await connect();audioContext=new (window.AudioContext||window.webkitAudioContext)();sourceNode=audioContext.createMediaStreamSource(stream);await audioContext.audioWorklet.addModule('/static/pcm-worklet.js');processor=new AudioWorkletNode(audioContext,'pcm-capture');sourceNode.connect(processor);muteNode=audioContext.createGain();muteNode.gain.value=0;processor.connect(muteNode);muteNode.connect(audioContext.destination);processor.port.onmessage=e=>{if(!running)return;onMicrophoneLevel(e.data.rms||0);if(socket?.readyState===WebSocket.OPEN){socket.send(toPCM16(resample(e.data.samples,audioContext.sampleRate,sampleRate)));sentFrames++;const stats=$('audio-stats');if(stats)stats.textContent=`${sentFrames} frames sent`;}};running=true;sentFrames=0;startedAt=Date.now();$('start').disabled=true;$('stop').disabled=false;$('interrupt').disabled=false;setStatus('Listening — speak Hindi or English',true);timerHandle=setInterval(()=>$('timer').textContent=new Date(Date.now()-startedAt).toISOString().slice(14,19),500);}catch(e){setStatus(`Could not start: ${e.message}`);await stop(false);}}
async function stop(flush=true){running=false;clearInterval(timerHandle);if(processor){processor.port.onmessage=null;processor.disconnect();processor=null;}if(muteNode){muteNode.disconnect();muteNode=null;}if(sourceNode){sourceNode.disconnect();sourceNode=null;}if(audioContext){await audioContext.close().catch(()=>{});audioContext=null;}if(stream){stream.getTracks().forEach(t=>t.stop());stream=null;}if(socket?.readyState===WebSocket.OPEN)socket.close(1000,'user stopped');socket=null;interruptSpeech();$('start').disabled=false;$('stop').disabled=true;if($('mic-level'))$('mic-level').style.width='0%';if($('audio-state'))$('audio-state').textContent='Microphone stopped';$('interrupt').disabled=true;setStatus('Stopped');}
$('start').onclick=start;$('stop').onclick=()=>stop(true);$('interrupt').onclick=()=>{interruptSpeech();if(socket?.readyState===WebSocket.OPEN)socket.send(JSON.stringify({action:'barge_in'}));setStatus('Speech interrupted — microphone remains active',true);};$('clear').onclick=()=>{$('history').innerHTML='<p class="placeholder">Your translated turns will be collected here.</p>';utterances=0;$('count').textContent='0';};window.addEventListener('beforeunload',()=>{running=false;socket?.close();stream?.getTracks().forEach(t=>t.stop());});
