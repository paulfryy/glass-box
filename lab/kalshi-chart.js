(()=>{
  const root=document.querySelector('#equity'), find=q=>root.querySelector(q);
  const {curves}=JSON.parse(document.getElementById('data').textContent);
  const single=new URLSearchParams(location.search).get('size')==='single';
  const series=curves.map(c=>({
    label:c.label,color:['var(--accent)','var(--c5)','var(--c6)','var(--warn)'][c.index],
    dash:['none','8 4','none','3 4'][c.index],points:single&&c.single?c.single:c.hybrid
  }));
  const days=series[0].points.map(p=>p[0]),last=days.length-1,solo=series.length===1;
  const initial=series[0].points[0][1];
  const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
  const day=new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',timeZone:'UTC'});
  const date=i=>i?day.format(new Date(days[i])):'Start';
  const signed=v=>(v>=.005?'+':'')+usd.format(Math.abs(v)<.005?0:v);
  let pnl=false,pos=last,x,y,width,left,right;
  root.innerHTML=`
    <div class="eq-top"><h2>${solo?'Account history':'Compare accounts'}</h2>
      <div class="eq-switch" role="group" aria-label="Chart measure">
        <button type="button" aria-pressed="true">Balance</button>
        <button type="button" aria-pressed="false">Net P&amp;L</button>
      </div>
    </div>
    <div class="eq-values ${solo?'solo':''}"></div>
    <div class="eq-plot" role="slider" tabindex="0" aria-label="Historical day" aria-valuemin="0" aria-valuemax="${last}">
      <svg aria-hidden="true"></svg><span class="eq-date"></span>
    </div>
    <p class="eq-note">Settled results after modeled costs, grouped by UTC entry date. Hover, drag or use the arrow keys to inspect a day.</p>`;
  const plot=find('.eq-plot'),svg=find('.eq-plot svg'),tip=find('.eq-date');
  const buttons=root.querySelectorAll('button');
  for(const s of series){
    const box=document.createElement('div');
    box.innerHTML=`<div class="eq-name"><svg width="30" height="8" aria-hidden="true"><path d="M0 4H30" stroke="${s.color}" stroke-width="3" stroke-dasharray="${s.dash}"/></svg>${s.label}</div><strong></strong><small></small>`;
    find('.eq-values').append(box);
    s.value=box.querySelector('strong');
    s.change=box.querySelector('small');
  }
  function inspect(i){
    pos=Math.max(0,Math.min(last,i));
    tip.textContent=pos?date(pos)+', '+days[pos].slice(0,4)+' UTC':'Starting balance';
    const half=tip.offsetWidth/2;
    tip.style.left=Math.max(half,Math.min(width-half,x(pos)))+'px';
    const lines=[tip.textContent];
    for(const s of series){
      const balance=s.points[pos][1],delta=balance-s.points[Math.max(0,pos-1)][1];
      s.value.textContent=pnl?signed(balance-initial):usd.format(balance);
      s.change.textContent=pos?signed(delta)+' that day':'Before trading';
      s.change.className=delta>=.005?'up':delta<=-.005?'down':'muted';
      lines.push(s.label+' '+s.value.textContent+' '+s.change.textContent);
    }
    plot.setAttribute('aria-valuenow',pos);
    plot.setAttribute('aria-valuetext',lines.join(', '));
    find('.eq-cursor').innerHTML=`<path d="M${x(pos)} 25V${svg.clientHeight-31}" stroke="var(--muted)" opacity=".65"/>`+
      series.map(s=>`<circle cx="${x(pos)}" cy="${y(s.points[pos][1])}" r="4.5" fill="${s.color}" stroke="var(--surface)" stroke-width="2"/>`).join('');
  }
  function draw(){
    width=plot.clientWidth;
    if(!width)return;
    const h=width<530?236:284;
    const balances=series.flatMap(s=>s.points.map(p=>p[1]));
    const min=Math.min(...balances)-initial,max=Math.max(...balances)-initial;
    const rough=(max-min||2)/4,base=10**Math.floor(Math.log10(rough));
    const step=[1,1.5,2,2.5,3,4,5,6,8,10].map(n=>n*base).find(n=>n>=rough);
    const low=Math.floor(min/step-.04),high=Math.ceil(max/step+.04);
    const tick=v=>(pnl&&v>0?'+':'')+(pnl?v:initial+v).toLocaleString('en-US',{
      style:'currency',currency:'USD',minimumFractionDigits:0,maximumFractionDigits:step<1?3:2});
    const ticks=Array.from({length:high-low+1},(_,i)=>low+i);
    left=Math.max(...ticks.map(t=>tick(t*step).length))*7+12;
    right=width-10;
    x=i=>left+(right-left)*i/last;
    y=v=>32+(high-(v-initial)/step)*(h-64)/(high-low);
    svg.setAttribute('height',h);
    const path=s=>s.points.map((p,i)=>(i?'L':'M')+x(i)+' '+y(p[1])).join(' ');
    const every=Math.max(1,Math.ceil(last/Math.max(1,Math.floor((right-left)/70))));
    const labels=days.map((_,i)=>i).filter(i=>i===last||i%every===0&&last-i>=every);
    svg.innerHTML=ticks.map(t=>`<g transform="translate(0 ${y(initial+t*step)})">
      <path d="M${left} 0H${right}" stroke="var(--${t?'line':'muted'})" stroke-dasharray="${t?'none':'3 4'}"/>
      <text x="${left-9}" y="4" text-anchor="end" fill="var(--${t?'muted':'ink'})">${tick(t*step)}</text></g>`).join('')+
      labels.map(i=>`<text x="${x(i)}" y="${h-7}" text-anchor="${i===last?'end':i?'middle':'start'}" fill="var(--muted)">${date(i)}</text>`).join('')+
      (solo?`<path d="${path(series[0])} L${right} ${y(initial)} H${left} Z" fill="${series[0].color}" fill-opacity=".09"/>`:'')+
      series.map(s=>`<path d="${path(s)}" fill="none" stroke="${s.color}" stroke-width="2.5" stroke-linejoin="round" stroke-dasharray="${s.dash}"/>`).join('')+
      '<g class="eq-cursor"></g>';
    inspect(pos);
  }
  buttons.forEach((b,i)=>b.onclick=()=>{
    pnl=i===1;
    buttons.forEach(v=>v.setAttribute('aria-pressed',v===b));
    draw();
  });
  function pick(e){
    const offset=e.clientX-plot.getBoundingClientRect().left;
    inspect(Math.round((offset-left)*last/(right-left)));
  }
  plot.onpointerdown=pick;
  plot.onpointermove=pick;
  plot.onpointerleave=e=>{if(e.pointerType==='mouse')inspect(last)};
  plot.onkeydown=e=>{
    const keys={ArrowLeft:pos-1,ArrowDown:pos-1,ArrowRight:pos+1,ArrowUp:pos+1,Home:0,End:last,Escape:last};
    if(Object.hasOwn(keys,e.key)){e.preventDefault();inspect(keys[e.key])}
  };
  root.hidden=false;
  draw();
  new ResizeObserver(draw).observe(plot);
})();
