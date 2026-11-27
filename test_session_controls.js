const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const src=fs.readFileSync(__dirname+'/static/app.js','utf8');
const buttons=['collect','collect_stop','start','pause','stop'].map(action=>({dataset:{action},classList:{toggle(){}},setAttribute(){}}));
let release,calls=0;
const ctx=vm.createContext({state:{collecting:false,entries:false,managing:false},connectionConfirmed:true,sessionPending:null,document:{querySelectorAll:()=>buttons},toast(){},render(){},api:async(path)=>{calls++;if(path==='command')await new Promise(r=>release=r);return {collecting:true,entries:false,managing:false,csrf:'test'}}});
vm.runInContext(src.slice(src.indexOf('function sessionControls('),src.indexOf('function renderModelSelection(')),ctx);
const run=s=>vm.runInContext(s,ctx),button=k=>buttons.find(b=>b.dataset.action===k);
(async()=>{
 run('renderSessionControls(state)');assert.equal(button('start').disabled,true);assert.equal(button('collect').disabled,false);
 const first=run("selectSessionControl('collect')");await run("selectSessionControl('collect')");assert.equal(calls,1);assert.ok(buttons.every(b=>b.disabled));
 release();await first;assert.equal(calls,2);assert.equal(button('collect').disabled,true);assert.equal(button('start').disabled,false);
 ctx.state={collecting:true,entries:true,managing:true};run('renderSessionControls(state)');assert.equal(button('start').disabled,true);assert.equal(button('pause').disabled,false);
 ctx.state.entries=false;run('renderSessionControls(state)');assert.equal(button('start').disabled,false);assert.equal(button('pause').disabled,true);assert.equal(button('stop').disabled,false);
 ctx.api=async()=>{throw Error('offline')};await run("selectSessionControl('start')");assert.equal(ctx.connectionConfirmed,false);assert.ok(buttons.every(b=>b.disabled));
 console.log('PASS: disabled redundant actions, pause/resume, duplicate-click suppression, confirmed state and network failure');
})().catch(e=>{console.error(e);process.exitCode=1});
