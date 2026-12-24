import {DurableObject} from 'cloudflare:workers'
import {probe} from './probe.mjs'
import {report,start,end,review} from './forward.mjs'
import {observation,status,pilotStart,pilotEnd} from './veto.mjs'

export class Timing extends DurableObject {
  async record({privateDecision,privatePilot,...row}){
    const data=await this.ctx.storage.get('recent')||[]
    if(!data.some(r=>r.slot===row.slot)){
      data.push(row)
      this.ctx.storage.sql.exec('CREATE TABLE IF NOT EXISTS samples(slot INTEGER PRIMARY KEY, body TEXT)')
      const sample=row.slot>=start && row.slot<end?{...row,privateDecision}:row
      this.ctx.storage.sql.exec('INSERT OR IGNORE INTO samples VALUES(?,?)',row.slot,JSON.stringify(sample))
      await this.ctx.storage.put('recent',data.sort((a,b)=>b.slot-a.slot).slice(0,96))
    }
    if(row.slot>=pilotStart && row.slot<pilotEnd){
      this.initPilot()
      this.ctx.storage.sql.exec('INSERT OR IGNORE INTO veto VALUES(?,?)',row.slot,
        JSON.stringify(observation(row.slot,privatePilot)))
    }
  }
  initPilot(){
    this.ctx.storage.sql.exec('CREATE TABLE IF NOT EXISTS veto(slot INTEGER PRIMARY KEY, body TEXT)')
  }
  async pilot(){
    this.initPilot()
    const rows=this.ctx.storage.sql.exec('SELECT body FROM veto ORDER BY slot')
    return status(Array.from(rows,r=>JSON.parse(r.body)),Date.now())
  }
  async recent(){return await this.ctx.storage.get('recent')||[]}
  async forward(){
    const rows=this.ctx.storage.sql.exec('SELECT body FROM samples WHERE slot>=? AND slot<? ORDER BY slot',review,end)
    return report(Array.from(rows,r=>JSON.parse(r.body)),Date.now())
  }
}
const log=env=>env.LOG.get(env.LOG.idFromName('v1'))
export default {
  async scheduled(event,env){
    const slot=Math.floor(event.scheduledTime/900000)*900000
    if(slot>=Date.UTC(2027,0,16))return
    const row=await probe(slot).catch(()=>({slot,error:'probe failed'}))
    await log(env).record(row)
  },
  async fetch(req,env){
    const path=new URL(req.url).pathname
    if(req.method!=='GET'||!['/timings','/forward','/pilot'].includes(path))return new Response(null,{status:404})
    const cache=caches.default
    const key=new Request(new URL(path,req.url))
    const previous=await cache.match(key)
    if(previous)return previous
    const res=Response.json(path==='/pilot'?await log(env).pilot():path==='/forward'?await log(env).forward():await log(env).recent(),{headers:{
      'Access-Control-Allow-Origin':'https://glassbox.gripe','Cache-Control':'public, max-age=20'}})
    await cache.put(key,res.clone())
    return res
  }
}
