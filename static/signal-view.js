'use strict';
// Pure presentation helpers shared by the dashboard and executable UI tests.
(function(root){
  const esc=v=>String(v??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const labels={SHORT:'ABRIR SHORT · señal',COVER:'CERRAR SHORT · señal',BUY:'COMPRAR · señal',SELL:'CERRAR / VENDER · señal',WAIT:'ESPERAR',HOLD:'MANTENER',UNAVAILABLE:'SIN SEÑAL VIGENTE'};
  function predictionFor(state,key){
    if(state.policy[key]!=='neural')return null;
    const id=state.active[key],p=state.latest_predictions?.[key];
    return p?.data.model===id && p.data.activations?p:null;
  }
  function cards(state,formatDate){
    return Object.entries(state.signal_summary||{}).map(([key,s])=>{
      const action=s.fresh?s.signal_action:'UNAVAILABLE';
      const decision=s.last_decision;
      const outcome=decision?(decision.accepted?(decision.action==='COVER'?'CIERRE SHORT SIMULADO':decision.action==='SHORT'?'APERTURA SHORT SIMULADA':decision.action==='SELL'?'VENTA SIMULADA EJECUTADA':'COMPRA SIMULADA EJECUTADA'):'SIN NUEVA ENTRADA'):'Sin decisión registrada';
      const controls=['SELL','COVER'].includes(s.signal_action)&&!s.management_enabled?'Gestión detenida: el cierre automático no se ejecuta.':!s.entries_enabled?'Nuevas entradas pausadas.':'';
      return '<article class="signalcard"><div class="cardhead"><h2>'+esc(key)+'</h2><strong class="'+(action==='BUY'?'good':action==='SELL'?'bad':'')+'">'+labels[action]+'</strong></div>'+
        '<p>'+esc(s.explanation)+'</p><small>Política: '+esc(s.policy)+' · Modelo: '+esc(s.model||'no aplica')+'</small>'+
        '<small>Cierre de vela: '+esc(formatDate(s.market_time))+' · Evaluación: '+esc(formatDate(s.evaluated_at))+'</small>'+
        '<p class="'+(s.block?'bad':'muted')+'">'+esc(s.block||controls||'Señal evaluada; ejecución sujeta a controles y una decisión por vela.')+'</p>'+
        '<div class="signalresult"><strong>'+outcome+'</strong><small>'+esc(decision?.reason||'Esperando una nueva vela cerrada')+'</small><small>'+esc(formatDate(decision?.t))+'</small></div></article>';
    }).join('')||'<p class="empty">Esperando estado actualizado del motor. Si acabas de instalar la actualización, reinicia el lanzador.</p>';
  }
  function layersFor(a){return [a.standardized,...(a.hidden_layers||[a.hidden]),a.output]}
  const api={labels,predictionFor,cards,layersFor};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.SignalView=api;
})(globalThis);
