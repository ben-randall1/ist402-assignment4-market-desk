<script setup>
import {ref, onMounted, onBeforeUnmount, watch} from 'vue'
const props=defineProps({packet:Object,symbol:String,capture:Function})
const state=ref(null), result=ref(null), busy=ref(false), error=ref(''), question=ref('Explain the latest observations, SMA signals, and simulated account.'), messages=ref([]), image=ref(''), voice=ref('idle'), transcript=ref(''), voiceError=ref('')
let poll, pc, stream, channel, timeout, abort, audio, generation=0, disposed=false
const money=n=>n==null?'—':n.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})
const stamp=ms=>new Date(ms).toISOString().replace('T',' ').slice(0,23)+' UTC'
function context(){return {symbol:props.symbol,through:props.packet?.mode==='replay'?props.packet.cursor:props.packet?.simulation?.through,mode:props.packet?.mode==='replay'?'replay':props.packet?.feed?.enabled?'live':'stored'}}
async function request(path,body){
  const r=await fetch('/api/ai/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  const data=await r.json()
  if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Request rejected; check the input.')
  return data
}
async function refresh(){
  const symbol=props.symbol
  try{const r=await fetch('/api/ai/status?symbol='+encodeURIComponent(symbol));if(!r.ok)throw Error('AI status unavailable');const data=await r.json();if(!disposed&&symbol===props.symbol)state.value=data}catch(e){if(!disposed)error.value=e.message}
}
function stillSelected(frozen){return frozen.symbol===props.symbol&&frozen.mode===context().mode}
async function preview(){const frozen=context();busy.value=true;error.value='';try{const data=await request('decision',frozen);if(stillSelected(frozen))result.value=data;await refresh()}catch(e){if(stillSelected(frozen))error.value=e.message}finally{busy.value=false}}
async function toggleBot(){const symbol=props.symbol;error.value='';try{const data=await request('bot',{symbol,enabled:!state.value?.enabled});if(symbol===props.symbol)state.value=data}catch(e){if(symbol===props.symbol)error.value=e.message}}
async function ask(vision=false){
  busy.value=true;error.value=''
  const frozen=context(), asked=question.value
  try{
    if(vision)image.value=props.capture()
    const answer=await request(vision?'vision':'chat',{...frozen,question:asked,...(vision?{image:image.value}:{})})
    if(stillSelected(frozen))messages.value.push({question:asked,vision,...answer})
  }catch(e){if(stillSelected(frozen))error.value=e.message}finally{busy.value=false}
}
function stopVoice(status='idle'){
  generation++;clearTimeout(timeout);abort?.abort();abort=null
  if(channel){channel.onmessage=null;channel.onerror=null;channel.onclose=null;channel.close();channel=null}
  if(pc){pc.onconnectionstatechange=null;pc.ontrack=null;pc.close();pc=null}
  stream?.getTracks().forEach(t=>t.stop());stream=null
  if(audio){audio.pause();audio.srcObject=null;audio=null}
  voice.value=status
}
function failVoice(message){voiceError.value=message;stopVoice('failed')}
async function startVoice(){
  stopVoice();voiceError.value='';transcript.value=''
  if(!state.value?.provider?.configured){failVoice('Live audio unavailable: configure OPENAI_API_KEY on the server. No microphone opened.');return}
  const session=++generation, frozen=context()
  voice.value='connecting'
  abort=new AbortController()
  timeout=setTimeout(()=>failVoice('Audio session timed out. Microphone and connection released.'),30000)
  try{
    const media=await navigator.mediaDevices.getUserMedia({audio:true})
    if(session!==generation){media.getTracks().forEach(t=>t.stop());return}
    stream=media;pc=new RTCPeerConnection();audio=new Audio();audio.autoplay=true
    pc.ontrack=e=>{audio.srcObject=e.streams[0];audio.play().catch(()=>failVoice('Audio playback blocked. Stop and retry after allowing playback.'))}
    stream.getTracks().forEach(track=>pc.addTrack(track,stream))
    channel=pc.createDataChannel('oai-events')
    channel.onmessage=e=>{
      try{
        const event=JSON.parse(e.data)
        if(event.type==='error'){failVoice('Provider reported an audio-session error. Microphone released.');return}
        if(event.type==='response.output_audio_transcript.delta')transcript.value=(transcript.value+event.delta).slice(-6000)
        if(event.type==='conversation.item.input_audio_transcription.completed')transcript.value+='\nYou: '+event.transcript+'\nAssistant: '
      }catch{failVoice('Invalid audio event. Microphone released.')}
    }
    channel.onerror=()=>failVoice('Audio data channel failed. Microphone released.')
    channel.onclose=()=>failVoice('Audio data channel closed. Microphone released.')
    pc.onconnectionstatechange=()=>{
      if(pc?.connectionState==='connected'){clearTimeout(timeout);voice.value='connected'}
      else if(['failed','disconnected','closed'].includes(pc?.connectionState))failVoice('Audio connection lost. Microphone released.')
    }
    const offer=await pc.createOffer();await pc.setLocalDescription(offer)
    const r=await fetch('/api/ai/audio',{method:'POST',headers:{'Content-Type':'application/json'},signal:abort.signal,body:JSON.stringify({...frozen,sdp:offer.sdp})})
    const data=await r.json()
    if(session!==generation)return
    if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Audio session rejected')
    await pc.setRemoteDescription({type:'answer',sdp:data.sdp})
  }catch(e){if(session===generation)failVoice(e.name==='NotAllowedError'?'Microphone permission denied. No live audio session.':e.message||'Audio session failed')}
}
watch([()=>props.symbol,()=>props.packet?.mode],()=>{stopVoice();result.value=null;messages.value=[];image.value='';state.value=null;refresh()})
onMounted(()=>{refresh();poll=setInterval(refresh,3000)})
onBeforeUnmount(()=>{disposed=true;clearInterval(poll);stopVoice()})
</script>

<template>
  <section class="strategy ai-desk" aria-label="AI decisions and interaction">
    <div class="journal-top"><div><span class="eyebrow">PART 4.3 / CHECKED AI / PAPER ONLY</span><h2>Ask. Inspect. Simulate.</h2></div><span>{{state?.provider?.configured?'OpenAI configured · availability checked per call':'OpenAI unavailable · server key not configured'}}<small>{{state?.provider?.model}} · speech {{state?.provider?.audio_model}}</small></span></div>
    <p class="strategy-note">AI can confirm a new completed-bar SMA 3/8 crossover or choose hold. The bot uses a separate $10,000 simulated account, quantity 1 AAPL / 0.01 BTC, $1 per fill and 5 bps slippage. Replay and stored-data questions are labeled; the bot requires fresh live data.</p>
    <div class="ai-actions"><button class="primary" @click="preview" :disabled="busy||!packet">{{busy?'Requesting…':'Preview AI decision'}}</button><button class="primary" @click="toggleBot" :disabled="!state||(!state.enabled&&packet?.mode==='replay')">{{state?.enabled?'Stop paper bot':'Start paper bot'}}</button><span role="status">{{state?.enabled?'BOT ARMED · new completed bars only':'BOT STOPPED'}} · session account stays current during replay</span></div>
    <div v-if="error" class="banner warning" role="alert">{{error}}</div>
    <div v-if="result" class="ai-result" data-testid="ai-result"><b>{{result.decision?.action?.toUpperCase()||result.status.toUpperCase()}} · {{result.status}}</b><p>{{result.decision?.explanation||result.reason}}</p><small>{{result.reason}} · context through receipt {{result.context.through}} · {{result.context.mode}}</small></div>
    <div v-if="state" class="account-grid ai-account"><div><span>AI CASH</span><b>${{money(state.account.cash)}}</b></div><div><span>AI POSITION / BASIS</span><b>{{state.account.position}} / ${{money(state.account.cost_basis)}}</b></div><div><span>AI REALIZED / UNREALIZED</span><b>${{money(state.account.realized_pnl)}} / ${{money(state.account.unrealized_pnl)}}</b></div><div><span>AI EQUITY / FEES</span><b>${{money(state.account.equity)}} / ${{money(state.account.fees)}}</b></div></div>
    <details><summary>AI decision audit · {{state?.decisions?.length||0}} recent responses</summary><article v-for="d in state?.decisions||[]" :key="d.id" class="ai-result"><b>#{{d.id}} {{d.decision?.action?.toUpperCase()||d.status}} · {{d.automatic?'automatic':'preview'}} · {{stamp(d.created_ms)}}</b><p>{{d.decision?.explanation}}</p><p>{{d.status}} · {{d.reason}}</p><small>Receipt {{d.context.through}} · {{d.context.mode}} · SMA {{d.context.sma_decision?.signal||'no crossover'}} · {{d.response?.model||'No model response'}}</small><details><summary>Frozen input, response and checks</summary><pre>{{JSON.stringify(d,null,2)}}</pre></details></article></details>
    <details><summary>AI order outcomes · {{state?.orders?.length||0}} recent orders</summary><div class="table-scroll"><table aria-label="AI paper orders"><thead><tr><th>ORDER / SIDE</th><th>STATUS / REASON</th><th>KNOWN AFTER → FILL RECEIPT</th><th>PRICE / FEE</th><th>ACCOUNT AFTER</th></tr></thead><tbody><tr v-for="o in state?.orders||[]" :key="o.id"><td>#{{o.id}} · {{o.side}}</td><td>{{o.status}}<small>{{o.reason}}</small></td><td>#{{o.after_receipt}} → {{o.execution_receipt||'waiting'}}</td><td>{{money(o.price)}} / {{money(o.fee)}}</td><td>{{o.account_after?'Equity $'+money(o.account_after.equity):'No fill'}}</td></tr><tr v-if="!state?.orders?.length"><td colspan="5">No AI orders. Previews cannot trade.</td></tr></tbody></table></div></details>
    <div class="ai-interaction"><div><h3>Grounded conversation &amp; chart vision</h3><p class="strategy-note">Sends the selected receipt prefix, observations, frozen SMA decisions, chart bars and simulated activity to OpenAI. Vision also sends the actual rendered chart PNG. Replies cannot place orders. Each question is independent; previous replies remain here for review.</p><form @submit.prevent="ask(false)"><label for="ai-question">Question</label><textarea id="ai-question" v-model="question" rows="3" maxlength="2000" required></textarea><div class="ai-actions"><button class="primary" :disabled="busy||!packet">Ask workstation</button><button type="button" class="primary" @click="ask(true)" :disabled="busy||!packet?.candles?.length">Interpret chart image</button></div></form><img v-if="image" :src="image" alt="Actual chart PNG sent for vision interpretation"/><article class="ai-result" v-for="(m,i) in messages" :key="i"><b>{{m.vision?'Vision':'Chat'}} · {{m.mode}} · receipt {{m.through}}</b><p>{{m.question}}</p><p class="answer">{{m.text}}</p><small>{{m.model}} · {{m.response_id}} {{m.image_sha256?'· PNG SHA-256 '+m.image_sha256:''}}</small></article></div>
    <div><h3>Two-way live speech</h3><p class="strategy-note">Starting sends microphone audio directly to OpenAI and plays generated speech through WebRTC. Workstation context freezes at session start; restart to refresh it. Speech has no trading tools. Stop closes the peer and releases the microphone.</p><div class="ai-actions"><button class="primary" @click="startVoice" :disabled="voice==='connecting'||voice==='connected'||!packet">Start live speech</button><button class="primary" @click="stopVoice()" :disabled="voice==='idle'||voice==='failed'">Stop speech</button></div><p role="status" data-testid="voice-status">Audio: {{voice}} · AI-generated voice</p><div v-if="voiceError" class="banner warning" role="alert">{{voiceError}}</div><pre class="transcript" aria-live="polite">{{transcript||'Live transcript appears after a connected conversation. No prerecorded audio.'}}</pre></div></div>
  </section>
</template>
