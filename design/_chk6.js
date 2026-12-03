
/* ===== 线索整理：状态流转 + 按幕分组 ===== */
const CLUE_TYPES=['物证','证词','时间点','动机','其他'];
const CLUE_STATUS=['待验证','已确认','已排除'];
const CLUE_ACTS=['第一幕','第二幕','第三幕','第一轮搜证','第二轮搜证'];
function ensureClues(){
  data.clues.forEach(c=>{
    if(!c.id)c.id='clue-'+Math.random().toString(36).slice(2,8);
    if(!c.status){c.status=['已确认','待验证','已排除'][data.clues.indexOf(c)%3]||'待验证';c.type=c.tag==='物证'?'物证':'证词';c.src=String(c.meta||'').replace(/\s*·?\s*主案\s*$/,'')}
    delete c.tag;delete c.meta;
    c.act=c.act||'第一幕';c.people=c.people||[];c.events=c.events||[];
  });
}
function clueStatCls(s){return s==='已确认'?'ok':s==='已排除'?'no':'wait'}
function clueCard(c){
  const names=(c.people||[]).map(id=>{const p=data.people.find(x=>x.id===id);return p?p.title:''}).filter(Boolean);
  return '<article class="card clue'+(c.status==='已排除'?' excluded':'')+'" data-id="'+safe(c.id)+'">'+
    '<div class="clue-top"><b>'+safe(c.title)+'</b><span class="pill '+clueStatCls(c.status)+'" title="点一下切换状态">'+safe(c.status)+'</span></div>'+
    (c.body?'<p>'+safe(c.body)+'</p>':'')+
    '<div class="clue-foot">'+(c.src?'<span class="src">'+safe(c.src)+'</span>':'')+
      (c.type?'<span class="tagx">'+safe(c.type)+'</span>':'')+
      names.map(t=>'<span class="tagx p">'+safe(t)+'</span>').join('')+
    '</div></article>';
}
function renderClues(w){
  ensureClues();
  const host=w.el.querySelector('.list');if(!host)return;
  const q=String(w.query||'').toLowerCase();
  const st=CLUE_STATUS.indexOf(w.filter)>=0?w.filter:'全部';
  const rows=data.clues.filter(c=>(st==='全部'||c.status===st)&&(!q||JSON.stringify(c).toLowerCase().includes(q)));
  const acts=CLUE_ACTS.filter(a=>data.clues.some(c=>c.act===a));data.clues.forEach(c=>{if(acts.indexOf(c.act)<0)acts.push(c.act)});
  let html='';
  acts.forEach(a=>{
    const g=rows.filter(c=>c.act===a);if(!g.length)return;
    html+='<section class="cgroup"><h4>'+safe(a)+'<span>'+g.length+'</span></h4>'+g.map(clueCard).join('')+'</section>';
  });
  if(!rows.length)html='<p class="empty">没有符合条件的线索</p>';
  host.innerHTML=html;
  
  host.querySelectorAll('.card.clue').forEach(el=>{
    const c=()=>data.clues.find(x=>x.id===el.dataset.id);
    el.onclick=()=>openClue(c());
    const pill=el.querySelector('.pill');
    if(pill)pill.onclick=e=>{
      e.stopPropagation();
      const it=c();if(!it)return;
      it.status=CLUE_STATUS[(CLUE_STATUS.indexOf(it.status)+1)%3];
      refreshClues();toast('已标记为「'+it.status+'」');
    };
  });
}
function refreshClues(){
  Array.from(wins).forEach(w=>{if(w.active==='clues'&&w.el&&w.el.isConnected)renderClues(w)});
}
/* 表单 */
const cm=document.createElement('div');cm.className='modal';cm.id='clueModal';cm.hidden=true;document.body.append(cm);
cm.innerHTML='<form class="dialog clue-dialog" id="cf">'+
  '<header><h3 id="cfTitle">新增线索</h3><small>标题必填，其余可以之后补充。</small></header>'+
  '<label class="field" for="cfName">标题 <span class="required">*</span><input id="cfName" maxlength="60" placeholder="例如：停在 21:15 的钟"></label>'+
  '<div class="two-fields">'+
    '<label class="field" for="cfStatus">状态<select id="cfStatus">'+CLUE_STATUS.map(s=>'<option>'+s+'</option>').join('')+'</select></label>'+
    '<label class="field" for="cfType">类型<input id="cfType" list="cfTypeList" maxlength="20" placeholder="物证、证词…"><datalist id="cfTypeList">'+CLUE_TYPES.map(t=>'<option>'+t+'</option>').join('')+'</datalist></label>'+
  '</div>'+
  '<div class="two-fields">'+
    '<label class="field" for="cfAct">幕 / 轮次<input id="cfAct" list="cfActList" maxlength="20" placeholder="第一幕"><datalist id="cfActList">'+CLUE_ACTS.map(t=>'<option>'+t+'</option>').join('')+'</datalist></label>'+
    '<label class="field" for="cfSrc">来源<input id="cfSrc" maxlength="60" placeholder="书房搜证、张三证词…"></label>'+
  '</div>'+
  '<label class="field">涉及人物<div class="chipsel" id="cfPeople"></div></label>'+
  '<label class="field">相关事件<div class="chipsel" id="cfEvents"></div></label>'+
  '<label class="field" for="cfBody">内容<textarea id="cfBody" placeholder="这条线索说明了什么，你的判断是什么"></textarea></label>'+
  '<div class="error" id="cfError" role="alert"></div>'+
  '<div class="actions"><button type="button" class="danger" id="cfDelete">删除线索</button><button type="button" id="cfCancel">取消</button><button class="save-person" type="submit">保存</button></div>'+
'</form>';
let clueEditing=null;
function chipSel(box,items,selected,key){
  box.innerHTML=items.map(it=>'<button type="button" data-k="'+safe(it.id)+'" class="'+(selected.includes(it.id)?'on':'')+'">'+safe(it.label)+'</button>').join('')||'<span class="empty">暂无</span>';
  box.querySelectorAll('button').forEach(b=>b.onclick=()=>b.classList.toggle('on'));
}
function openClue(c){
  ensureClues();
  clueEditing=c||null;
  $('#cfTitle').textContent=c?'编辑线索':'新增线索';
  $('#cfName').value=c?c.title:'';
  $('#cfStatus').value=c?c.status:'待验证';
  $('#cfType').value=c?(c.type||''):'';
  $('#cfAct').value=c?(c.act||'第一幕'):'第一幕';
  $('#cfSrc').value=c?(c.src||''):'';
  $('#cfBody').value=c?(c.body||''):'';
  $('#cfError').textContent='';
  $('#cfDelete').hidden=!c;
  chipSel($('#cfPeople'),data.people.map(p=>({id:p.id,label:p.title})),c?(c.people||[]):[]);
  chipSel($('#cfEvents'),data.time.map((t,i)=>({id:'e'+i,label:t.title+' · '+(t.meta||'时间未知')})),c?(c.events||[]):[]);
  $('#clueModal').hidden=false;
  $('#cfName').focus();
}
$('#cfCancel').onclick=()=>{$('#clueModal').hidden=true};
$('#cfDelete').onclick=()=>{
  if(!clueEditing)return;
  data.clues=data.clues.filter(c=>c!==clueEditing);
  $('#clueModal').hidden=true;refreshClues();toast('已删除线索');
};
$('#cf').onsubmit=ev=>{
  ev.preventDefault();
  const name=$('#cfName').value.trim();
  if(!name){$('#cfError').textContent='请填写标题。';return}
  const picked=id=>Array.from(document.querySelectorAll(id+' button.on')).map(b=>b.dataset.k);
  const v={
    title:name,status:$('#cfStatus').value,type:$('#cfType').value.trim(),
    act:$('#cfAct').value.trim()||'第一幕',src:$('#cfSrc').value.trim(),
    body:$('#cfBody').value.trim(),people:picked('#cfPeople'),events:picked('#cfEvents')
  };
  if(clueEditing)Object.assign(clueEditing,v);
  else data.clues.unshift(Object.assign({id:'clue-'+Math.random().toString(36).slice(2,8)},v));
  $('#clueModal').hidden=true;
  refreshClues();toast(clueEditing?'线索已更新':'已新增线索');
};
/* 接管线索页 */
const baseFilters2=filters;
filters=function(w){
  if(w.active!=='clues'){baseFilters2(w);return}
  const box=w.el.querySelector('.chips');
  const cur=CLUE_STATUS.indexOf(w.filter)>=0?w.filter:'全部';
  box.innerHTML=['全部'].concat(CLUE_STATUS).map(s=>'<button class="'+(cur===s?'on':'')+'">'+s+'</button>').join('');
  box.querySelectorAll('button').forEach(b=>b.onclick=()=>{w.filter=b.textContent;filters(w);renderClues(w)});
};
const baseList3=list;
list=function(w){
  const q=w.el&&w.el.querySelector('.foot .quick');
  if(q)q.hidden=(w.active==='clues'||w.active==='people');
  if(w.active==='clues'&&w.el){renderClues(w);return}
  baseList3(w);
};
const baseEntry2=entry;
entry=function(w,r){
  if(w.active==='clues'){openClue(r||null);return}
  baseEntry2(w,r);
};
Array.from(wins).forEach(w=>{if(w.active==='clues'){filters(w);renderClues(w)}});
