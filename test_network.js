const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(__dirname+'/static/app.js','utf8');
const SignalView=require('./static/signal-view.js');
const nodes={},circles=[];
const ctx={clearRect(){},beginPath(){},moveTo(){},lineTo(){},stroke(){},fill(){},fillText(){},arc(x,y,r){circles.push({x,y,r})}};
const $=id=>nodes[id]??={value:'',innerHTML:'',textContent:''};
Object.assign($('brain'),{width:900,height:360,getContext:()=>ctx});$('networkkey').value='spot:BTC';$('rotation').value='0';$('zoom').value='140';
const a={inputs:Array(6).fill(.1),standardized:Array(6).fill(.1),hidden_layers:[Array(16).fill(.2),Array(8).fill(.3)],hidden:Array(8).fill(.3),output:[.4],raw_probability:.4};
const state={policy:{'spot:BTC':'neural'},active:{'spot:BTC':'new'},latest_predictions:{'spot:BTC':{t:1,data:{model:'new',activations:a,probability:.4}}},signal_summary:{'spot:BTC':{fresh:true}}};
const sandbox=vm.createContext({$,state,SignalView,num:n=>String(n),esc:s=>s,date:t=>String(t),table:()=>'',detail:()=>''});
vm.runInContext(source.slice(source.indexOf('function network(){'),source.indexOf('function render(){')),sandbox);
for(const angle of ['-90','0','90']){
 $('rotation').value=angle;circles.length=0;vm.runInContext('network()',sandbox);
 assert.equal(circles.length,31);assert.ok(circles.every(p=>p.x-p.r>=0&&p.x+p.r<=900&&p.y-p.r>=0&&p.y+p.r<=360));
 assert.match($('networkstatus').textContent,/6 → 16 → 8 → 1/);
}
console.log('PASS: all deep-network nodes render within canvas at maximum zoom and rotation extremes');
