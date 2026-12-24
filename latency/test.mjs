import assert from 'node:assert/strict'
import {candles,quotes,evaluate,probe,krakenBars} from './probe.mjs'
const slot=Date.UTC(2026,11,24,0,15), end=slot+360000
const rows=Array.from({length:18},(_,i)=>[end/1000+(i-17)*60,99,101,100,100+i%2,0])
const data={markets:[{market_ticker:'T',candlesticks:[end/1000-60,end/1000].map(end_period_ts=>
  ({end_period_ts,yes_bid:{close_dollars:'0.10'},yes_ask:{close_dollars:'0.11'}}))}]}
assert.equal(candles(rows.slice(0,17),end),null)
assert.equal(candles(rows.slice(1),end),null)
assert.equal(quotes(data,'wrong',end/1000),null)
assert.equal(quotes(data,'T',end/1000+60),null)
const bars=candles(rows,end)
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
const result=await probe(slot)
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
globalThis.fetch=(url,init)=>url.includes('kraken.com')?
  Promise.resolve(new Response(null,{status:403})):good(url,init)
now=end-20000
const otherLimited=await probe(slot)
assert.equal(otherLimited.krakenError,'HTTP 403')
assert.ok(otherLimited.ready>0)
assert.equal(otherLimited.krakenReady,undefined)
console.log('Probe and rate limit checks passed')
