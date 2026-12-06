<script setup>
import { computed, onMounted, ref, watch } from 'vue'
const props=defineProps({packet:Object,symbol:String,connected:Boolean})
const result=ref(null), runs=ref([]), busy=ref(false), error=ref(''), tab=ref('journal')
const fast=ref(3),slow=ref(8),cash=ref(10000),quantity=ref(1),fee=ref(1),slippage=ref(5)
watch(()=>props.symbol,symbol=>{quantity.value=symbol==='BTC-USD'?0.01:1})
const journal=computed(()=>props.packet?.simulation)
const current=computed(()=>tab.value==='backtest'?result.value:journal.value)
const state=computed(()=>current.value?.account)
const money=n=>n==null?'—':n.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})
const average=n=>n==null?'—':n.toFixed(6)
const stamp=ms=>ms?new Date(ms).toISOString().replace('T',' ').slice(0,23)+' UTC':'—'
const chartPoints=computed(()=>{
  const curve=result.value?.equity_curve||[]
  if(!curve.length)return ''
  const values=curve.map(p=>p.equity),min=Math.min(...values),max=Math.max(...values),range=max-min||1
  return values.map((v,i)=>`${20+i/Math.max(1,values.length-1)*960},${130-(v-min)/range*105}`).join(' ')
})
async function listRuns(){const response=await fetch('/api/backtests');if(!response.ok)throw Error('Unable to load saved runs');runs.value=await response.json()}
async function loadRun(id){
  error.value=''
  try{const r=await fetch(`/api/backtests/${id}`);if(!r.ok)throw Error('Saved run unavailable');result.value=await r.json();tab.value='backtest'}catch(e){error.value=e.message}
}
async function run(){
  busy.value=true;error.value=''
  try{
    const through=props.packet?.mode==='replay'?props.packet.cursor:props.packet?.simulation?.through
    const response=await fetch('/api/backtests',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({symbol:props.symbol,through,fast:fast.value,slow:slow.value,initial_cash:cash.value,quantity:quantity.value,fee:fee.value,slippage_bps:slippage.value})})
    if(!response.ok)throw Error('Backtest rejected. Check fast < slow and valid cash, quantity, and costs.')
    result.value=await response.json();tab.value='backtest';await listRuns()
  }catch(e){error.value=e.message}finally{busy.value=false}
}
onMounted(()=>listRuns().catch(e=>error.value=e.message))
</script>

<template>
  <section class="strategy" aria-label="Strategy and simulated account">
    <div class="journal-top"><div><span class="eyebrow">SMA CROSSOVER / PAPER SIMULATION ONLY</span><h2>See what the signal does.</h2></div><div class="segmented"><button :class="{active:tab==='journal'}" @click="tab='journal'">Journal account</button><button :class="{active:tab==='backtest'}" :disabled="!result" @click="tab='backtest'">Backtest result</button></div></div>
    <p class="strategy-note">Chart SMAs use 3 and 8 observed five-second bars. Arrows show recalculated chart crossovers; “?” means provisional. The account freezes completed bars as receipts arrive; later corrections can make the chart differ from its decision history.</p>
    <form class="backtest-controls" @submit.prevent="run">
      <label>Fast SMA<input aria-label="Fast SMA" type="number" min="1" max="199" v-model.number="fast" required></label>
      <label>Slow SMA<input aria-label="Slow SMA" type="number" min="2" max="200" v-model.number="slow" required></label>
      <label>Initial cash ($)<input aria-label="Initial cash" type="number" min="1" max="1000000000" v-model.number="cash" required></label>
      <label>Order quantity<input aria-label="Order quantity" type="number" min="0.00000001" max="1000000" step="any" v-model.number="quantity" required></label>
      <label>Fee / fill ($)<input aria-label="Fee per fill" type="number" min="0" max="10000" step="any" v-model.number="fee" required></label>
      <label>Slippage (bps)<input aria-label="Slippage basis points" type="number" min="0" max="1000" step="any" v-model.number="slippage" required></label>
      <button class="primary" type="submit" :disabled="busy||!connected">{{busy?'Evaluating…':'Run historical backtest'}}</button>
    </form>
    <div v-if="error" class="banner warning" role="alert">{{error}}</div>
    <label v-if="runs.length" class="saved-runs">Saved runs <select aria-label="Saved backtest" @change="loadRun($event.target.value)"><option value="" disabled selected>Choose a persisted run</option><option v-for="r in runs" :value="r.id" :key="r.id">#{{r.id}} · {{r.symbol}} · through receipt {{r.through_receipt}}</option></select></label>
    <div v-if="current" class="account-result" data-testid="account-result">
      <div class="account-heading"><h3>{{tab==='journal'?'Journal account · '+symbol:'Frozen historical backtest #'+current.id+' · '+current.symbol}}</h3><span>SIMULATED · SMA {{current.config.fast}} / {{current.config.slow}} · receipt ≤ {{current.through}}</span></div>
      <p class="strategy-note">{{tab==='journal'?(packet?.mode==='replay'?'Recorded prefix account; replay is advancing.':'Retrospective journal account; extends when new receipts arrive.'):'Saved result; new observations and corrections cannot alter this run.'}} Initial cash ${{money(current.config.initial_cash)}} · quantity {{current.config.quantity}} · fee ${{money(current.config.fee)}}/fill · {{current.config.slippage_bps}} bps adverse slippage.</p>
      <div class="account-grid">
        <div><span>CASH</span><b>${{money(state.cash)}}</b></div><div><span>POSITION / COST BASIS</span><b>{{state.position}} / ${{money(state.cost_basis)}}</b></div><div><span>REALIZED P&amp;L</span><b>${{money(state.realized_pnl)}}</b></div><div><span>UNREALIZED P&amp;L</span><b>${{money(state.unrealized_pnl)}}</b></div><div><span>EQUITY</span><b>${{money(state.equity)}}</b></div><div><span>TOTAL P&amp;L / RETURN</span><b>${{money(state.total_pnl)}} / {{money(state.return_pct)}}%</b></div><div><span>FEES / MAX DRAWDOWN</span><b>${{money(state.fees)}} / {{money(current.max_drawdown_pct)}}%</b></div><div><span>FILLS / CLOSED TRADES</span><b>{{current.fill_count??current.fills.length}} / {{current.closed_trades}}</b></div>
      </div>
      <p class="strategy-note">{{current.completed_bars}} frozen completed bars · {{current.signals.length}} {{tab==='journal'?'recent ':''}}crossovers · {{current.pending_orders}} pending orders · {{current.ignored_late_revisions}} late observations/revisions excluded from past decisions. Mark: ${{money(state.mark)}}. {{current.completed_bars<current.config.slow?'Warmup: waiting for a full slow-SMA window.':''}}</p>
      <figure v-if="tab==='backtest' && chartPoints" class="equity-chart"><figcaption>ACCOUNT EQUITY · RECEIPT ORDER · ${{money(result.equity_curve[0].equity)}} → ${{money(state.equity)}}</figcaption><svg role="img" aria-label="Backtest account equity by receipt order" viewBox="0 0 1000 155" preserveAspectRatio="none"><line x1="20" y1="132" x2="980" y2="132" stroke="#3c4b3d"/><polyline :points="chartPoints" fill="none" stroke="#c4dfa2" stroke-width="2" vector-effect="non-scaling-stroke"/></svg><div class="equity-labels"><span>{{stamp(result.start_ms)}}</span><span>{{stamp(result.end_ms)}}</span></div></figure>
      <details class="decision-history"><summary>Frozen crossover decisions ({{current.signals.length}} shown)</summary><div class="table-scroll"><table><thead><tr><th>BAR START · UTC</th><th>KNOWN AT RECEIPT</th><th>FAST / SLOW</th><th>SIGNAL</th></tr></thead><tbody><tr v-for="s in current.signals" :key="s.receipt_id+'-'+s.time"><td>{{stamp(s.time*1000)}}</td><td>#{{s.receipt_id}} · {{stamp(s.decision_ms)}}</td><td>{{average(s.fast)}} / {{average(s.slow)}}</td><td>{{s.signal}}</td></tr><tr v-if="!current.signals.length"><td colspan="4">No completed-bar crossovers in this prefix.</td></tr></tbody></table></div></details>
      <h3>Orders &amp; fills <small>{{tab==='journal'?'Latest 20 orders; full history in a saved backtest.':'Complete run history'}}</small></h3>
      <div class="table-scroll"><table aria-label="Simulated order history"><thead><tr><th>ORDER / SIDE</th><th>DECISION → EXECUTION RECEIPT</th><th>STATUS / REASON</th><th>FILL PRICE / QUANTITY</th><th>FEE / REALIZED P&amp;L</th></tr></thead><tbody><tr v-for="o in [...current.orders].reverse()" :key="o.id"><td>#{{o.id}} · {{o.side.toUpperCase()}}</td><td>#{{o.decision_receipt}} → {{o.execution_receipt?'#'+o.execution_receipt:'waiting'}}</td><td>{{o.status}}<small>{{o.reason}}</small></td><td>{{o.price?'$'+money(o.price)+' / '+o.quantity:'—'}}</td><td>{{o.fee!=null?'$'+money(o.fee):'—'}} / {{o.realized_pnl!=null?'$'+money(o.realized_pnl):'—'}}</td></tr><tr v-if="!current.orders.length"><td colspan="5">No orders yet. Full SMA warmup and a side-to-side crossover are required.</td></tr></tbody></table></div>
    </div>
    <details class="assumptions"><summary>Execution assumptions &amp; what the results establish</summary><p>Long only, one fixed-size position, no pyramiding, borrowing, or shorting. Equal SMAs retain their last strict side; the first valid SMA pair establishes a side without trading. Missing intervals are not invented. A signal needs a full SMA window and a completed candle. Completion is evaluated when a receipt arrives; no final bar is force-completed at the end of a run.</p><p>An order waits for a later first-seen quote with source time at or after the decision receipt clock. Duplicate, revised, and delayed pre-decision quotes cannot fill it. Buy prices increase and sell prices decrease by the configured slippage; fees apply to filled orders. Insufficient cash and flat sells are rejected. Pending orders can be superseded. There is no forced final liquidation. Unrealized P&amp;L uses the latest forward source quote, includes entry fees through cost basis, and excludes a hypothetical exit fee.</p><p>Backtests consume the selected instrument’s recorded receipt prefix, with original arrival times. They measure this local observation sample and these execution assumptions. Quote prices do not guarantee executable liquidity. Gaps, provider identity limits, survivorship from the chosen instruments, parameter overfitting, costs, and a short sample limit conclusions. Historical returns do not establish future performance.</p></details>
  </section>
</template>
