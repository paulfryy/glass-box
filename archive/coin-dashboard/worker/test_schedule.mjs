// Run against the Wrangler dry build. No GitHub requests leave this process.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
const code=readFileSync(new URL('./.wrangler/check/index.js',import.meta.url))
const {default:worker}=await import('data:text/javascript;base64,'+code.toString('base64'))
const calls=[]
globalThis.fetch=async (url,init)=>{
  assert.equal(init.method,'POST')
  assert.deepEqual(JSON.parse(init.body),{ref:'main'})
  calls.push(new URL(url).pathname.split('/').at(-2))
  return new Response(null,{status:204})
}
for(const month of [0,6]){
  calls.length=0
  for(let m=0;m<1440;m+=10){
    const scheduledTime=Date.UTC(2027,month,1,0,m)
    const from=calls.length, pending=[]
    for(const cron of ['*/10 * * * *','20 9,21 * * *']){
      await worker.scheduled({scheduledTime,cron},{GITHUB_TOKEN:'test'},{waitUntil:p=>pending.push(p)})
    }
    await Promise.all(pending)
    assert.deepEqual(calls.slice(from),[560,1280].includes(m)?['update.yml','lab.yml']:['update.yml'])
  }
  assert.equal(calls.length,146)
}
console.log('Winter and summer UTC schedules passed, including retired trigger suppression')
