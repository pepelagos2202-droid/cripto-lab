const assert=require('assert');const help=require('./static/help.js');
function node(id='',parent=null,dataset={},name=''){return {id,parentElement:parent,parentElement:parent,dataset,name,closest(selector){if(selector==='[name]')return this.name?this:null;if(selector.includes('[data-action]'))return Object.keys(this.dataset).length?this:null;if(selector==='#stats > .stat')return this.stat?this:null;return null;}};}
const overview=node('overview'),chart=node('chart',overview),inside=node('',chart);
assert.equal(help.resolve(inside),'chart');assert.equal(help.resolve(node('',overview,{action:'start'})),'start');assert.equal(help.resolve(node('',overview,{job:'calibrate'})),'calibrate');assert.equal(help.resolve(node('',overview,{},'long_threshold')),'field:long_threshold');
assert(help.content('field:long_threshold')[1].includes('no un parámetro aprendido'));
assert.equal(help.resolve(node('',node('assistant'))),'assistant');assert.equal(help.resolve(null),'generic');
for(const key of ['overview','positions','real','research','network','audit','assistant','settings','equity','realized','exposure','balance','chart','sources','signals','report','costs','performance','models','evaluation','features','history','train','calibrate','backtest','collect','collect_stop','start','pause','stop','close','backup']){const t=help.content(key);assert.equal(t.length,5);assert(t.every(x=>typeof x==='string'&&x.length>0));}
console.log('PASS: help resolves nested components, commands, fields and all module explanations');
// Verify interception independently of trading controls.
const fs=require('fs'),vm=require('vm');const handlers={},els={};
for(const id of ['helptoggle','helpdialog','helpclose','helpstatus','shell','helptitle','helpwhat','helphow','helpread','helpsource'])els[id]={textContent:'',open:false,isConnected:true,dataset:{},events:{},classList:{toggle(){}},setAttribute(k,v){this[k]=v;},addEventListener(k,f){this.events[k]=f;},showModal(){this.open=true;},close(){this.open=false;this.events.close?.();},focus(){}};
const document={activeElement:els.helptoggle,getElementById:id=>els[id],addEventListener:(k,f,capture)=>{handlers[k]=f;},querySelectorAll:()=>[]};
vm.runInNewContext(fs.readFileSync('static/help.js','utf8'),{document});
const action={id:'',dataset:{action:'start'},parentElement:null,closest(s){if(s==='#shell')return els.shell;if(s.includes('[data-action]'))return this;return null;}};
const evt=()=>({target:action,preventDefault(){this.prevented=true;},stopImmediatePropagation(){this.stopped=true;}});
let event=evt();handlers.click(event);assert(!event.prevented);assert(!els.helpdialog.open);
els.helptoggle.events.click();event=evt();handlers.click(event);assert(event.prevented&&event.stopped);assert(els.helpdialog.open);assert.equal(els.helptitle.textContent,'Iniciar simulación');
els.helpdialog.close();event=evt();event.key='Enter';handlers.keydown(event);assert(event.prevented&&event.stopped);assert(els.helpdialog.open);
els.helpdialog.close();event=evt();handlers.submit(event);assert(event.prevented&&event.stopped);
els.helpdialog.close();event=evt();event.key='Escape';handlers.keydown(event);assert.equal(els.helptoggle['aria-pressed'],'false');
event=evt();handlers.contextmenu(event);assert(event.prevented);assert(els.helpdialog.open);
console.log('PASS: explanation mode blocks clicks, keyboard activation and form submission; Escape exits; right-click opens help');
