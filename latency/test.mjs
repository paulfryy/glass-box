import assert from 'node:assert/strict'
import {candles,quotes,evaluate,probe as liveProbe,krakenBars} from './probe.mjs'
import {aggregator,priorBars} from './stream.mjs'
const probe=slot=>liveProbe(slot,async()=>bars)
const slot=Date.UTC(2026,11,24,0,15), end=slot+360000
const rows=Array.from({length:18},(_,i)=>[end/1000+(i-17)*60,99,101,100,100+i%2,0])
const data={markets:[{market_ticker:'T',candlesticks:[end/1000-60,end/1000].map(end_period_ts=>
  ({end_period_ts,yes_bid:{close_dollars:'0.10'},yes_ask:{close_dollars:'0.11'}}))}]}
assert.equal(candles(rows.slice(0,17),end),null)
assert.equal(candles(rows.slice(1),end),null)
assert.equal(quotes(data,'wrong',end/1000),null)
assert.equal(quotes(data,'T',end/1000+60),null)
const bars=candles(rows,end)
const history={candles:rows.map(([start,low,high,open,close])=>({start,low,high,open,close}))}
assert.deepEqual(priorBars(history,end),bars.slice(0,16))
assert.throws(()=>priorBars({candles:history.candles.slice(1)},end))
const msg=(n,trades=[])=>({channel:'market_trades',sequence_num:n,events:[{type:n?'update':'snapshot',trades}]})
const trade=(id,t,p)=>({product_id:'BTC-USD',time:new Date(end+t).toISOString(),trade_id:String(id),price:String(p)})
const read=aggregator(end)
read(msg(0),end-70000)
read({channel:'subscriptions',sequence_num:1},end-70000)
read(msg(2,[trade(2,-60000,10),trade(1,-60001,50)]),end-59000)
assert.deepEqual(read(msg(3,[trade(5,0,1000),trade(4,-1,8),trade(3,-40,15)]),end+150),[10,15,8,8])
assert.throws(()=>read(msg(5),end+200),/sequence gap/)
assert.throws(()=>aggregator(end)(msg(0),end-40000),/late subscription/)
const beat=aggregator(end)
beat(msg(0),end-75000)
beat({channel:'subscriptions',sequence_num:1},end-74000)
beat({channel:'subscriptions',sequence_num:2},end-74000)
beat(msg(3,[trade(1,-405,2)]),end-200)
beat({channel:'heartbeats',sequence_num:4},end)
assert.deepEqual(beat(msg(5,[trade(2,1,10)]),end+100),[2,2,2,2])
const krakenData={error:[],result:{XXBTZUSD:rows.map(([t,l,h,o,c])=>[t,o,h,l,c])}}
assert.deepEqual(krakenBars(krakenData,end),bars)
assert.equal(krakenBars(krakenData,end+60000),null)
assert.equal(evaluate(bars,quotes(data,'T',end/1000)),true)
assert.equal(evaluate(bars,[[.1,.3],[.1,.11]]),false)
let now=end-20000
Date.now=()=>now
globalThis.setTimeout=(cb,n)=>setImmediate(()=>{now+=n;cb()})
globalThis.fetch=async(url,init)=>{
  assert.equal(init.method,undefined)
  assert.match(init.headers['User-Agent'],/^GlassboxResearch/)
  now+=50
  let body
  if(url.includes('coinbase.com'))body=rows
  else if(url.includes('kraken.com'))body=krakenData
  else if(url.includes('candlesticks'))body=data
  else if(url.includes('orderbook'))body={orderbook_fp:{yes_dollars:[[.1,1]],no_dollars:[[.89,2]]}}
  else body={markets:[{ticker:'T',open_time:new Date(slot).toISOString()}]}
  return Response.json(body)
}
import {pilotStart,pilotEnd,status,observation} from './veto.mjs'
import {capture,closed,history as closedHistory} from './binance.mjs'
const packet=(t,[o,h,l,c])=>({e:'kline',k:{s:'BTCUSDT',i:'1m',t:t-60000,T:t-1,x:true,o,h,l,c}})
const minuteRows=bars.map((b,i)=>{const t=end+(i-16)*60000;return closed(packet(t,b),t,t+80)})
assert.deepEqual(closedHistory(minuteRows,end),bars)
assert.equal(closedHistory(minuteRows.slice(1),end),null)
assert.equal(closedHistory([...minuteRows.slice(0,-1),{end,error:'gap'}],end),null)
const partial=packet(end,bars[0])
assert.equal(closed(partial,end,end-1),null)
assert.equal(closed(partial,end+60000,end+60000),null)
partial.k.x=false
assert.equal(closed(partial,end,end+1),null)
const result=await probe(slot)
assert.equal(result.privatePilot,undefined)
now=end-20000
const check=await liveProbe(slot,async()=>bars,true,async t=>closedHistory(minuteRows,t))
const pilot=observation(pilotStart,check.privatePilot)
assert.equal(pilot.kept,'YES')
const yes={side:'YES',ms:3000},no={side:'NO',ms:3000},neutral={side:null,ms:3000}
for(const b of [yes,no,neutral])for(const c of [yes,no,neutral])for(const k of [yes,no,neutral]){
  const r=observation(pilotStart,{ticker:'T',binance:b,coinbase:c,kraken:k})
  assert.equal(r.eligible,true)
  assert.equal(r.kept,[c,k].some(v=>v.side&&v.side!==b.side)?null:b.side)
}
assert.equal(observation(pilotStart,{...pilot,kraken:undefined}).eligible,false)
assert.equal(observation(pilotStart,{...pilot,kraken:{...no,ms:3001}}).eligible,false)
const sealed=status([pilot],pilotStart+1400000)
assert.equal(sealed.due,2)
assert.equal(sealed.onTime,1)
assert.equal(status([{...pilot,binance:undefined,eligible:false}],pilotStart+400000).paired,1)
assert.ok(!JSON.stringify(sealed).includes('YES'))
assert.equal(status([pilot],pilotEnd+3600000).records.length,1)
import {report,start,end as cutoff,timely} from './forward.mjs'
assert.equal(result.privateDecision.side,'YES')
const sample={...result,slot:start,wsReady:3000,wsDecision:100}
assert.ok(timely(sample)&&!timely({...sample,wsReady:3001}))
assert.ok(!JSON.stringify(report([sample],cutoff)).includes('YES'))
assert.equal(report([sample],cutoff+3600000).decisions[0].side,'YES')
assert.ok(result.pre&&result.ready>result.decision&&result.decision>=result.kalshi)
assert.ok(result.krakenReady>result.krakenDecision&&result.krakenDecision>=result.kraken)
const good=globalThis.fetch
let blocked=true
globalThis.fetch=async(url,init)=>{
  if(blocked&&url.includes('coinbase.com')){
    blocked=false
    return new Response(null,{status:429,headers:{'Retry-After':'2'}})
  }
  return good(url,init)
}
now=end-20000
const retried=await probe(slot)
assert.ok(retried.btcLimits===1&&retried.ready>=2000)
globalThis.fetch=(url,init)=>url.includes('coinbase.com')?
  Promise.resolve(new Response(null,{status:429,headers:{'Retry-After':'60'}})):good(url,init)
now=end-20000
const limited=await probe(slot)
assert.equal(limited.btcError,'HTTP 429')
assert.equal(limited.ready,null)
assert.ok(limited.krakenReady>0)
assert.ok(limited.wsReady>=limited.wsDecision)
globalThis.fetch=(url,init)=>url.includes('kraken.com')?
  Promise.resolve(new Response(null,{status:403})):good(url,init)
now=end-20000
const otherLimited=await probe(slot)
assert.equal(otherLimited.krakenError,'HTTP 403')
assert.ok(otherLimited.ready>0)
assert.equal(otherLimited.krakenReady,undefined)
now=end-19000
let tries=0
const recovered=await capture(end,async()=>{
  if(++tries===1)throw Error('timeout')
  return minuteRows.at(-1)
})
assert.equal(recovered.retried,true)
assert.deepEqual(recovered.prices,bars.at(-1))
const denied=await capture(end,async()=>({end,error:'HTTP 403'}))
assert.equal(denied.retried,undefined)
now=end
assert.equal((await capture(end)).error,'late start')
console.log('Probe and rate limit checks passed')
