import {stream} from './stream.mjs'
import {endpoint,binanceBars,pilotStart,pilotEnd} from './veto.mjs'
const api='https://external-api.kalshi.com/trade-api/v2/markets'
const btc='https://api.exchange.coinbase.com/products/BTC-USD/candles'
const kraken='https://api.kraken.com/0/public/OHLC'
const sleep=until=>new Promise(resolve=>setTimeout(resolve,Math.max(0,until-Date.now())))
async function get(url,params={}) {
  const r=await fetch(url+'?'+new URLSearchParams(params),{
    headers:{'User-Agent':'GlassboxResearch/1.0 (+https://glassbox.gripe/latency/)',Accept:'application/json'},
    redirect:'manual',cache:'no-store',signal:AbortSignal.timeout(1800)})
  if(!r.ok){
    const err=Error('HTTP '+r.status)
    if(r.status===429){
      const retry=r.headers.get('Retry-After')
      err.wait=!retry?0:/^\d+(\.\d+)?$/.test(retry)?Number(retry)*1000:Date.parse(retry)-Date.now()
    }
    throw err
  }
  return r.json()
}

export function candles(rows,end){
  if(!Array.isArray(rows))return null
  const byTime=new Map(rows.map(b=>[Number(b[0])*1000,b]))
  // Seeing the next minute confirms rollover. Never read its prices.
  if(!byTime.has(end))return null
  const bars=[]
  for(let i=17;i>0;i--){
    const b=byTime.get(end-i*60000)
    if(!b)return null
    const values=[b[3],b[2],b[1],b[4]].map(Number)
    if(values.length!==4||!values.every(x=>x>0&&Number.isFinite(x)))return null
    bars.push(values)
  }
  return bars
}

export function krakenBars(data,end){
  if(data.error?.length)throw Error('Kraken error')
  const rows=data.result?.XXBTZUSD
  if(!Array.isArray(rows)||Number(rows.at(-1)?.[0])*1000!==end)return null
  return candles(rows.map(([t,o,h,l,c])=>[t,l,h,o,c]),end)
}

export function quotes(data,ticker,end){
  const list=data.markets?.find(m=>m.market_ticker===ticker)?.candlesticks||[]
  const out=[]
  for(const ts of [end-60,end]){
    const b=list.find(v=>v.end_period_ts===ts)
    if(b?.yes_bid?.close_dollars==null||b?.yes_ask?.close_dollars==null)return null
    const pair=[Number(b.yes_bid.close_dollars),Number(b.yes_ask.close_dollars)]
    if(!pair.every(x=>x>=0&&x<=1))return null
    out.push(pair)
  }
  return out
}

function cdf(z){
  const x=Math.abs(z),t=1/(1+.2316419*x)
  const tail=Math.exp(-x*x/2)/Math.sqrt(2*Math.PI)*t*(.319381530+t*(-.356563782+
    t*(1.781477937+t*(-1.821255978+t*1.330274429))))
  return z<0?tail:1-tail
}

export const evaluate=(bars,q)=>Boolean(direction(bars,q))
function direction(bars,q){
  const ref=bars[10].reduce((a,b)=>a+b,0)/4
  let yes
  for(let j=0;j<2;j++){
    const [bid,ask]=q[j]
    const logs=bars.slice(j,j+16).map(b=>Math.log(b[3]))
    const returns=logs.slice(1).map((x,i)=>x-logs[i])
    const mean=returns.reduce((a,b)=>a+b,0)/15
    const vol=Math.sqrt(returns.reduce((a,b)=>a+(b-mean)**2,0)/14)
    if(!(vol>0&&ask>bid&&ask-bid<=.050001))return false
    const p=cdf((logs[15]-Math.log(ref))/(vol*Math.sqrt(9-j+1/3)))
    if(!j)yes=p>(bid+ask)/2
    const cost=Math.round((yes?ask:1-bid)*1e5)/1e5
    if(cost<.001||cost>.999||(yes?p:1-p)-cost-Math.ceil(7*cost*(1-cost)-1e-10)/100<.05)return false
  }
  return yes?'YES':'NO'
}

function bookOk(b){
  return ['yes_dollars','no_dollars'].every(k=>b.orderbook_fp?.[k]?.length>0)
}
const reason=e=>/^HTTP \d+$/.test(e.message)?e.message:'request failed'
export async function probe(slot,source=stream,pilot=slot>=pilotStart&&slot<pilotEnd){
  const start=slot/1000, target=slot+360000
  const row={slot,feed:'Coinbase BTC/USD',btc:null,kalshi:null,decision:null,ready:null,pre:false}
  const ms=()=>Date.now()-target
  const streamed=source(target,row,get).catch(()=>{row.wsError='stream unavailable'})
  await sleep(target-12000)
  let ticker
  try{
    const list=await get(api,{series_ticker:'KXBTC15M',status:'open',min_close_ts:start+899,max_close_ts:start+901,limit:10})
    ticker=list.markets.find(m=>Date.parse(m.open_time)===slot)?.ticker
  }catch(e){row.error=reason(e)}
  if(!ticker)return {...row,error:'market '+(row.error||'missing')}
  const votes=pilot?{ticker}:null
  const book=()=>get(api+'/'+encodeURIComponent(ticker)+'/orderbook',{depth:1})
  await sleep(target-950)
  const pre=book().then(b=>{row.pre=ms()>=-1000&&ms()<0&&bookOk(b)}).catch(()=>{})
  await sleep(target)
  row.wake=ms()
  async function poll(name,read){
    let error='not published',limits=0
    const attempts=name==='kraken'?10:14
    for(let i=0;i<attempts&&ms()<15000;i++){
      try{
        const value=await read()
        if(value && ms()<=15000){row[name]=ms();return value}
        error='not published'
      }catch(e){
        error=reason(e)
        if(error==='HTTP 429'){
          row[name+'Limits']=++limits
          const wait=Math.max(1000*2**(limits-1),e.wait)
          if(!Number.isFinite(wait)||limits>3||ms()+wait>=15000)break
          await sleep(Date.now()+wait)
          continue
        }
        if(/^HTTP (4|3)/.test(error))break
      }
      if(i+1<attempts)await sleep(Date.now()+(name==='kraken'?1100:i<7?(name==='btc'?500:250):900))
    }
    row[name+'Error']=error
  }
  const quote=poll('kalshi',async()=>quotes(await get(api+'/candlesticks',{market_tickers:ticker,
      start_ts:target/1000-120,end_ts:target/1000,period_interval:1}),ticker,target/1000))
  async function measure(input,decision,ready,error){
    const [bars,q]=await Promise.all([input,quote,pre])
    if(!bars||!q)return
    const side=direction(bars,q)
    if(ready==='wsReady')row.privateDecision={ticker,side:side||null}
    row[decision]=ms()
    if(votes&&decision!=='decision'){
      votes[decision==='wsDecision'?'coinbase':'kraken']={side:side||null,ms:row[decision]}
    }
    try{
      if(bookOk(await book()))row[ready]=ms()
      else row[error]='empty quote'
    }catch(e){row[error]='quote '+reason(e)}
  }
  async function binance(){
    if(!votes)return
    // Independent public-data check. Never wait on this in the original arms.
    for(const offset of [100,850,1850]){
      await sleep(target+offset)
      if(ms()>3000)break
      try{
        const bars=binanceBars(await get(endpoint,{symbol:'BTCUSDT',interval:'1m',limit:19}),target)
        if(!bars)continue
        const q=await quote
        if(!q)return
        votes.binance={side:direction(bars,q)||null,ms:ms()}
        return
      }catch(e){votes.binanceError=reason(e);return}
    }
    votes.binanceError='rollover unavailable'
  }
  await Promise.all([
    measure(streamed,'wsDecision','wsReady','wsBookError'),
    measure(poll('btc',async()=>candles(await get(btc,{granularity:60,start:new Date(target-17*60000).toISOString(),
      end:new Date(target+60000).toISOString()}),target)),'decision','ready','error'),
    measure(poll('kraken',async()=>krakenBars(await get(kraken,{pair:'XBTUSD',interval:1,
      since:target/1000-1080}),target)),'krakenDecision','krakenReady','krakenBookError'),
    binance()
  ])
  if(votes)row.privatePilot=votes
  return row
}
