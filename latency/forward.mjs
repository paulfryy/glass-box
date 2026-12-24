export const start=Date.UTC(2026,11,25), end=Date.UTC(2027,0,16)
export const review=Date.UTC(2026,11,24,17)
export function timely(r){
  return r.pre===true && Number.isFinite(r.wsDecision) && r.wsDecision>=0 &&
    Number.isFinite(r.wsReady) && r.wsReady>=r.wsDecision && r.wsReady<=3000
}
export function report(rows,now){
  const times=rows.filter(r=>r.slot>=review && r.slot<review+48*3600000)
  const cohort=rows.filter(r=>r.slot>=start && r.slot<end)
  const released=now>=end+3600000
  return {released,observed:cohort.length,onTime:cohort.filter(timely).length,
    review:times.map(({slot,pre,wsDecision,wsReady,wsError,kalshiError,wsBookError})=>
      ({slot,pre,wsDecision,wsReady,wsError,kalshiError,wsBookError})),
    ...(released?{decisions:cohort.filter(timely).map(r=>({slot:r.slot,...r.privateDecision}))}:{})}
}
