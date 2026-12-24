// Public market-data-only spot stream. Retain only closed one-minute candles.
const url='https://data-stream.binance.vision/ws/btcusdt@kline_1m'
const minute=60000
export function closed(msg,end,now){
  const k=msg?.k
  if(msg?.e!=='kline'||k?.s!=='BTCUSDT'||k.i!=='1m'||k.x!==true||
     k.t!==end-minute||k.T!==end-1||now<end)return null
  const prices=[k.o,k.h,k.l,k.c].map(Number)
  if(!prices.every(v=>v>0&&Number.isFinite(v))||
     Math.max(...prices)!==prices[1]||Math.min(...prices)!==prices[2])return null
  return {end,prices,ms:now-end}
}
export function history(rows,end){
  const byTime=new Map(rows.map(r=>[r.end,r]))
  const bars=[]
  for(let i=16;i>=0;i--){
    const bar=byTime.get(end-i*minute)
    if(!bar?.prices)return null
    bars.push(bar.prices)
  }
  return bars
}
export async function capture(end,connect=listen){
  await new Promise(resolve=>setTimeout(resolve,Math.max(0,end-Date.now()-18000)))
  if(Date.now()>=end)return {end,error:'late start'}
  const attempt=()=>connect(end).catch(()=>({end,error:'connection failed'}))
  const result=await attempt()
  if(!['connection failed','stream error','disconnected'].includes(result.error)||
     Date.now()>end-5000)return result
  await new Promise(resolve=>setTimeout(resolve,500))
  return {...await attempt(),retried:true}
}
async function listen(end){
  const controller=new AbortController()
  const timeout=setTimeout(()=>controller.abort(),7500)
  let r
  try{
    r=await fetch(url,{headers:{Upgrade:'websocket','User-Agent':'GlassboxResearch/1.0'},
      redirect:'manual',signal:controller.signal})
  }finally{clearTimeout(timeout)}
  const ws=r.webSocket
  if(!ws)return {end,error:'HTTP '+r.status}
  return new Promise(resolve=>{
    let done=false
    const timer=setTimeout(()=>finish({end,error:'no close'}),Math.max(0,end+6000-Date.now()))
    function finish(result){
      if(done)return
      done=true
      clearTimeout(timer)
      resolve(result)
      try{ws.close(1000,'done')}catch{}
    }
    ws.addEventListener('message',e=>{
      try{
        const bar=closed(JSON.parse(e.data),end,Date.now())
        if(bar)finish(bar)
      }catch{finish({end,error:'bad message'})}
    })
    ws.addEventListener('error',()=>finish({end,error:'stream error'}))
    ws.addEventListener('close',()=>finish({end,error:'disconnected'}))
    ws.accept()
  })
}
