import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import vm from 'node:vm'

const html=readFileSync(new URL('../public/latency/index.html',import.meta.url),'utf8')
const code=html.split('<script>').pop().split('</script>')[0].split('async function refresh')[0]
const node=()=>({append(){},prepend(){},replaceChildren(){},setAttribute(){}})
const el={'#data':{textContent:html.match(/<script id="data" type="application\/json">(.*)<\/script>/)[1]}}
const slot=Date.UTC(2026,11,24,0,30)
function apply(time,rows){
  class Clock extends Date {static now(){return time}}
  vm.runInNewContext(code+'render(rows)',{rows,Date:Clock,document:{
    querySelector:s=>el[s]??=node(),createElement:node}})
}
apply(slot,[])
assert.equal(el['#rate'].textContent,'—')
const first={slot,feed:'Coinbase BTC/USD',pre:true,ready:1200,decision:1100,btc:900,kalshi:1100}
apply(slot+1300000,[first])
assert.equal(el['#rate'].textContent,'50.0%')
assert.equal(el['#med'].textContent,'1.200s')
assert.equal(el['#state'].textContent,'Monitoring')
apply(slot+2300000,[first,{slot:slot+900000,feed:first.feed,btcError:'timeout',kalshi:50}])
assert.equal(el['#rate'].textContent,'33.3%')
assert.equal(el['#state'].textContent,'Update overdue')
const second=slot+5400000
apply(second+400000,[{slot:second,feed:first.feed,pre:true,ready:null,btcError:'HTTP 429',krakenReady:1500}])
assert.match(el['#comparison'].textContent,/1 of 1/)
assert.equal(el['#rate'].textContent,'0.0%')
apply(second+400000,[{slot:second,feed:first.feed,pre:true,wsReady:505,ws:100}])
assert.match(el['#stream'].textContent,/0.100s/)
assert.match(el['#comparison'].textContent,/1 of 1/)
const pilot={due:4,recorded:3,onTime:2,feeds:{binance:2,kraken:3,coinbase:3},
 latest:{slot,binanceError:'HTTP 403'}}
vm.runInNewContext(code+'renderPilot(pilot)',{pilot,document:{
 querySelector:s=>el[s]??=node(),createElement:node}})
assert.equal(el['#joint'].textContent,'50.0%')
assert.equal(el['#coinbaseVote'].textContent,'75.0%')
assert.match(el['#jointNote'].textContent,/Binance HTTP 403/)
const spot=vm.runInNewContext(code+'spotStatus',{document:{
 querySelector:s=>el[s]??=node(),createElement:node}})
const feed={end:slot,consecutive:16,ms:109}
assert.match(spot(feed,slot+999999,slot+1000),/Warming up/)
assert.match(spot({...feed,consecutive:17},slot+999999,slot+1000),/Ready/)
assert.match(spot(feed,slot+999999,slot+110000),/overdue/)
assert.match(spot({...feed,error:'timeout'},slot+999999,slot+9000),/Missing close/)
console.log('Timing dashboard checks passed')
