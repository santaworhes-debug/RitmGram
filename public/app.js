'use strict';
const $=q=>document.querySelector(q), $$=q=>[...document.querySelectorAll(q)];
const paths={
 menu:'M3 5h18M3 12h18M3 19h18',
 new:'M13 5H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8M17 3l4 4-10 10-5 1 1-5z',
 search:'M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0m-2 6 6 6',
 back:'M20 12H4m7-7-7 7 7 7',close:'M5 5l14 14M19 5 5 19',
 more:'M12 5h.01M12 12h.01M12 19h.01',
 eye:'M2 12Q12-4 22 12 12 28 2 12M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
 smile:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M8 14q4 6 8 0M8 9v1m8-1v1',
 clip:'M20 11 11 20a6 6 0 0 1-8-9l9-9a4 4 0 0 1 6 6l-9 9a2 2 0 1 1-3-3l9-9',
 send:'M3 3l19 9-19 9 3-9zm4 9h14',
 saved:'M5 21V5q0-2 2-2h10q2 0 2 2v16l-7-5z',
 dm:'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21q0-7 8-7t8 7',
 group:'M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M2 21q0-7 7-7t7 7M16 4q6 3 0 7m2 4q4 1 4 6',
 channel:'M3 9h4l13-6v17L7 15H3zM7 9v6l2 6h4l-2-5',
 moon:'M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11',
 logout:'M10 4H4v16h6M9 12h12m-5-5 5 5-5 5',
 pin:'M14 2l8 8-3 1-5 5-1 5L3 11l5-1 5-5zM8 16l-6 6',
 archive:'M3 4h18v5H3zM5 9v11h14V9M10 13h4',
 down:'M12 4v16m-7-7 7 7 7-7',
 reply:'M10 5 2 12l8 7v-5q8-1 12 5-1-11-12-10z',
 forward:'M14 5l8 7-8 7v-5q-8-1-12 5Q3 8 14 9z',
 trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
 copy:'M8 8h13v13H8zM15 5V2H3v13h2',
 sent:'M4 12l5 5L20 6',read:'M1 12l5 5L17 6M10 16l2 2L23 7',
 file:'M6 2h8l6 6v14H5V2zM14 2v7h6M9 14h7M9 17h4'
};
const svg=n=>'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="'+(n==='more'?4:1.9)+'" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[n]+'"/></svg>';
for(const el of $$('.icon')) el.innerHTML=svg(({find:'search'})[el.id]||el.id||'close');
$('#searchbar').insertAdjacentHTML('afterbegin',svg('search'));
const esc=s=>String(s??'').replace(/[<>&"']/g,x=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&#39;'}[x]));
const txt=$('textarea'), modal=$('#modal'), pop=$('#pop'), flow=$('#flow'), gate=$('#gate');
const time=t=>t?new Date(t*1000).toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'}):'';
const day=t=>new Date(t*1000).toLocaleDateString('ru-RU',{day:'numeric',month:'long',year:'numeric'});
const short=t=>!t?'':day(t)===day(Date.now()/1000)?time(t):new Date(t*1000).toLocaleDateString('ru-RU',{day:'numeric',month:'short'});
const setTheme=v=>{document.documentElement.classList.toggle('dark',v);localStorage.theme=v?'dark':'light'};
setTheme(localStorage.theme==='dark');
let me,room,chats=[],messages=[],tab=0,archived=false,editing,replying,query='',users=[],busy=false;
let toastTimer,queryTimer,searchTimer,stamp=0,viewId=0;
function toast(msg){
 if(modal.open){let el=$('#modal .notice');if(el)el.textContent=msg;return}
 $('#toast').textContent=msg;$('#toast').hidden=false;clearTimeout(toastTimer);
 toastTimer=setTimeout(()=>$('#toast').hidden=true,3500);
}
function run(fn){return async e=>{try{await fn(e)}catch(err){toast(err.message)}}}
async function api(path,data,raw=false){
 const init=data===undefined?{}:{method:'POST',headers:{'X-RitmGram':'1','Content-Type':raw?'application/octet-stream':'application/json'},body:raw?data:JSON.stringify(data)};
 const r=await fetch('/api/'+path,init);
 if(r.status===401&&me){me=null;location.reload()}
 const v=await r.json().catch(()=>({error:r.status===429?'Слишком много попыток. Подождите минуту.':'Сервис временно недоступен'}));
 if(!r.ok||v.error) throw Error(v.error||'Ошибка сервера');
 return v
}
let signup=false;
for(const el of [$('#login'),$('#signup')])el.onclick=()=>{
 signup=el.id==='signup';
 $('#login').classList.toggle('active',!signup);$('#signup').classList.toggle('active',signup);
 $('#namebox').hidden=$('#hint').hidden=!signup;gate.elements.name.required=signup;
 $('#enter').textContent=signup?'Создать аккаунт':'Войти';$('#error').textContent='';
 gate.elements.pass.autocomplete=signup?'new-password':'current-password'
};
$('#eye').onclick=()=>{let p=gate.elements.pass;p.type=p.type==='password'?'text':'password';$('#eye').title=p.type==='text'?'Скрыть пароль':'Показать пароль'};
gate.onsubmit=async e=>{
 e.preventDefault();$('#error').textContent='';$('#enter').disabled=true;
 let data=Object.fromEntries(new FormData(gate));data.signup=signup;
 try{const u=await api('auth',data);gate.reset();start(u)}catch(e){$('#error').textContent=e.message}
 finally{$('#enter').disabled=false}
};
function avatar(d){
 const initials=d.name.trim().split(/\s+/).slice(0,2).map(s=>Array.from(s)[0]).join('').toUpperCase();
 return '<div class="avatar" style="--h:'+(d.kind==='saved'?209:Math.abs(d.id*137)%360)+'">'+(d.kind==='saved'?svg('saved'):esc(initials))+'</div>'
}
function sub(d){return d.kind==='saved'?'Личные заметки и файлы':d.login?'@'+d.login:d.kind==='channel'?'Канал':d.members?'Участников — '+d.members:'Группа'}
function label(d,desc){return avatar(d)+'<div class="details"><strong>'+esc(d.name)+'</strong><span>'+esc(desc||sub(d))+'</span></div>'}
function row(d){return '<button class="row '+(room?.id===d.id?'current':'')+'" data-id="'+d.id+'">'+label(d,d.last)+'<div class="meta"><time>'+short(d.time)+'</time>'+(d.unread?'<b class="badge">'+d.unread+'</b>':d.pinned?svg('pin'):'')+'</div></button>'}
function entry(icon,label,danger=false){return '<button class="entry '+(danger?'danger':'')+'">'+svg(icon)+esc(label)+'</button>'}
function renderList(){
 const q=$('#query').value.toLowerCase().trim().replace(/^@/,'');
 let items=chats.filter(d=>(q||!!d.archived===archived)&&(!tab||d.kind===['','dm','group','channel'][tab])&&(d.name+' '+d.login).toLowerCase().includes(q));
 let others=users.filter(d=>!items.some(i=>i.id===d.id));
 $('#list').innerHTML=(archived?entry('back','Выйти из архива'):'')+items.map(row).join('')+(q&&others.length?'<div class="caption">Люди</div>'+others.map(row).join(''):'')+(!items.length&&!others.length?'<div class="tip">'+(q?'Ничего не найдено':'Здесь пока нет чатов')+'</div>':'');
 for(let el of $$('#list .row')){
  let d=[...items,...others].find(d=>d.id===+el.dataset.id);
  el.onclick=run(()=>openChat(d));el.oncontextmenu=e=>{e.preventDefault();roomMenu(e,d)}
 }
 if(archived)$('#list .entry').onclick=()=>{archived=false;renderList()}
}
function header(){
 $('#info').innerHTML=label(room);
 $('#bottom').hidden=room.kind==='channel'&&!room.owner;
}
async function refresh(){
 let k=++stamp,ds=await api('chats');if(k!==stamp)return;
 chats=ds;
 if(room){room=chats.find(d=>d.id===room.id)||room;header()}
 renderList();
 const n=ds.reduce((a,d)=>a+(d.unread||0),0);
 document.title=(n?'('+n+') ':'')+'RitmGram'
}
$('#query').oninput=e=>{
 const q=e.target.value.trim();users=[];renderList();clearTimeout(queryTimer);
 queryTimer=setTimeout(run(async()=>{if(q.length>=2){const ds=await api('people?q='+encodeURIComponent(q));if($('#query').value.trim()===q){users=ds.map(d=>({...d,kind:'dm'}));renderList()}}}),300)
};
$$('nav button').forEach((el,i)=>el.onclick=()=>{$('nav .selected').classList.remove('selected');el.classList.add('selected');tab=i;renderList()});
function popup(e,entries){
 pop.hidden=false;
 pop.innerHTML=entries.map(a=>entry(a[0],a[1],a[3])).join('');
 [...pop.children].forEach((el,i)=>el.onclick=run(()=>{pop.hidden=true;return entries[i][2]()}));
 locate(e)
}
function locate(e){
 let r=e.currentTarget?.getBoundingClientRect();
 pop.style.left=Math.max(6,Math.min(innerWidth-pop.offsetWidth-7,e.clientX||r?.left||10))+'px';
 pop.style.top=Math.max(6,Math.min(innerHeight-pop.offsetHeight-7,e.clientY||r?.bottom||10))+'px';
}
document.addEventListener('pointerdown',e=>{if(!pop.contains(e.target))pop.hidden=true});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){pop.hidden=true;if(!modal.open)clearPreview()}});
function dialog(title,html){
 modal.innerHTML='<header><h2>'+esc(title)+'</h2><button class="icon" title="Закрыть">'+svg('close')+'</button></header>'+html+'<small class="notice danger"></small>';
 $('#modal header button').onclick=()=>modal.close();
 if(!modal.open)modal.showModal()
}
modal.onclick=e=>{if(e.target===modal&&e.clientX<modal.getBoundingClientRect().left)modal.close()};
function confirmAction(title,label,fn){
 dialog(title,'<button class="primary">'+esc(label)+'</button>');
 $('#modal .primary').onclick=run(async()=>{await fn();modal.close()})
}
function choose(title,ds,fn){
 dialog(title,ds.map(row).join('')||'<p>Чатов пока нет</p>');
 $$('#modal .row').forEach((el,i)=>el.onclick=run(async()=>{await fn(ds[i]);modal.close()}))
}
function newChat(kind='dm'){
 const dm=kind==='dm',selected=new Map();
 dialog(dm?'Новый чат':kind==='group'?'Новая группа':'Новый канал',
  (dm?entry('group','Создать группу')+entry('channel','Создать канал'):'<label>Название<input id="title" maxlength="60" placeholder="Введите название"></label>')+
  '<label>Поиск по @имени<input id="who" type="search" placeholder="Введите минимум 2 символа" autocapitalize="off"></label><div id="chosen"></div><div id="results"></div>'+
  (dm?'':'<button class="primary">Создать</button>'));
 if(dm){$$('#modal .entry').forEach((el,i)=>el.onclick=()=>newChat(i?'channel':'group'))}
 function show(){
  $('#chosen').innerHTML=[...selected.values()].map(d=>'<button>@'+esc(d.login)+' ×</button>').join('');
  $$('#chosen button').forEach((el,i)=>el.onclick=()=>{selected.delete([...selected.keys()][i]);show()})
 }
 function result(ds){
  $('#results').innerHTML=ds.map(row).join('')||'<p>Пользователи не найдены</p>';
  $$('#results .row').forEach((el,i)=>el.onclick=run(async()=>{
   let d=ds[i];if(dm){modal.close();await openChat(d)}
   else{selected.set(d.id,d);show();$('#who').value='';$('#who').focus()}
  }))
 }
 let timer;const input=$('#who'),recent=chats.filter(d=>d.kind==='dm');
 if(recent.length)result(recent);
 input.oninput=()=>{clearTimeout(timer);timer=setTimeout(run(async()=>{
  let q=input.value.trim();let ds=q.length<2?recent:(await api('people?q='+encodeURIComponent(q))).map(d=>({...d,kind:'dm'}));
  if(input===$('#who')&&q===input.value.trim())result(ds)
 }),260)};
 if(dm)input.focus();
 else $('#modal .primary').onclick=run(async e=>{
  const btn=e.currentTarget;btn.disabled=true;
  try{
   const r=await api('create',{title:$('#title').value,kind,people:[...selected.keys()]});
   await refresh();modal.close();
   await openChat(chats.find(d=>d.id===r.id)||{id:r.id,name:$('#title').value,kind,owner:true})
  }finally{btn.disabled=false}
 })
}
$('#new').onclick=$('#start').onclick=()=>newChat();
$('#menu').onclick=e=>popup(e,[
 ['dm',me.name,()=>dialog('Мой профиль',avatar(me)+'<h2>'+esc(me.name)+'</h2><p>@'+esc(me.login)+'</p>')],
 ['saved','Избранное',()=>openChat(chats.find(d=>d.id===me.id))],
 ['group','Создать группу',()=>newChat('group')],['channel','Создать канал',()=>newChat('channel')],
 ['archive',archived?'Все чаты':'Архив',()=>{archived=!archived;$('#query').value='';users=[];$('nav button').click()}],
 ['moon',localStorage.theme==='dark'?'Светлая тема':'Тёмная тема',()=>setTheme(localStorage.theme!=='dark')],
 ['logout','Выйти',()=>confirmAction('Выйти из аккаунта?','Выйти',async()=>{await api('logout',{});location.reload()}),true]
]);
function roomMenu(e,d){
 const pref=async field=>{await api('pref',{id:d.id,field,value:!d[field]});await refresh()};
 popup(e,[['pin',d.pinned?'Открепить':'Закрепить',()=>pref('pinned')],['archive',d.archived?'Из архива':'В архив',()=>pref('archived')]])
}
$('#more').onclick=e=>roomMenu(e,room);
$('#info').onclick=()=>dialog('Информация',avatar(room)+'<h2>'+esc(room.name)+'</h2><p>'+esc(sub(room))+'</p>');
let drafts=new Map(),historySerial=0,morePages=true,seenKey='',lastRead=0;
function resize(){txt.style.height='auto';txt.style.height=txt.scrollHeight+'px'}
txt.oninput=()=>{resize();if(!editing&&room)drafts.set(room.id,txt.value)};
function clearPreview(){
 if(editing){txt.value=drafts.get(room.id)||'';resize()}
 editing=replying=null;$('#preview').hidden=true
}
function preview(m,edit){
 clearPreview();
 if(edit){editing=m;txt.value=m.body;resize()}else replying=m;
 $('#preview').hidden=false;
 $('#preview').innerHTML='<div class="details"><strong>'+(edit?'Редактирование':'Ответ')+'</strong><span>'+esc(m.body||m.file?.name)+'</span></div><button class="icon">'+svg('close')+'</button>';
 $('#preview button').onclick=clearPreview;txt.focus()
}
async function openChat(d){
 if(!d)return;
 if(!room&&matchMedia('(max-width:740px)').matches)history.pushState({chat:true},'');
 clearPreview();room=d;viewId++;seenKey='';lastRead=0;messages=[];morePages=true;
 query='';$('#searchline input').value='';$('#searchline').hidden=true;
 $('#app').classList.add('open');$('#empty').hidden=true;$('#head').hidden=flow.hidden=false;
 $('#messages').innerHTML='<div class="day">Загрузка…</div>';
 header();renderList();txt.value=drafts.get(d.id)||'';resize();
 if(innerWidth>740)txt.focus();
 await loadMessages(true)
}
function back(){
 clearPreview();viewId++;room=null;$('#app').classList.remove('open');$('#empty').hidden=false;
 $('#head').hidden=$('#bottom').hidden=flow.hidden=$('#down').hidden=$('#searchline').hidden=true;
 renderList()
}
$('#back').onclick=()=>history.state?.chat?history.back():back();
window.addEventListener('popstate',back);
$('#find').onclick=()=>{$('#searchline').hidden=false;$('#searchline input').focus()};
async function search(val){
 query=val.trim();messages=[];morePages=true;viewId++;await loadMessages(true)
}
$('#searchline input').oninput=e=>{clearTimeout(searchTimer);searchTimer=setTimeout(run(()=>search(e.target.value)),350)};
$('#searchline button').onclick=run(()=>{clearTimeout(searchTimer);$('#searchline').hidden=true;$('#searchline input').value='';return search('')});
function renderMessage(m){
 if(m.system)return '<div class="day">Событие чата</div>';
 let html='';
 if(!m.mine&&room.kind==='group')html+='<div class="author">'+esc(m.sender)+'</div>';
 if(m.reply){
  const origin=messages.find(x=>x.id===m.reply);
  html+='<div class="quote" data-reply="'+m.reply+'">'+esc(origin?.body||origin?.file?.name||'Исходное сообщение')+'</div>'
 }
 if(m.file){
  const f=m.file,u='/api/file/'+room.id+'/'+m.id;
  if(f.type==='image')html+='<a href="'+u+'" target="_blank" rel="noopener"><img src="'+u+'" alt="'+esc(f.name)+'"></a>';
  if(f.type==='audio')html+='<audio controls preload="none" src="'+u+'"></audio>';
  html+='<a class="file" href="'+u+'?save" download>'+svg('file')+'<span>'+esc(f.name)+'<small>'+Math.ceil(f.size/1024)+' КБ</small></span></a>'
 }
 let body=m.body.split(/(https?:\/\/[^\s<>"']+)/gi).map((s,i)=>i%2?'<a rel="noopener noreferrer" target="_blank" href="'+esc(s)+'">'+esc(s)+'</a>':esc(s)).join('');
 return '<div class="bubble '+(m.mine?'mine':'')+'" data-mid="'+m.id+'">'+html+'<span class="body">'+body+'</span><time>'+(m.edited?'изм. ':'')+time(m.at)+(m.mine?svg(m.id<=room.read||room.id===me.id?'read':'sent'):'')+'</time></div>'
}
function messageMenu(e,m){
 if(e.target.closest('a,audio'))return;
 const origin=e.target.closest('.quote');
 if(origin){
  const target=$('[data-mid="'+origin.dataset.reply+'"]');
  if(target){target.scrollIntoView({block:'center',behavior:'smooth'});target.animate([{opacity:.3},{opacity:1}],500)}
  else toast('Загрузите предыдущие сообщения');
  return
 }
 e.preventDefault();
 const id=room.id;
 let entries=[];
 if(!$('#bottom').hidden)entries.push(['reply','Ответить',()=>preview(m,false)]);
 if(m.body)entries.push(['copy','Скопировать',async()=>{await navigator.clipboard.writeText(m.body);toast('Скопировано')}]);
 entries.push(['forward','Переслать',()=>choose('Переслать в чат',chats.filter(d=>d.kind!=='channel'||d.owner),async d=>{
  await api('action',{op:'forward',id,mid:m.id,to:d.id});await refresh();await openChat(d)
 })]);
 if(m.mine){
  if(m.body)entries.push(['new','Изменить',()=>preview(m,true)]);
  entries.push(['trash','Удалить',()=>confirmAction('Удалить сообщение для всех?','Удалить',async()=>{
   await api('action',{op:'delete',id,mid:m.id});await refresh();await loadMessages()
  }),true])
 }
 popup(e,entries)
}
function paint(){
 let last='';
 $('#messages').innerHTML=(morePages?'<button class="day" id="older">Загрузить ещё</button>':'')+(messages.map(m=>{
  let d=day(m.at),s=d!==last?'<div class="day">'+d+'</div>':'';last=d;return s+renderMessage(m)
 }).join('')||'<div class="day">'+(query?'Ничего не найдено':'Здесь пока нет сообщений')+'</div>');
 if($('#older'))$('#older').onclick=run(()=>loadMessages(false,true));
 for(const el of $$('.bubble')){
  const m=messages.find(x=>x.id===+el.dataset.mid);
  el.oncontextmenu=el.onclick=e=>messageMenu(e,m)
 }
}
function bottom(){flow.scrollTop=flow.scrollHeight}
$('#down').onclick=bottom;
flow.onscroll=()=>{$('#down').hidden=flow.scrollHeight-flow.scrollTop-flow.clientHeight<240};
async function mark(){
 const last=messages.at(-1);
 if(!room||query||document.hidden||!last||last.mine||!room.unread)return;
 let key=room.id+'-'+last.id;if(key===seenKey)return;seenKey=key;
 try{await api('read',{id:room.id,mid:last.id});await refresh()}catch(e){seenKey='';throw e}
}
async function loadMessages(force=false,older=false){
 if(!room)return;
 const token=++historySerial,view=viewId,before=older?messages[0]?.id:0;
 const ds=await api('messages/'+room.id+'?q='+encodeURIComponent(query)+'&before='+(before||0));
 if(view!==viewId||token!==historySerial)return;
 let next=older?[...ds,...messages]:ds.length===50?[...messages.filter(m=>m.id<ds[0].id),...ds]:ds;
 if(older||next.length<=50)morePages=ds.length===50;
 let redraw=force||older||lastRead!==room.read||JSON.stringify(next)!==JSON.stringify(messages)||!messages.length;
 lastRead=room.read;
 if(redraw){
  let h=flow.scrollHeight,y=flow.scrollTop,near=h-flow.clientHeight-y<120;
  messages=next;paint();
  if(older)flow.scrollTop=y+flow.scrollHeight-h;
  else if(force||near){bottom();for(const img of $$('.bubble img'))img.onload=()=>{if(view===viewId)bottom()}}
  else flow.scrollTop=y
 }
 await mark()
}
async function send(file){
 if(busy||!room)return;
 const body=txt.value.trim();if(!body&&!file)return;
 if(file&&file.size>8388608)return toast('Максимальный размер файла — 8 МБ');
 if(file&&editing)return toast('Завершите редактирование');
 const id=room.id,mid=replying?.id||editing?.id||0;
 busy=true;$('#send').disabled=true;txt.readOnly=true;
 try{
  if(file)await api('file/'+id+'?name='+encodeURIComponent(file.name)+'&reply='+mid,file,true);
  else await api('action',{id,mid,op:editing?'edit':'send',body});
  if(room?.id===id){
   if(!file&&!editing){txt.value='';drafts.delete(id);resize()}
   clearPreview();
   if(query){query='';$('#searchline').hidden=true;$('#searchline input').value='';messages=[]}
  }
  await refresh();await loadMessages(true)
 }finally{busy=false;$('#send').disabled=false;txt.readOnly=false;if(innerWidth>740)txt.focus()}
}
$('#compose').onsubmit=run(e=>{e.preventDefault();return send()});
txt.onkeydown=run(e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&innerWidth>740){e.preventDefault();return send()}});
$('#clip').onclick=()=>$('#file').click();
$('#file').onchange=run(e=>{let f=e.target.files[0];e.target.value='';if(f)return send(f)});
$('#smile').onclick=e=>{
 pop.innerHTML='<div class="emoji">'+Array.from('😀😄😂🤣😊😉😍😘🥰😎😢😭🤔😅🥳😴😱😡👍👏🙏👋🤝💪🔥💙💚🎉✨🚀').map(x=>'<button>'+x+'</button>').join('')+'</div>';
 pop.hidden=false;locate(e);
 for(let b of $$('.emoji button'))b.onclick=()=>{txt.setRangeText(b.textContent,txt.selectionStart,txt.selectionEnd,'end');txt.oninput();txt.focus();pop.hidden=true}
};
async function loop(){
 while(me){
  try{
   await refresh();await loadMessages();$('#connection').hidden=true;
   await api('updates')
  }catch(e){$('#connection').hidden=false;await new Promise(r=>setTimeout(r,3500))}
 }
}
document.onvisibilitychange=run(async()=>{if(me&&!document.hidden){await refresh();await loadMessages()}});
function start(user){
 me=user;$('#auth').hidden=true;$('#app').hidden=false;loop()
}
api('me').then(start).catch(()=>{});
