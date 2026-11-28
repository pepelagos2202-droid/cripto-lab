const fs=require('fs'),vm=require('vm'),assert=require('assert');
class Element{
 constructor(){this.children=[];this.events={};this.value='';this.textContent='';this.disabled=false;this.scrollHeight=100;}
 addEventListener(k,f){this.events[k]=f;}
 append(...nodes){for(const n of nodes){n.parent=this;this.children.push(n);}}
 remove(){this.parent.children=this.parent.children.filter(x=>x!==this);}
 replaceChildren(){this.children=[];}
 querySelectorAll(){return this.children;}
 get firstElementChild(){return this.children[0];}
 focus(){}
}
const ids={};for(const id of ['chatform','chatquestion','chatmessages','chatmarket','chatsend','chatclear','chatsuggestions','chatstatus'])ids[id]=new Element();
ids.chatmarket.value='futures:ETH';ids.chatsuggestions.children=[new Element()];
let resolve,reject,calls=0,payload;
const context={document:{getElementById:id=>ids[id],createElement:()=>new Element()},api:(_path,data)=>{calls++;payload=data;return new Promise((a,b)=>{resolve=a;reject=b;});},Date};
vm.runInNewContext(fs.readFileSync('static/chat.js','utf8'),context);
const submit=()=>ids.chatform.events.submit({preventDefault(){}});
(async()=>{
 ids.chatquestion.value='¿Qué modelo?';submit();ids.chatquestion.value='duplicada';submit();assert.equal(calls,1);assert(ids.chatsend.disabled);assert.equal(payload.market,'futures:ETH');
 resolve({answer:'<img src=x onerror=alert(1)>',source:'Estado',market:'futures:ETH',answered_at:100});await new Promise(setImmediate);
 assert.equal(ids.chatmessages.children[1].children[1].textContent,'<img src=x onerror=alert(1)>');assert(!ids.chatsend.disabled);
 ids.chatquestion.value='Mi PnL';submit();reject(Error('Sin conexión'));await new Promise(setImmediate);assert.equal(ids.chatquestion.value,'Mi PnL');assert(!ids.chatsend.disabled);
 ids.chatclear.events.click();assert.equal(ids.chatmessages.children.length,0);
 console.log('PASS: chat suppresses duplicates, preserves market, renders plain text, recovers errors and clears history');
})().catch(e=>{console.error(e);process.exitCode=1;});
