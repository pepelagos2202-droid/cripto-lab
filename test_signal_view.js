const assert=require('node:assert/strict');
const view=require('./static/signal-view.js');
const prediction={data:{model:'new',activations:{hidden:[.2]},probability:.7}};
const state={policy:{'spot:BTC':'neural'},active:{'spot:BTC':'new'},latest_predictions:{'spot:BTC':prediction}};
assert.equal(view.predictionFor(state,'spot:BTC'),prediction);
assert.equal(view.predictionFor({...state,active:{'spot:BTC':'other'}},'spot:BTC'),null);
assert.equal(view.predictionFor({...state,policy:{'spot:BTC':'rules'}},'spot:BTC'),null);
for(const action of ['BUY','SELL','WAIT','HOLD']){
  const html=view.cards({signal_summary:{'spot:BTC':{fresh:true,signal_action:action,explanation:'fixture <script>',entries_enabled:true,management_enabled:true}}},()=>'-');
  assert.ok(html.includes(view.labels[action]));assert.ok(!html.includes('<script>'));
}
const stale=view.cards({signal_summary:{'spot:BTC':{fresh:false,signal_action:'BUY',block:'Velas caducadas'}}},()=>'-');
assert.ok(stale.includes('SIN SEÑAL VIGENTE'));assert.ok(!stale.includes('COMPRAR · señal'));
const filled=view.cards({signal_summary:{'spot:BTC':{fresh:true,signal_action:'WAIT',last_decision:{accepted:true,action:'SELL',reason:'stop'}}}},()=>'-');
assert.ok(filled.includes('VENTA SIMULADA EJECUTADA'));
console.log('PASS: active-model selection, stale suppression, BUY/SELL/WAIT/HOLD rendering, HTML escaping, actual fill distinction');

assert.deepEqual(view.layersFor({standardized:Array(6),hidden:Array(8),output:[.5]}).map(l=>l.length),[6,8,1]);
assert.deepEqual(view.layersFor({standardized:Array(6),hidden_layers:[Array(16),Array(8)],output:[.5]}).map(l=>l.length),[6,16,8,1]);
