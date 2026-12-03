
(()=>{
  const toggle=document.getElementById('inspectToggle'),outline=document.getElementById('inspectOutline'),banner=document.getElementById('inspectBanner'),panel=document.getElementById('inspectPanel'),comment=document.getElementById('inspectComment'),status=document.getElementById('inspectStatus'),output=document.getElementById('inspectOutput');
  let enabled=false,hovered=null,selected=null;
  function own(el){return el instanceof Element && !!el.closest('#inspectPanel,#inspectToggle,#inspectBanner,#inspectOutline')}
  function mark(el){hovered=el;if(!el||!el.isConnected){outline.hidden=true;return}const r=el.getBoundingClientRect();outline.hidden=false;Object.assign(outline.style,{left:r.left+'px',top:r.top+'px',width:r.width+'px',height:r.height+'px'})}
  function mode(on){enabled=on;document.body.classList.toggle('inspect-mode',on);toggle.setAttribute('aria-pressed',String(on));toggle.textContent=on?'退出指认':'指认界面';banner.hidden=!on;if(on){panel.hidden=true;mark(null)}else if(panel.hidden)mark(null)}
  function path(el){const parts=[];while(el&&el.nodeType===1){if(el.id){parts.unshift('#'+CSS.escape(el.id));break}const tag=el.localName;const peers=el.parentElement?Array.from(el.parentElement.children).filter(n=>n.localName===tag):[];parts.unshift(tag+(peers.length>1?':nth-of-type('+(peers.indexOf(el)+1)+')':''));el=el.parentElement}return parts.join(' > ')}
  function pick(el){const r=el.getBoundingClientRect(),note=el.closest('.note');selected={selector:path(el),tag:el.localName,name:el.getAttribute('aria-label')||el.getAttribute('title')||el.getAttribute('placeholder')||(el.innerText||el.textContent||'').trim().replace(/\s+/g,' ').slice(0,100)||el.localName,tab:note?.querySelector('.tabs .active')?.textContent||'页面公共区域',text:(el.innerText||el.textContent||'').trim().slice(0,240),rect:{x:Math.round(r.x),y:Math.round(r.y),width:Math.round(r.width),height:Math.round(r.height)},viewport:{width:innerWidth,height:innerHeight}};mode(false);mark(el);panel.hidden=false;document.getElementById('inspectTarget').textContent='已选中：'+selected.name+' · '+selected.tab;comment.value='';output.hidden=true;status.textContent='复制后粘贴到聊天里，我就能按这个位置修改。';comment.focus()}
  toggle.onclick=()=>mode(!enabled);
  document.addEventListener('pointermove',e=>{if(!enabled)return;if(own(e.target)){mark(null);return}mark(e.target.closest('button,input,textarea,select,.card,.bar,.tools,.selection,.content,.foot,.pdf,.note')||e.target)},true);
  // 在捕获阶段拦截原有控件，选择时不会触发关闭、切换或画布标注。
  for(const type of ['pointerdown','pointerup','mousedown','mouseup','click','dblclick','dragstart','contextmenu'])document.addEventListener(type,e=>{if(!enabled||own(e.target))return;e.preventDefault();e.stopImmediatePropagation();if(type==='click'){pick(hovered&&hovered.contains(e.target)?hovered:e.target)}},true);
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&(enabled||!panel.hidden)){e.preventDefault();e.stopImmediatePropagation();panel.hidden=true;mode(false);mark(null)}},true);
  document.getElementById('inspectReselect').onclick=()=>mode(true);
  document.getElementById('inspectClose').onclick=()=>{panel.hidden=true;mark(null)};
  document.getElementById('inspectCopy').onclick=async()=>{
    if(!comment.value.trim()){status.textContent='请先写下修改意见。';comment.focus();return}
    const feedback='Clueboard 界面修改反馈\n文件：design/prototype.html\n位置：'+selected.tab+' / '+selected.name+'\n元素：'+selected.selector+'\n修改意见：'+comment.value.trim()+'\n定位详情：'+JSON.stringify(selected,null,2);
    output.value=feedback;output.hidden=false;
    try{await navigator.clipboard.writeText(feedback);status.textContent='反馈已复制，请粘贴到聊天里。'}catch{output.focus();output.select();status.textContent='浏览器未允许自动复制；完整反馈已选中，请按 Ctrl+C（Mac 用 ⌘C）。'}
  };
  addEventListener('resize',()=>mark(hovered));document.addEventListener('scroll',()=>mark(hovered),true);
})();
