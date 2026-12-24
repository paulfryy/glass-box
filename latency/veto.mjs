// Operational pilot only. Slot and receipt offsets in milliseconds.
export const pilotStart=Date.UTC(2026,11,24,17)
export const pilotEnd=Date.UTC(2027,0,16)
export const endpoint='https://data-api.binance.vision/api/v3/klines'
export function binanceBars(rows,end){
  if(!Array.isArray(rows))return null
  const byTime=new Map(rows.map(b=>[b[0],b]))
  if(!byTime.has(end))return null
  const bars=[]
  for(let i=17;i>0;i--){
    const t=end-i*60000,b=byTime.get(t)
    if(!b||b[6]!==t+59999)return null
    const prices=b.slice(1,5).map(Number)
    if(prices.length!==4||!prices.every(x=>x>0&&Number.isFinite(x))||
       Math.max(...prices)!==prices[1]||Math.min(...prices)!==prices[2])return null
    bars.push(prices)
  }
  return bars
}

export function observation(slot,p={}){
  const {binance,coinbase,kraken}=p
  const complete=!!p.ticker && [binance,coinbase,kraken].every(v=>v &&
    Number.isFinite(v.ms)&&v.ms>=0&&[null,'YES','NO'].includes(v.side))
  const ready=complete?Math.max(binance.ms,coinbase.ms,kraken.ms):null
  const eligible=complete&&ready<=3000
  const signal=eligible&&binance.side&&[coinbase,kraken].every(v=>!v.side||v.side===binance.side)
  return {...p,slot,ready,eligible,kept:signal?binance.side:null}
}

export function status(rows,now){
  const due=Math.max(0,Math.min(1+(Math.floor((now-pilotStart-390000)/900000)),
    (pilotEnd-pilotStart)/900000))
  const items=rows.filter(r=>r.slot<pilotStart+due*900000)
  const latest=rows.at(-1)
  const onTime=items.filter(r=>r.eligible).length
  const feeds={}
  for(const name of ['binance','coinbase','kraken']){
    feeds[name]=items.filter(r=>r[name]?.ms>=0&&r[name].ms<=3000).length
  }
  const paired=items.filter(r=>[r.coinbase,r.kraken].every(v=>Number.isFinite(v?.ms)&&v.ms>=0&&v.ms<=3000)).length
  return {start:pilotStart,end:pilotEnd,due,recorded:items.length,onTime,feeds,paired,
    latest:latest&&{slot:latest.slot,ready:latest.ready,binanceError:latest.binanceError,
      binanceMs:latest.binance?.ms,coinbaseMs:latest.coinbase?.ms,krakenMs:latest.kraken?.ms},
    ...(now>=pilotEnd+3600000?{records:items}:{})}
}
