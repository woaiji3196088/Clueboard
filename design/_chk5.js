
function parseTags(v){
  return [...new Set(String(v||'').split(/[、,，;；\/\s]+/).map(s=>s.trim()).filter(Boolean))].slice(0,10);
}
(function(){
  const demo={'王五':['赵家','管家'],'赵六':['赵家','退休教师'],'陈七':['陈家'],'张三':['赵家','医生'],'李四':['李家','律师'],'孙八':['赵家','学生']};
  data.people.forEach(p=>{
    if(!Array.isArray(p.tags))p.tags=demo[p.title]||(p.tag&&p.tag!=='主角'&&p.tag!=='配角'?[p.tag]:[]);
    delete p.tag;
  });
})();
function tagCounts(){
  const c={};data.people.forEach(p=>(p.tags||[]).forEach(t=>c[t]=(c[t]||0)+1));return c;
}
function toggleTag(w,t){
  const i=w.sel.indexOf(t);i<0?w.sel.push(t):w.sel.splice(i,1);
  renderChips(w);applyDim(w);
}
let tagWin=null;
function openTagModal(w){
  tagWin=w;const counts=tagCounts();
  const tags=Object.keys(counts).sort((a,b)=>counts[b]-counts[a]||a.localeCompare(b,'zh'));
  $('#tagList').innerHTML=tags.length?tags.map(t=>'<button type="button" data-t="'+safe(t)+'" class="'+(w.sel.includes(t)?'on':'')+'">'+safe(t)+'<span class="cnt">'+counts[t]+'</span></button>').join(''):'<p class="empty">还没有标签，可以在人物表单的“标签”里填写。</p>';
  $('#tagList').querySelectorAll('button').forEach(b=>b.onclick=()=>{toggleTag(tagWin,b.dataset.t);b.classList.toggle('on')});
  syncTagMode();
  $('#tagModal').hidden=false;
}
$('#tagDone').onclick=()=>{$('#tagModal').hidden=true;renderChips(tagWin)};
$('#tagClear').onclick=()=>{tagWin.sel=[];$('#tagList').querySelectorAll('button').forEach(b=>b.classList.remove('on'));applyDim(tagWin)};
function syncTagMode(){
  const seg=$('#tagMode');if(!seg||!tagWin)return;
  const m=tagWin.selMode==='or'?'or':'and';
  seg.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.m===m));
}
(function(){
  const seg=$('#tagMode');
  if(seg)seg.querySelectorAll('button').forEach(b=>b.onclick=()=>{
    if(!tagWin)return;
    tagWin.selMode=b.dataset.m;
    syncTagMode();
    applyDim(tagWin);
    if(tagWin.el)$('#tagModal').hidden=false;
  });
  ['pfName','pfGender','pfAge'].forEach(id=>{
    const el=document.getElementById(id);
    if(el){el.addEventListener('input',refreshRelRows);el.addEventListener('change',refreshRelRows)}
  });
})();function renderChips(w){
  const box=w.el.querySelector('.chips');if(!box)return;
  const counts=tagCounts();
  const all=Object.keys(counts).sort((a,b)=>counts[b]-counts[a]||a.localeCompare(b,'zh'));
  const inline=all.slice(0,2);
  box.innerHTML='';
  const add=(label,on,fn,cls)=>{
    const b=document.createElement('button');b.type='button';b.textContent=label;
    b.className=(on?'on':'')+(cls?' '+cls:'');b.onclick=fn;box.appendChild(b);
  };
  add('全部',!w.sel.length,()=>{w.sel=[];renderChips(w);applyDim(w)});
  inline.forEach(t=>add(t,w.sel.includes(t),()=>toggleTag(w,t)));
  if(all.length>2){
    const extra=w.sel.filter(t=>!inline.includes(t)).length;
    add(extra?'更多 · '+extra:'更多',extra>0,()=>openTagModal(w),'more');
  }
}
const baseFilters=filters;
filters=function(w){
  baseFilters(w);
  if(w.active!=='people')return;
  w.sel=w.sel||[];w.selMode=w.selMode||'and';
  renderChips(w);
};
refreshAll();
