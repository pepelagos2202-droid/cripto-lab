'use strict';
let state=null,csrf='',tab='overview',configLoaded=false,policyPending=false,sessionPending=null,connectionConfirmed=false;
const $=id=>document.getElementById(id),esc=v=>String(v??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=(n,d=2)=>Number(n).toLocaleString('es-GT',{minimumFractionDigits:d,maximumFractionDigits:d});
const date=t=>t?new Date(t*1000).toLocaleString('es-GT'):'No disponible';
function toast(text){$('toast').textContent=text;$('toast').hidden=false;setTimeout(()=>$('toast').hidden=true,6500)}
async function api(path,data){const r=await fetch('/api/'+path,{method:data?'POST':'GET',headers:data?{'Content-Type':'application/json','X-CSRF':csrf}:{},body:data?JSON.stringify(data):undefined});const j=await r.json();if(!r.ok){const e=Error(j.error||r.status);e.status=r.status;throw e}return j}
async function command(action,data){try{await api('command',{action,data});await refresh();toast('Control guardado: '+action)}catch(e){toast(e.message)}}
function table(headers,rows){return rows.length?'<div class="tablewrap"><table><thead><tr>'+headers.map(x=>'<th>'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':'<div class="empty">Sin registros todavía.</div>'}
function detail(title,data){return '<details><summary>'+esc(title)+'</summary><pre>'+esc(JSON.stringify(data,null,2))+'</pre></details>'}
const fields={long_threshold:'Umbral neuronal long (0–1)',short_threshold:'Umbral neuronal short · Futures (menor que long)',capital:'Capital inicial virtual · USDT',spot_pct:'Asignación spot · % (resto futuros)',budget:'Presupuesto por entrada · USDT',leverage:'Apalancamiento futuros · 1–5×',max_positions:'Máximo de posiciones',max_exposure:'Exposición nominal máxima · USDT',risk_pct:'Riesgo estimado por operación · %',daily_loss:'Pérdida diaria · USDT (0 = desactivada)',stop_pct:'Stop · movimiento del precio %',target_pct:'Objetivo · movimiento del precio %',max_minutes:'Duración máxima · minutos',slippage_bps:'Deslizamiento · puntos básicos',history_spread_bps:'Spread histórico · puntos básicos',stale_seconds:'Caducidad de cotización · segundos',poll_seconds:'Intervalo de consultas · segundos'};
function loadConfig(){const c=state.config;$('fields').innerHTML=Object.entries(fields).map(([k,label])=>'<label>'+esc(label)+'<input type="number" step="any" name="'+k+'" value="'+c[k]+'" required '+(state.capital_initialized&&['capital','spot_pct'].includes(k)?'readonly':'')+'></label>').join('');for(const m of ['spot','futures'])$('configform').elements['market_'+m].checked=c.markets.includes(m);for(const b of ['BTC','ETH'])$('configform').elements['symbol_'+b].checked=c.symbols.includes(b);$('configform').elements.auto_start.checked=c.auto_start;configLoaded=true}
function network(){const k=$('networkkey').value,e=SignalView.predictionFor(state,k);const c=$('brain'),ctx=c.getContext('2d');ctx.clearRect(0,0,c.width,c.height);if(!e){$('networkstatus').textContent='Sin inferencia del modelo activo para '+k+'. Política: '+(state.policy[k]||'rules')+'; modelo: '+(state.active[k]||'ninguno')+'. Mantén la recopilación y espera una vela cerrada. No se muestra otra versión.';$('activations').innerHTML='';ctx.fillStyle='#a0afc3';ctx.font='18px Segoe UI';ctx.textAlign='center';ctx.fillText('Esperando activaciones reales',450,180);return}const a=e.data.activations;$('networkstatus').textContent=(state.signal_summary?.[k]?.fresh?'Inferencia vigente · ':'Inferencia histórica / no operativa · ')+'Modelo '+e.data.model+' · '+date(e.t)+' · salida sigmoide original '+num(a.raw_probability??e.data.probability,4)+(a.calibrated_probability!=null?' · salida corregida '+num(a.calibrated_probability,4)+' (calibración sigmoide experimental)':' (experimental, sin calibración)');const angle=Number($('rotation').value)*Math.PI/180,zoom=.7+.3*(Number($('zoom').value)-60)/80;const layers=SignalView.layersFor(a);$('networkstatus').textContent+=' · Arquitectura '+layers.map(l=>l.length).join(' → '); const points=layers.map((layer,l)=>layer.map((v,i)=>{let xx=(l/(layers.length-1)-.5)*660,yy=(i-(layer.length-1)/2)*Math.min(39,250/Math.max(1,layer.length-1));return{x:450+xx*Math.cos(angle)*zoom,y:180+(yy+xx*Math.sin(angle)*.1)*zoom,v}}));ctx.strokeStyle='#2a4353';for(let l=0;l<points.length-1;l++)for(const p of points[l])for(const q of points[l+1]){ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(q.x,q.y);ctx.stroke()}points.forEach(layer=>layer.forEach(p=>{ctx.beginPath();ctx.arc(p.x,p.y,(layers.length>3?8:14)*zoom,0,Math.PI*2);ctx.fillStyle=p.v>=0?'#79cdb0':'#c78093';ctx.globalAlpha=.45+.55*Math.min(1,Math.abs(p.v));ctx.fill();ctx.globalAlpha=1;ctx.fillStyle='#edf6f2';ctx.font=(layers.length>3?'9':'12')+'px Segoe UI';ctx.textAlign='center';ctx.fillText(num(p.v,2),p.x,p.y+4)}));$('activations').innerHTML=table(['Entrada','Valor real'],['retorno 1m','retorno 5m','retorno 20m','volatilidad 20m','rango de vela','volumen relativo 20m'].map((n,i)=>[esc(n),num(a.inputs[i],6)]))+detail('Activaciones de todas las capas y salida',a)}
function render(){const s=state;renderSessionControls(s);$('status').textContent=(s.collecting?'Recopilando':'Recopilación detenida')+' · Entradas '+(s.entries?(Object.keys(s.errors).length||!s.accounting_ok?'bloqueadas temporalmente':'habilitadas'):'pausadas')+' · Gestión '+(s.managing?'activa':'detenida');$('clock').textContent=new Date().toLocaleTimeString('es-GT');const errors=Object.entries(s.errors);$('notice').textContent=errors.length?'Nuevas entradas bloqueadas por errores: '+errors.map(([k,v])=>k+' — '+v).join(' | '):!s.accounting_ok?'Nuevas entradas bloqueadas: contabilidad incoherente.':'';
renderCommandCenter(s);
const unreal=s.positions.reduce((n,p)=>n+p.unrealized,0);$('stats').innerHTML=[['Patrimonio virtual',num(s.equity),'USDT · inicial '+num(s.initial)],['Resultado realizado',num(s.realized),'USDT · comisiones incluidas'],['Exposición nominal',num(s.exposure),'USDT · '+s.positions.length+' posiciones'],['Saldo libre agregado',num(s.accounts.spot+s.accounts.futures),'Spot '+num(s.accounts.spot)+' / Fut. '+num(s.accounts.futures)]].map(([a,b,c])=>'<div class="stat"><span>'+a+'</span><strong>'+b+'</strong><small>'+c+'</small></div>').join('');
$('sources').innerHTML=Object.entries(s.quality).map(([k,v])=>{const q=s.quotes[k];return '<div class="source"><strong>'+esc(k)+'</strong> <span class="'+(v.block?'bad':'good')+'">'+(v.block?'Bloqueado':'Disponible')+'</span><small>'+(q?'Bid '+num(q.bid)+' · Ask '+num(q.ask):'Sin cotización')+'</small><small>'+esc(v.block||'Recepción '+date(q.received))+'</small></div>'}).join('');
$('signals').innerHTML=SignalView.cards(s,date);
$('decisions').innerHTML=table(['Hora','Mercado','Resultado','Motivo'],s.events.filter(e=>e.kind==='decision').slice(0,12).map(e=>[date(e.t),esc(e.data.key),e.data.accepted?(e.data.action==='SHORT'?'ABRIR SHORT':e.data.action==='COVER'?'CERRAR SHORT':e.data.action==='SELL'?'CERRAR LONG':'ABRIR LONG'):'ESPERAR / SIN ENTRADA',esc(e.data.reason)]));
$('positiontable').innerHTML=table(['Mercado / política','Cantidad / nominal','Entrada / margen','PnL flotante','Precio % / margen %','Acción'],s.positions.map(p=>[esc(p.key)+' · '+(p.direction===-1?'SHORT':'LONG')+'<br><small>'+esc(p.policy)+'</small>',num(p.qty,8)+'<br>'+num(p.nominal)+' USDT',num(p.price)+'<br>'+num(p.margin)+' USDT',num(p.unrealized)+' USDT',num(p.unrealized/p.nominal*100)+'% / '+num(p.unrealized/p.margin*100)+'%','<button data-close="'+esc(p.id)+'">Cerrar</button>']));
renderTrades();
renderModelSelection(s);renderEvaluation(s);
$('jobs').innerHTML=s.jobs.map(j=>detail(date(j.t)+' · '+j.data.kind+' · '+j.data.market+':'+j.data.base+' · '+j.status,j.data)).join('')||'<p class="empty">Todavía no hay investigaciones.</p>';
$('quality').innerHTML=table(['Mercado','Velas / huecos','Procedencia','Fecha mercado / recepción'],Object.entries(s.quality).map(([k,v])=>[esc(k),v.candles+' / '+v.gaps,esc(JSON.stringify(v.sources)),date(s.quotes[k]?.market_time)+'<br>'+date(s.quotes[k]?.received)]));
const filter=$('eventfilter').value;$('events').innerHTML=s.events.filter(e=>!filter||e.kind===filter).map(e=>detail('#'+e.id+' · '+date(e.t)+' · '+e.kind,e.data)).join('');if(!configLoaded)loadConfig();chart();if(tab==='network')network()}
async function refresh(){try{const detailsOpen=[...document.querySelectorAll('details[open]')].map(d=>d.querySelector('summary').textContent);state=await api('state');csrf=state.csrf;connectionConfirmed=true;$('login').hidden=true;$('shell').hidden=false;render();for(const d of document.querySelectorAll('details'))if(detailsOpen.includes(d.querySelector('summary').textContent))d.open=true}catch(e){connectionConfirmed=false;renderSessionControls(state);if(e.status===401){state=null;csrf=''}if(!state){$('login').hidden=false;$('shell').hidden=true}else{$('status').textContent='Sin conexión al servidor local';$('notice').textContent=e.message}}}
$('loginform').addEventListener('submit',async e=>{e.preventDefault();try{await api('login',{password:$('password').value});$('password').value='';await refresh()}catch(e){toast(e.message)}});
document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.tab){tab=b.dataset.tab;document.querySelectorAll('.tab').forEach(s=>s.hidden=s.id!==tab);document.querySelectorAll('nav button').forEach(n=>n.classList.toggle('active',n===b));$('title').textContent=b.textContent;if(tab==='network'&&state)network();if(tab==='positions')loadTradeReport()}if(b.dataset.action)await selectSessionControl(b.dataset.action);if(b.dataset.close&&confirm('¿Cerrar esta posición simulada al precio observado actual?'))await command('close',{id:b.dataset.close});if(b.dataset.rules)await selectPolicy({key:b.dataset.rules,policy:'rules'});if(b.dataset.model)await selectPolicy({key:b.dataset.key,policy:'neural',model:b.dataset.model});if(b.dataset.job){const [market,base]=$('researchkey').value.split(':');try{await api('job',{kind:b.dataset.job,market,base,architecture:$('architecture').value});toast('Investigación iniciada. La recopilación puede continuar.');await refresh()}catch(e){toast(e.message)}}});
$('closeall').onclick=()=>{if(confirm('¿Cerrar TODAS las posiciones simuladas? Esta acción registra ejecuciones y realiza el resultado.'))command('close')};
$('configform').onsubmit=async e=>{e.preventDefault();const f=e.target,data={};for(const k of Object.keys(fields))data[k]=Number(f.elements[k].value);data.auto_start=f.elements.auto_start.checked;data.markets=['spot','futures'].filter(k=>f.elements['market_'+k].checked);data.symbols=['BTC','ETH'].filter(k=>f.elements['symbol_'+k].checked);await command('config',data)};
for(const id of ['chartkey','chartwindow','eventfilter'])$(id).onchange=()=>state&&render();for(const id of ['networkkey','rotation','zoom'])$(id).oninput=()=>state&&network();refresh();setInterval(refresh,5000);

let realBusy=false;
async function refreshReal(){
 if(realBusy)return;realBusy=true;
 try{
  const r=await api('real-account');
  let html='<h2>CUENTA REAL · SOLO LECTURA</h2><p>'+esc(r.note)+'</p>';
  if(r.received)html+='<p>Consulta: '+date(r.received)+'</p>';
  for(const [m,v] of Object.entries(r.markets)){
   html+='<h2>'+esc(m)+'</h2>';
   if(v.error){html+='<p class="bad">No disponible: '+esc(v.error)+'. No significa cero órdenes.</p>';continue;}
   html+='<p>'+esc(v.note||'Cantidades de futuros expresadas en contratos.')+'</p><h2>Órdenes abiertas ('+v.orders.length+')</h2>';
   html+=v.orders.length?table(['ID','Mercado','Dirección','Precio','Cantidad','Ejecutada','Estado'],v.orders.map(o=>[esc(o.orderId),esc(o.symbol),esc(m==='spot'?o.side:({1:'Abrir LONG',2:'Cerrar SHORT',3:'Abrir SHORT',4:'Cerrar LONG'}[o.side]||'Desconocida')),esc(o.price),esc(m==='spot'?o.origQty:o.vol),esc(m==='spot'?o.executedQty:o.dealVol),esc(m==='spot'?o.status:o.state)])):'<p>La consulta devolvió cero órdenes abiertas ordinarias.</p>';
   if(v.positions)html+='<h2>Posiciones de futuros ('+v.positions.length+')</h2>'+(v.positions.length?table(['ID','Contrato','Dirección','Contratos','Precio medio','Apalancamiento','Margen'],v.positions.map(o=>[esc(o.positionId),esc(o.symbol),esc(({1:'LONG',2:'SHORT'})[o.positionType]||'Desconocida'),esc(o.holdVol),esc(o.holdAvgPrice),esc(o.leverage),esc(o.im)])):'<p>La consulta devolvió cero posiciones abiertas.</p>');
  }
  $('realresult').innerHTML=html;
 }catch(e){$('realresult').textContent='Consulta no disponible: '+e.message+'; no se muestran datos anteriores como vigentes.'}finally{realBusy=false}
}
$('realform').onsubmit=async e=>{e.preventDefault();const data={market:$('realmarket').value,key:$('realkey').value,secret:$('realsecret').value};$('realkey').value='';$('realsecret').value='';try{await api('real-connect',data);await refreshReal()}catch(e){toast(e.message)}finally{data.key='';data.secret=''}};
$('realrefresh').onclick=refreshReal;
$('realdisconnect').onclick=async()=>{try{await api('real-disconnect',{});await refreshReal()}catch(e){toast(e.message)}};
setInterval(()=>{if(tab==='real'&&state)refreshReal()},20000);

// SVG charts use stored OHLCV and actual simulator fills, never fabricated ticks.
function sessionControls(s){
 return {
  collect:{done:!!s.collecting,label:s.collecting?'Recopilación habilitada':'Conectar y recopilar'},
  collect_stop:{done:!s.collecting,label:s.collecting?'Detener datos':'Datos detenidos'},
  start:{done:!!(s.entries&&s.managing),blocked:!s.collecting,label:s.entries&&s.managing?'Entradas y gestión habilitadas':!s.collecting?'Conecta los datos primero':'Iniciar / reanudar simulación'},
  pause:{done:!s.entries,label:s.entries?'Pausar entradas':'Entradas pausadas'},
  stop:{done:!s.entries&&!s.managing,label:!s.entries&&!s.managing?'Gestión detenida':'Detener gestión'}
 };
}
function renderSessionControls(s){
 const controls=s?sessionControls(s):{};
 document.querySelectorAll('[data-action]').forEach(b=>{
  const c=controls[b.dataset.action];
  b.disabled=!connectionConfirmed||!!sessionPending||!c||c.done||!!c.blocked;
  b.textContent=sessionPending===b.dataset.action?'Confirmando…':c?.label||'Esperando estado…';
  b.classList.toggle('controlconfirmed',!!c?.done);
  b.setAttribute('aria-busy',String(sessionPending===b.dataset.action));
  b.title=!connectionConfirmed?'Esperando conexión y estado confirmado del servidor':sessionPending?'Hay un cambio en curso':c?.done?'Este estado ya está confirmado':c?.blocked?'Conecta la recopilación antes de iniciar':'';
 });
}
async function selectSessionControl(action){
 const c=state&&sessionControls(state)[action];
 if(!connectionConfirmed||sessionPending||!c||c.done||c.blocked)return;
 sessionPending=action;renderSessionControls(state);
 try{
  await api('command',{action});
  state=await api('state');csrf=state.csrf;connectionConfirmed=true;
  render();toast('Estado actualizado: '+sessionControls(state)[action].label);
 }catch(e){connectionConfirmed=false;toast('No se pudo confirmar el estado. Se comprobará de nuevo automáticamente. '+e.message)}
 finally{sessionPending=null;renderSessionControls(state)}
}
function calibrationReport(model){
 const r=model.calibration_report;
 if(!r)return '<p class="muted">SIN CALIBRAR · Salida neuronal experimental.</p>';
 return '<div class="calibrationreport"><span class="modelstatus selected">CALIBRADOR AJUSTADO · EXPERIMENTAL</span><p>'+esc(r.note)+'</p>'+table(['Prueba posterior','Original','Calibrada'],[['Brier ↓',num(r.before.brier,4),num(r.after.brier,4)],['Pérdida logarítmica ↓',num(r.before.log_loss,4),num(r.after.log_loss,4)]])+'<p class="muted">Menor es mejor. Ajuste: '+r.fit_n+' ejemplos · Prueba: '+r.test_n+'. No garantiza rentabilidad.</p><details><summary>Confiabilidad por intervalos</summary>'+table(['Intervalo','Ejemplos','Predicción media','Frecuencia observada'],r.calibrated_bins.map(b=>[num(b.lower,1)+'–'+num(b.upper,1),b.n,num(b.predicted,3),num(b.observed,3)]))+'<p class="muted">Compara predicción y frecuencia observada. Pocos ejemplos por intervalo implican mayor incertidumbre.</p></details></div>';
}
function renderModelSelection(s){
 const disabled=policyPending?' disabled':'';
 $('policies').innerHTML='<p class="muted">Estado confirmado por el servidor. Activar un modelo lo selecciona para evaluar ese mercado; no garantiza una operación.</p>'+Object.keys(s.quality).map(k=>{
  const neural=s.policy[k]==='neural',id=s.active[k],model=s.models.find(m=>m.id===id); 
  return '<div class="policyrow"><div><strong>'+esc(k)+'</strong><small>'+(neural?'Modelo en uso: '+esc(id||'No disponible')+' · '+(model?.data.architecture||[6,8,1]).join(' → '):'Las decisiones usan la estrategia de reglas. Ningún modelo neuronal está en uso.')+'</small></div><span class="modelstatus '+(neural?'selected':'')+'">'+(neural?'RED NEURONAL ACTIVA':'REGLAS ACTIVAS')+'</span>'+(neural?'<button data-rules="'+esc(k)+'"'+disabled+'>Cambiar a reglas</button>':'')+'</div>';
 }).join('');
 $('models').innerHTML='<h2 class="modelheading">Versiones entrenadas</h2>'+ (s.models.map(m=>{
  const k=m.market+':'+m.base,active=s.policy[k]==='neural'&&s.active[k]===m.id;
  return '<div class="modelversion '+(active?'modelselected':'')+'"><div class="cardhead"><strong>'+esc(k)+' · '+esc(m.id)+'</strong><span class="modelstatus '+(active?'selected':'')+'">'+(active?'EN USO · MODELO ACTIVO':'GUARDADO · NO ACTIVO')+'</span></div><p><strong>Arquitectura: '+(m.data.architecture||[6,8,1]).join(' → ')+'</strong> · '+((m.data.architecture||[6,8,1]).length-2)+' capa(s) oculta(s)</p><p class="muted">Evaluación: '+esc(m.data.report.evidence)+'</p>'+(active?'<p class="good">Esta versión ya está seleccionada para '+esc(k)+'. No necesitas activarla otra vez.</p>':'<button data-model="'+esc(m.id)+'" data-key="'+esc(k)+'"'+disabled+'>Usar este modelo en '+esc(k)+'</button>')+calibrationReport(m.data)+detail('Métricas, periodos y reproducibilidad',m.data)+'</div>';
 }).join('')||'<p class="empty">Todavía no hay modelos entrenados.</p>');
}
async function selectPolicy(data){
 if(policyPending)return;
 if(state?.policy[data.key]===data.policy&&(data.policy==='rules'||state.active[data.key]===data.model))return;
 policyPending=true;renderModelSelection(state);
 try{
  await api('command',{action:'policy',data});
  const updated=await api('state');state=updated;csrf=updated.csrf;
  if(updated.policy[data.key]!==data.policy||(data.policy==='neural'&&updated.active[data.key]!==data.model))throw Error('La selección cambió. Revisa el estado confirmado del mercado.');
  render();toast(data.key+': '+(data.policy==='neural'?'modelo '+data.model+' activo.':'reglas activas.'));
 }catch(e){toast('No se pudo confirmar el cambio: '+e.message)}
 finally{policyPending=false;if(state)renderModelSelection(state)}
}
function fillLabel(d){const close=d.effect==='close'||Number.isFinite(d.net);return (close?'CERRAR ':'ABRIR ')+(d.direction===-1?'SHORT':'LONG')+' · '+(d.side==='buy'?'COMPRA':'VENTA')}
function executions(){return (state.trade_events||state.events.filter(e=>e.kind==='fill')).slice().sort((a,b)=>a.id-b.id)}
function chart(){
 const key=$('chartkey').value,all=state.series[key]||[],last=all.at(-1),minutes=Number($('chartwindow').value);
 const rows=last?all.filter(r=>r.t>=last.t-(minutes-1)*60):[],q=state.quotes[key];
 const change=rows.length?(last.c/rows[0].o-1)*100:0;
 $('marketquote').innerHTML='<strong>'+esc(key.split(':')[1])+'/USDT</strong><b>'+(last?num(last.c):'—')+'</b><span class="'+(change>=0?'good':'bad')+'">'+(change>=0?'+':'')+num(change)+'% <small>en la ventana</small></span><small>'+esc(state.quality[key]?.block||(!state.collecting?'Recopilación detenida':'Última recepción: '+date(q?.received)))+'</small>';
 if(!rows.length){$('chart').innerHTML='<div class="empty">Sin velas disponibles. Conecta y recopila datos para ver este mercado.</div>';$('chartcaption').textContent='No se generan precios de ejemplo.';return}
 const start=last.t-(minutes-1)*60,end=last.t+60,fills=executions().filter(e=>e.data.key===key&&e.t>=start&&e.t<end);
 const prices=rows.flatMap(r=>[r.l,r.h]).concat(fills.map(e=>e.data.price));
 const lo=Math.min(...prices),hi=Math.max(...prices),pad=(hi-lo||hi*.001)*.12;
 const x=t=>24+(t-start)/(end-start)*798,y=v=>290-(v-lo+pad)/(hi-lo+2*pad)*260;
 const width=Math.max(2,Math.min(14,798/minutes*.62)),maxvol=Math.max(...rows.map(r=>r.v),1);
 let svg='<svg viewBox="0 0 930 405" role="img" aria-label="Velas de precio, volumen y ejecuciones simuladas de '+esc(key)+'">';
 for(let i=0;i<=4;i++){const v=lo-pad+(hi-lo+2*pad)*i/4,yy=y(v);svg+='<path class="chartgrid" d="M24 '+yy+'H822"/><text x="838" y="'+(yy+4)+'">'+num(v)+'</text>'}
 for(let i=0;i<=4;i++){const t=start+(end-start)*i/4,xx=x(t);svg+='<path class="chartgrid" d="M'+xx+' 24V366"/><text x="'+xx+'" y="390" text-anchor="middle">'+new Date(t*1000).toLocaleTimeString('es-GT',{hour:'2-digit',minute:'2-digit',hour12:false})+'</text>'}
 for(const r of rows){const xx=x(r.t+30),color=r.c>=r.o?'#30d6a4':'#f16d85',top=Math.min(y(r.o),y(r.c));svg+='<g><title>'+esc(date(r.t))+' · O '+num(r.o)+' / H '+num(r.h)+' / L '+num(r.l)+' / C '+num(r.c)+' · Vol '+num(r.v,4)+'</title><path d="M'+xx+' '+y(r.h)+'V'+y(r.l)+'" stroke="'+color+'"/><rect x="'+(xx-width/2)+'" y="'+top+'" width="'+width+'" height="'+Math.max(1.5,Math.abs(y(r.o)-y(r.c)))+'" fill="'+color+'"/><rect x="'+(xx-width/2)+'" y="'+(365-r.v/maxvol*46)+'" width="'+width+'" height="'+Math.max(.5,r.v/maxvol*46)+'" fill="'+color+'" opacity=".45"/></g>'}
 svg+='<path d="M24 '+y(last.c)+'H822" stroke="#8ba6c4" stroke-dasharray="3 5"/><text x="24" y="315">VOLUMEN</text>';
 for(const e of fills){const xx=x(e.t),yy=y(e.data.price),buy=e.data.side==='buy';svg+='<g><title>'+esc(fillLabel(e.data)+' simulada · '+date(e.t)+' · '+num(e.data.price)+' USDT')+'</title><circle cx="'+xx+'" cy="'+yy+'" r="9" fill="'+(buy?'#30d6a4':'#f16d85')+'" stroke="#101925" stroke-width="2"/><text class="fillmark" x="'+xx+'" y="'+(yy+4)+'" text-anchor="middle">'+(buy?'▲':'▼')+'</text></g>'}
 $('chart').innerHTML=svg+'</svg>';
 $('chartcaption').textContent=rows.length+' velas cerradas · '+fills.length+' ejecuciones simuladas en esta ventana · Última vela: '+date(last.t)+'. Pasa el cursor para ver OHLC y operaciones. Los intervalos sin datos quedan vacíos.';
}
function renderTrades(){
 const fills=executions(),closed=fills.filter(e=>Number.isFinite(e.data.net));
 $('fills').innerHTML=table(['Fecha','Mercado','Ejecución simulada','Precio · USDT','Cantidad','Comisión · USDT','Resultado neto'],fills.slice().reverse().map(e=>[date(e.t),esc(e.data.key||'No identificado'),'<span class="tradepill '+(e.data.side==='buy'?'good':'bad')+'">'+fillLabel(e.data)+'</span>',num(e.data.price),num(e.data.qty,8),num(e.data.fee,6),Number.isFinite(e.data.net)?'<strong class="'+(e.data.net>=0?'good':'bad')+'">'+num(e.data.net,4)+'</strong>':'—']));
 if(!closed.length){$('performance').innerHTML='<div class="empty">Todavía no hay cierres simulados. El gráfico aparecerá cuando se registre una salida; no se inventan resultados.</div>';return}
 let total=0;const points=[0,...closed.map(e=>total+=e.data.net)],low=Math.min(...points,0),high=Math.max(...points,0),range=high-low||1;
 const x=i=>40+i/(points.length-1)*780,y=v=>175-(v-low)/range*140;
 const path=points.map((v,i)=>(i?'L':'M')+x(i)+','+y(v)).join(' ');
 $('performance').innerHTML='<div class="performanceheadline"><strong class="'+(total>=0?'good':'bad')+'">'+num(total,4)+' USDT</strong><span>'+closed.length+' cierres registrados · '+closed.filter(e=>e.data.net>0).length+' positivos</span></div><svg class="performancechart" viewBox="0 0 900 220" role="img" aria-label="Resultado neto acumulado por operación cerrada"><path class="chartgrid" d="M40 '+y(0)+'H820"/><path d="'+path+'" fill="none" stroke="'+(total>=0?'#30d6a4':'#f16d85')+'" stroke-width="3"/>'+points.map((v,i)=>'<circle cx="'+x(i)+'" cy="'+y(v)+'" r="3" fill="#b6cce0"><title>'+(i?esc(date(closed[i-1].t)):'Inicio de la ventana')+' · '+num(v,4)+' USDT</title></circle>').join('')+'<text x="40" y="209">Inicio de la muestra</text><text x="650" y="209">Último cierre</text></svg>';
}

function renderCommandCenter(s){
 const root=$('commandcenter');if(!root)return;
 const quality=Object.entries(s.quality),blocked=Object.keys(s.errors).length||!s.accounting_ok||quality.some(([,v])=>v.block);
 const limited=Object.values(s.errors).some(v=>/RateLimited|rate limit/i.test(v));
 const label=!s.collecting?'Recopilación detenida':!s.entries?'Entradas pausadas':blocked?(limited?'Esperando a MEXC':'Entradas bloqueadas'):'Evaluando oportunidades';
 const wait=Math.max(0,...(s.connection||[]).map(c=>c.retry_seconds));
 const desc=limited?'El proveedor limita las consultas. '+(wait?'Próximo intento permitido en aproximadamente '+wait+' s. ':'')+'Reintento automático; no necesitas iniciar otra vez.':blocked?'Se requieren datos vigentes y controles válidos para abrir nuevas posiciones.':!s.entries?'La sesión conserva su historial. Revisa los controles para reanudar entradas.':'Las señales se evalúan por vela. Solo se abre una operación cuando cumple los controles.';
 const fills=executions(),opened=fills.filter(e=>e.data.effect==='open'||(!Number.isFinite(e.data.net)&&e.data.effect!=='close'));
 const longs=opened.filter(e=>e.data.direction!==-1).length,shorts=opened.filter(e=>e.data.direction===-1).length;
 const exposure=s.config.max_exposure>0?Math.min(100,s.exposure/s.config.max_exposure*100):0;
 root.innerHTML='<div class="mission"><span class="eyebrow">CENTRO DE OPERACIONES · CAPITAL VIRTUAL</span><h2><span class="healthdot '+(blocked?'warning':'')+'"></span>'+esc(label)+'</h2><p>'+esc(desc)+'</p><div class="missiontags"><span>'+quality.filter(([,v])=>!v.block).length+'/'+quality.length+' fuentes disponibles</span><span>'+Object.values(s.policy).filter(v=>v==='neural').length+' políticas neuronales</span><span>Consulta REST · no streaming</span></div></div><div class="sessionpulse"><span class="eyebrow">APERTURAS EN LA MUESTRA</span><div class="directioncounts"><div><strong class="good">'+longs+'</strong><span>LONG</span></div><div><strong class="shortcolor">'+shorts+'</strong><span>SHORT</span></div></div><small>Últimas '+fills.length+' ejecuciones registradas</small><div class="riskhead"><span>Exposición nominal</span><b>'+num(exposure,0)+'%</b></div><progress class="risktrack" max="100" value="'+exposure+'" aria-label="Uso del límite de exposición"></progress><small>'+num(s.exposure)+' / '+num(s.config.max_exposure)+' USDT de límite</small></div>';
 $('marketstrip').innerHTML=quality.map(([k,v])=>{const q=s.quotes[k];return '<div class="ticker"><div><strong>'+esc(k.replace(':',' / '))+'</strong><span class="'+(v.block?'bad':'good')+'">'+(v.block?'SIN DATOS VIGENTES':'DISPONIBLE')+'</span></div><b>'+ (q?num(q.bid):'—')+'</b><small>Bid USDT · '+(q?esc(date(q.received)):'Esperando recepción')+'</small>'+miniSeries(s.series?.[k]||[],k)+'</div>'}).join('');
}

function renderEvaluation(s){
 const target=$('evaluationpanel');if(!target)return;
 const metric=v=>Number.isFinite(v)?num(v,4):'No disponible';
 target.innerHTML=Object.entries(s.active).map(([key,id])=>{
  const m=s.models.find(m=>m.id===id);if(!m)return '';
  const d=m.data,r=d.report?.test,n=r?.network,prior=r?.prior,momentum=r?.momentum,c=d.calibration_report;
  const trained=!!n,calibrated=!!d.calibrator;
  const better=n&&prior&&momentum&&n.brier<prior.brier&&n.brier<momentum.brier&&n.log_loss<prior.log_loss&&n.log_loss<momentum.log_loss;
  return '<article class="modelversion"><div class="cardhead"><strong>'+esc(key)+'</strong><span class="modelstatus '+(s.policy[key]==='neural'?'selected':'')+'">'+(s.policy[key]==='neural'?'EN USO':'GUARDADO · POLÍTICA DE REGLAS')+'</span></div><p>Modelo '+esc(id)+' · '+(d.architecture||[6,8,1]).join(' → ')+'</p><div class="missiontags"><span>'+(trained?'ENTRENADO':'SIN EVALUACIÓN')+'</span><span>'+(calibrated?'CALIBRADOR AJUSTADO':'SIN CALIBRAR')+'</span><span>'+(calibrated?'Consultar prueba posterior del calibrador':better?'VENTAJA DESCRIPTIVA EN ESTA PRUEBA':'MEJORA NO DEMOSTRADA')+'</span></div>'+
  (r?'<p class="muted">Prueba original: '+date(r.range?.[0])+' — '+date(r.range?.[1])+' · '+(n?.n||0)+' ejemplos. '+(calibrated?'Estas métricas pertenecen a la red original, antes del calibrador.':'')+'</p>'+table(['Método','Brier ↓','Pérdida logarítmica ↓','Exactitud'],[['Red original',metric(n?.brier),metric(n?.log_loss),Number.isFinite(n?.accuracy)?num(n.accuracy*100)+'%':'—'],['Frecuencia del entrenamiento',metric(prior?.brier),metric(prior?.log_loss),Number.isFinite(prior?.accuracy)?num(prior.accuracy*100)+'%':'—'],['Momentum sencillo',metric(momentum?.brier),metric(momentum?.log_loss),Number.isFinite(momentum?.accuracy)?num(momentum.accuracy*100)+'%':'—']]):'<p>No hay prueba reservada disponible.</p>')+
  (c?'<p>Prueba posterior del calibrador: '+date(c.test_range[0])+' — '+date(c.test_range[1])+'</p>'+table(['Brier original','Brier calibrado','Resultado'],[[metric(c.before.brier),metric(c.after.brier),esc(c.note)]]):'')+'<small>La ventaja descriptiva no demuestra significancia estadística ni rentabilidad. Las etiquetas de cinco minutos pueden solaparse.</small></article>';
 }).join('')||'<p class="empty">Todavía no hay modelos seleccionados.</p>';
}
let tradeReportBusy=false;
function tradeQuery(){
 const q=new URLSearchParams();
 for(const [id,name] of [['trademarket','market'],['tradedirection','direction'],['tradeeffect','effect']])if($(id).value)q.set(name,$(id).value);
 for(const [id,name] of [['tradefrom','from'],['tradeto','to']])if($(id).value){const t=new Date($(id).value).getTime()/1000;if(!Number.isFinite(t))throw Error('Fecha inválida');q.set(name,t)}
 return q.toString();
}
async function loadTradeReport(){
 if(tradeReportBusy)return;tradeReportBusy=true;$('traderefresh').disabled=true;
 try{
  const query=tradeQuery(),r=await api('trades?'+query),s=r.summary;
  $('tradecsv').href='/api/trades.csv?'+query;
  $('tradereportstatus').textContent=r.note+' Consulta: '+new Date().toLocaleTimeString('es-GT')+'. Se muestran '+r.rows.length+' de '+r.total+' ejecuciones; el CSV incluye todas las filtradas.';
  renderProfitDiagnostics(r.diagnostics);
  $('tradesummary').innerHTML=[['Resultado neto de cierres',num(s.net)+' USDT'],['Comisiones del filtro',num(s.fees,4)+' USDT'],['Cierres positivos / negativos',s.wins+' / '+s.losses],['Cierres positivos',s.win_rate==null?'Sin cierres':num(s.win_rate)+'%']].map(([a,b])=>'<div class="stat"><span>'+a+'</span><strong>'+b+'</strong></div>').join('');
  $('tradereport').innerHTML=table(['Fecha','Mercado','Dirección / ejecución','Precio','Cantidad','Comisión','Neto','Motivo / modelo'],r.rows.map(e=>[date(e.t),esc(e.market),esc(e.direction.toUpperCase()+' · '+(e.effect==='open'?'ABRIR':'CERRAR')),num(e.price),num(e.qty,8),num(e.fee,6),e.net==null?'—':num(e.net,4),esc(e.reason)+'<br><small>'+esc(e.model||e.policy||'Sin modelo registrado')+'</small>']));
 }catch(e){$('tradereportstatus').textContent='No se pudo actualizar el informe: '+e.message;$('tradesummary').innerHTML='';$('profitdiagnostics').innerHTML='';$('tradereport').innerHTML=''}
 finally{tradeReportBusy=false;$('traderefresh').disabled=false}
}
if($('tradefilters')){
 $('tradefilters').onsubmit=e=>{e.preventDefault();loadTradeReport()};
 $('tradefilters').onchange=()=>{try{$('tradecsv').href='/api/trades.csv?'+tradeQuery();$('tradereportstatus').textContent='Filtros cambiados. Pulsa Consultar informe para actualizar la tabla.'}catch(e){toast(e.message)}};
}

function miniSeries(rows,key){
 rows=rows.slice(-30);if(rows.length<2)return '<small class="minichartempty">Esperando histórico para la curva</small>';
 const lo=Math.min(...rows.map(r=>r.c)),hi=Math.max(...rows.map(r=>r.c)),first=rows[0].t,last=rows.at(-1).t;
 const path=rows.map((r,i)=>(!i||r.t-rows[i-1].t>60?'M':'L')+(5+(r.t-first)/(last-first||1)*230).toFixed(1)+','+(42-(r.c-lo)/(hi-lo||1)*32).toFixed(1)).join(' ');
 return '<svg class="minichart" viewBox="0 0 240 48" role="img" aria-label="'+esc(key)+' últimos '+rows.length+' cierres de un minuto"><path d="'+path+'"/></svg>';
}
function renderProfitDiagnostics(d){
 const el=$('profitdiagnostics');if(!el)return;if(!d||!d.total.closes){el.innerHTML='<p class="empty">El diagnóstico aparecerá cuando el filtro incluya cierres.</p>';return}
 const t=d.total,f=v=>Number.isFinite(v)?num(v,4):'No disponible';
 const message=t.net<0?(t.gross!=null&&t.gross>0?'Los costes convierten el resultado bruto de la muestra conocida en pérdida. Revisa frecuencia y margen esperado antes de operar.':'El resultado neto es negativo. Revisa señales y salidas; reducir comisiones por sí solo puede no resolverlo.'):'La muestra tiene resultado neto no negativo. Hace falta comprobarlo con datos nuevos antes de atribuir una ventaja a la estrategia.';
 el.innerHTML='<section class="profitlab"><div class="cardhead"><div><span class="eyebrow">LAB / 02 · ECONOMÍA DE LA ESTRATEGIA</span><h2>¿Dónde se va el resultado?</h2></div><span class="badge">DIAGNÓSTICO</span></div><p>'+esc(message)+'</p><div class="costbridge"><div><span>Bruto conocido</span><strong>'+f(t.gross)+'</strong><small>USDT · antes de comisiones</small></div><span class="bridgeoperator">−</span><div><span>Comisiones de ida y vuelta</span><strong>'+f(t.roundtrip_fees)+'</strong><small>USDT · '+t.cost_sample+' cierres con desglose</small></div><span class="bridgeoperator">=</span><div><span>Neto de esa muestra</span><strong>'+f(t.gross==null?null:t.gross-t.roundtrip_fees)+'</strong><small>USDT · sin volver a descontar costes</small></div></div><div class="diagnosticfacts"><p><b>'+f(t.expectancy)+' USDT</b><span>Resultado medio por cierre</span></p><p><b>'+f(t.profit_factor)+'</b><span>Factor de beneficio neto</span></p><p><b>'+t.cost_flipped+' / '+t.cost_sample+'</b><span>Cierres positivos en bruto, no positivos en neto</span></p><p><b>'+t.quick_closes+' / '+t.duration_sample+'</b><span>Cierres en dos minutos o menos</span></p></div>'+table(['Mercado / dirección','Cierres','Neto USDT','Media por cierre','Factor beneficio'],d.groups.map(g=>[esc(g.label),g.closes,f(g.net),f(g.expectancy),f(g.profit_factor)]))+'<details><summary>Motivos de salida y resultado</summary>'+table(['Motivo','Cierres','Neto USDT'],d.reasons.map(g=>[esc(g.label),g.closes,f(g.net)]))+'</details><p class="muted">'+esc(d.note)+'</p><div class="researchroute"><span>01 · Identificar costes y pérdidas</span><span>02 · Probar un cambio en validación</span><span>03 · Comprobar en un periodo nuevo</span></div></section>';
}
