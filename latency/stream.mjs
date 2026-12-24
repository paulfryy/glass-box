// Coinbase Advanced Trade public BTC-USD only. Never persist market data.
const url='https://advanced-trade-ws.coinbase.com'
const history='https://api.coinbase.com/api/v3/brokerage/market/products/BTC-USD/candles'
const sleep=t=>new Promise(resolve=>setTimeout(resolve,Math.max(0,t-Date.now())))
const product='BTC-USD'

export function priorBars(data,end){
  const rows=new Map(data.candles.map(c=>[Number(c.start)*1000,c]))
  const bars=[]
  for(let i=17;i>=2;i--){
    const c=rows.get(end-i*60000)
    if(!c)throw Error('history gap')
    const bar=[c.open,c.high,c.low,c.close].map(Number)
    if(!bar.every(n=>n>0&&Number.isFinite(n))||Math.max(...bar)!==bar[1]||Math.min(...bar)!==bar[2])
      throw Error('bad history')
    bars.push(bar)
  }
  return bars
}

export function aggregator(end){
  let seq,snapshot=false,first,last,open,close,high=-Infinity,low=Infinity
  return (msg,now)=>{
    if(msg.type==='error'||msg.channel==='error')throw Error('subscription failed')
    // Coinbase numbers subscription acknowledgments in the same sequence.
    if(!Number.isSafeInteger(msg.sequence_num))throw Error('missing sequence')
    if(seq!==undefined&&msg.sequence_num!==seq+1)throw Error('sequence gap')
    seq=msg.sequence_num
    if(msg.channel!=='market_trades')return
    if(!snapshot){
      if(now>=end-60000||!msg.events.some(e=>e.type==='snapshot'))throw Error('late subscription')
      snapshot=true
    }
    let rollover=false
    for(const event of msg.events){
      if(event.type==='snapshot')continue
      if(event.type!=='update')throw Error('unknown event')
      for(const trade of event.trades){
        if(trade.product_id!==product)continue
        const t=Date.parse(trade.time)
        if(!Number.isFinite(t))throw Error('bad time')
        if(t>=end){rollover=true;continue}
        if(t<end-60000)continue
        const id=BigInt(trade.trade_id),p=Number(trade.price)
        if(!(p>0&&Number.isFinite(p)))throw Error('bad trade')
        if(first===undefined||id<first){first=id;open=p}
        if(last===undefined||id>last){last=id;close=p}
        high=Math.max(high,p);low=Math.min(low,p)
      }
    }
    if(rollover){
      if(!first||now<end)throw Error('incomplete minute')
      return [open,high,low,close]
    }
  }
}

async function listen(end,row){
  const controller=new AbortController()
  const timeout=setTimeout(()=>controller.abort(),8000)
  let response
  try{
    response=await fetch(url,{headers:{Upgrade:'websocket','User-Agent':'GlassboxResearch/1.0'},
      signal:controller.signal,redirect:'manual'})
  }finally{clearTimeout(timeout)}
  const ws=response.webSocket
  if(!ws)throw Error('WS HTTP '+response.status)
  row.wsUpgrade=true
  const consume=aggregator(end)
  return new Promise((resolve,reject)=>{
    let finished=false
    const timer=setTimeout(()=>finish('stream timeout'),Math.max(1,end+15000-Date.now()))
    function finish(error,bar){
      if(finished)return
      finished=true
      clearTimeout(timer)
      try{ws.close(1000,'done')}catch{}
      if(error)reject(Error(error))
      else resolve(bar)
    }
    ws.addEventListener('message',e=>{
      try{
        const bar=consume(JSON.parse(e.data),Date.now())
        if(bar)finish(null,bar)
      }catch(err){finish(err.message)}
    })
    ws.addEventListener('error',()=>finish('stream error'))
    ws.addEventListener('close',e=>{
      if(!finished){row.wsClose=e.code;row.wsClosedAt=Date.now()-end}
      finish('early disconnect')
    })
    ws.accept()
    ws.send(JSON.stringify({type:'subscribe',product_ids:[product],channel:'market_trades'}))
    ws.send(JSON.stringify({type:'subscribe',channel:'heartbeats'}))
  })
}

export async function stream(end,row,get){
  await sleep(end-78000)
  if(Date.now()>=end-60000){row.wsError='late start';return}
  const live=listen(end,row).catch(e=>{
    row.wsError=/^(WS HTTP \d+|sequence gap|stream timeout|late subscription|subscription failed|stream error|early disconnect|incomplete minute)$/.test(e.message)?e.message:'stream unavailable'
  })
  await sleep(end-52000)
  let previous
  try{
    previous=priorBars(await get(history,{start:end/1000-1020,end:end/1000-60,granularity:'ONE_MINUTE'}),end)
    row.wsHistory=true
  }catch(e){row.wsHistoryError=/^HTTP \d+$/.test(e.message)?e.message:'history gap'}
  const last=await live
  if(!last||!previous)return
  row.ws=Date.now()-end
  if(row.ws>15000){row.wsError='stream timeout';return}
  return previous.concat([last])
}
