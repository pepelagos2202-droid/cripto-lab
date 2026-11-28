'use strict';
(() => {
 const byId=id=>document.getElementById(id);
 const form=byId('chatform'),input=byId('chatquestion'),messages=byId('chatmessages');
 let busy=false;
 function add(role,text,meta=''){
  const article=document.createElement('article');article.className='chatmessage '+role;
  const title=document.createElement('strong');title.textContent=role==='question'?'Tú':'Asistente local';
  const content=document.createElement('p');content.textContent=text;
  article.append(title,content);
  if(meta){const small=document.createElement('small');small.textContent=meta;article.append(small);}
  messages.append(article);
  while(messages.children.length>40)messages.firstElementChild.remove();
  messages.scrollTop=messages.scrollHeight;
 }
 async function send(){
  if(busy||!input.value.trim())return;
  const question=input.value.trim(),market=byId('chatmarket').value;
  busy=true;byId('chatsend').disabled=true;byId('chatclear').disabled=true;
  byId('chatsuggestions').querySelectorAll('button').forEach(b=>b.disabled=true);
  byId('chatstatus').textContent='Consultando el proyecto…';add('question',question,market);input.value='';
  try{
   const reply=await api('chat',{question,market});
   add('answer',reply.answer,reply.source+' · '+reply.market+' · '+new Date(reply.answered_at*1000).toLocaleString('es-GT'));
   byId('chatstatus').textContent='Respuesta recibida. El estado puede cambiar después de esta consulta.';
  }catch(error){
   add('answer','No pude obtener una respuesta. '+error.message);
   input.value=question;byId('chatstatus').textContent='Pregunta conservada para reintentar. Si la sesión venció, vuelve a entrar.';
  }finally{
   busy=false;byId('chatsend').disabled=false;byId('chatclear').disabled=false;
   byId('chatsuggestions').querySelectorAll('button').forEach(b=>b.disabled=false);input.focus();
  }
 }
 form.addEventListener('submit',event=>{event.preventDefault();send();});
 byId('chatsuggestions').addEventListener('click',event=>{const b=event.target.closest('button');if(b&&!busy){input.value=b.textContent;send();}});
 byId('chatclear').addEventListener('click',()=>{if(!busy){messages.replaceChildren();input.value='';byId('chatstatus').textContent='Conversación eliminada de esta pestaña.';input.focus();}});
})();
