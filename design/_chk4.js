
/* ===================== 人物关系图 ===================== */
const CW=112,CH=50,GX_=24,ROW_=128,PAD_=24;
const KIND_NAMES={spouse:'夫妻 / 伴侣',sibling:'兄弟姐妹',parent:'亲子（我是长辈）',child:'亲子（我是晚辈）',other:'其他关系'};
function guessKind(label){
  const t=String(label||'');
  if(/夫妻|情人|情侣|恋人|伴侣|未婚夫|未婚妻|订婚|再婚|隐婚/.test(t))return 'spouse';
  if(/兄弟|姐妹|兄妹|姐弟|表兄|表妹|表姐|表哥|堂兄|堂妹/.test(t))return 'sibling';
  if(/父子|父女|母子|母女|养父|养母|养子|养女|儿子|女儿|父亲|母亲/.test(t))return 'parent';
  return 'other';
}
let demoSeeded=false;
function ensurePeopleModel(){
  data.people.forEach((p,i)=>{
    if(!p.id)p.id='person-'+i;
    if(p.gender==null){const m=String(p.meta||'');p.gender=/^男/.test(m)?'男':/^女/.test(m)?'女':''}
    if(!p.meta)p.meta=[p.age?p.age+'岁':'',p.identity].filter(Boolean).join(' · ')||'人物档案';
  });
  personRelations.forEach(r=>{if(!r.kind)r.kind=guessKind(r.label)});
  if(!demoSeeded){demoSeeded=true;seedDemo()}
}
function seedDemo(){
  if(personRelations.length)return;
  const byName=n=>data.people.find(p=>p.title===n);
  const add=(title,gender,age,identity,tag)=>{const p={id:'seed-'+title,title,gender,age,identity,tag,meta:age+'岁 · '+identity,body:'',skills:'',traits:''};data.people.push(p);return p.id};
  const zs=byName('张三'),ls=byName('李四'),ww=byName('王五');
  if(!zs||!ls||!ww)return;
  const zhao=add('赵六','男','70','退休教师','配角');
  const chen=add('陈七','女','68','家庭主妇','配角');
  const sun=add('孙八','女','21','学生','配角');
  const R=(a,b,kind,label)=>personRelations.push({id:entityId('relation'),a,b,kind,label});
  R(zs.id,ls.id,'spouse','夫妻');
  R(zhao,chen,'spouse','夫妻');
  R(zhao,zs.id,'parent','父子');
  R(chen,zs.id,'parent','母子');
  R(zs.id,sun,'parent','养父女');
  R(zhao,ww.id,'sibling','兄弟');
}
const clip=(s,n)=>{s=String(s||'');return[...s].length>n?[...s].slice(0,n).join('')+'…':s};
function layoutGraph(){
  ensurePeopleModel();
  const ps=data.people;
  const par=new Map();ps.forEach(p=>par.set(p.id,p.id));
  const find=x=>{while(par.get(x)!==x)x=par.get(x);return x};
  const uni=(a,b)=>{const x=find(a),y=find(b);if(x!==y)par.set(y,x)};
  personRelations.forEach(r=>{if(r.kind==='spouse'||r.kind==='sibling')uni(r.a,r.b)});
  const gid={};ps.forEach(p=>gid[p.id]=find(p.id));
  const groups=[...new Set(Object.values(gid))];
  const parentsOf={};groups.forEach(g=>parentsOf[g]=[]);
  personRelations.forEach(r=>{
    let a=null,b=null;
    if(r.kind==='parent'){a=r.a;b=r.b}if(r.kind==='child'){a=r.b;b=r.a}
    if(a&&b&&gid[a]&&gid[b]&&gid[a]!==gid[b])parentsOf[gid[b]].push(gid[a]);
  });
  const memo={};
  const depth=(g,seen)=>{seen=seen||new Set();if(memo[g]!=null)return memo[g];if(seen.has(g))return 0;seen.add(g);let d=0;parentsOf[g].forEach(p=>{d=Math.max(d,depth(p,seen)+1)});seen.delete(g);memo[g]=d;return d};
  groups.forEach(g=>depth(g));
  const spans=ps.map(p=>memo[gid[p.id]]||0);
  const minG=Math.min(...spans),maxG=Math.max(...spans);
  const rows=[];for(let g=minG;g<=maxG;g++)rows.push([]);
  ps.forEach((p,i)=>{p._g=(memo[gid[p.id]]||0)-minG;rows[p._g].push(p)});
  rows.forEach(r=>r.sort((a,b)=>ps.indexOf(a)-ps.indexOf(b)));
  const nbrs=p=>personRelations.filter(r=>r.a===p.id||r.b===p.id).map(r=>ps.find(q=>q.id===(r.a===p.id?r.b:r.a))).filter(Boolean);
  for(let it=0;it<5;it++){
    for(let i=1;i<rows.length;i++)sortRow(rows,i,i-1);
    for(let i=rows.length-2;i>=0;i--)sortRow(rows,i,i+1);
  }
  function sortRow(rowsArray,ri,ref){
    const row=rowsArray[ri],refRow=rowsArray[ref];
    row.forEach((p,idx)=>{
      const ns=nbrs(p).filter(q=>refRow.indexOf(q)>=0);
      p._b=ns.length?ns.reduce((s,q)=>s+refRow.indexOf(q),0)/ns.length:idx;
    });
    row.sort((a,b)=>a._b-b._b);
  }
  rows.forEach(row=>{for(let pass=0;pass<3;pass++)personRelations.filter(r=>r.kind==='spouse').forEach(r=>{
    const i=row.findIndex(p=>p.id===r.a),j=row.findIndex(p=>p.id===r.b);
    if(i<0||j<0||j===i+1)return;const n=row.splice(j,1)[0];row.splice(i+1,0,n);
  })});
  const isSpouse=(a,b)=>personRelations.some(r=>(r.kind==='spouse'||r.kind==='sibling')&&((r.a===a.id&&r.b===b.id)||(r.a===b.id&&r.b===a.id)));
  const rowGap=(row,i)=>i>=row.length-1?0:GX_+(isSpouse(row[i],row[i+1])?46:0);
  const widths=rows.map(r=>r.length?r.reduce((s,p,i)=>s+CW+rowGap(r,i),0):0);
  const maxW=Math.max(CW,...widths);
  rows.forEach((row,gi)=>{
    const w=widths[gi],off=PAD_+(maxW-w)/2;
    let x=off;
    row.forEach((p,i)=>{p._x=x;p._y=PAD_+gi*ROW_;x+=CW+rowGap(row,i)});
  });
  ps.forEach(p=>{if(p.mx!=null&&p.my!=null){p._x=p.mx;p._y=p.my}});
  rows.forEach((row,gi)=>{
    if(row.length!==1||gi===0)return;
    const p=row[0];
    const pars=[...new Set(personRelations.filter(r=>r.kind==='parent'&&r.b===p.id).map(r=>r.a))]
      .map(id=>data.people.find(q=>q.id===id)).filter(q=>q&&q._y<p._y);
    if(!pars.length)return;
    const xs=pars.map(q=>q._x+CW/2);
    p._x=Math.max(PAD_,(Math.min(...xs)+Math.max(...xs))/2-CW/2);
  });
  return{rows,width:maxW+PAD_*2,height:rows.length*ROW_+PAD_*2};
}
function graphSig(){
  return JSON.stringify([data.people.map(p=>[p.id,p.title,p.gender,p.age,p.identity]),personRelations.map(r=>[r.a,r.b,r.kind,r.label])]);
}
function relIsBlood(r){
  if(r.kind==='other'||!r.kind)return false;
  const t=String(r.label||'');
  return !/养|继|义|干/.test(t);
}
function anchorOf(p,dx,dy){
  const cx=p._x+CW/2,cy=p._y+CH/2;
  if(Math.abs(dx)<1e-6&&Math.abs(dy)<1e-6)return{x:cx,y:cy};
  const tx=Math.abs(dx)<1e-6?Infinity:(CW/2)/Math.abs(dx);
  const ty=Math.abs(dy)<1e-6?Infinity:(CH/2)/Math.abs(dy);
  const t=Math.min(tx,ty);
  return{x:cx+dx*t,y:cy+dy*t};
}
function segHits(x1,y1,x2,y2,skip){
  for(let i=1;i<20;i++){
    const t=i/20,x=x1+(x2-x1)*t,y=y1+(y2-y1)*t;
    for(const p of data.people){
      if(skip&&skip(p))continue;
      if(x>p._x-3&&x<p._x+CW+3&&y>p._y-3&&y<p._y+CH+3)return true;
    }
  }
  return false;
}
function paintEdges(w){
  const eg=w.gv.ego,lg=w.gv.egl;if(!eg||!lg)return;
  const P=id=>data.people.find(p=>p.id===id);
  const X=p=>p._x+CW/2,YB=p=>p._y+CH,YM=p=>p._y+CH/2;
  const main=[],kin=[],soft=[],labels=[];
  const chipW=t=>[...String(t)].reduce((s,c)=>s+(/[\u0000-\u00ff]/.test(c)?6.4:11),0)+11;
  const placed=[];
  const hitRect=(r)=>placed.some(q=>r.x1>q.x0&&r.x0<q.x1&&r.y1>q.y0&&r.y0<q.y1);
  const hitNode=(r)=>data.people.some(p=>r.x1>p._x-2&&r.x0<p._x+CW+2&&r.y1>p._y-2&&r.y0<p._y+CH+2);
  function label(x,y,t,anchor,ids){
    const bw=chipW(t),h=17;
    const lx=anchor==='start'?x+6:anchor==='end'?x-bw-6:x-bw/2;
    let ly=y;
    for(const dy of [0,-20,20,-38,38,-56,56]){
      const r={x0:lx-2,x1:lx+bw+2,y0:y+dy-h/2-1,y1:y+dy+h/2+1};
      if(!hitRect(r)&&!hitNode(r)){ly=y+dy;placed.push(r);break}
    }
    labels.push('<g class="glabel-item" data-ids="'+safe((ids||[]).join(','))+'">'+
      '<rect x="'+lx+'" y="'+(ly-9.5)+'" width="'+bw+'" height="'+h+'" rx="4" fill="#f6f3e9"/>'+
      '<text x="'+(lx+bw/2)+'" y="'+(ly+1)+'" text-anchor="middle" font-size="10.5" fill="#79876d">'+safe(t)+'</text></g>');
  }
  function link(r,cls){
    const a=P(r.a),b=P(r.b);if(!a||!b||a===b)return;
    const c1={x:a._x+CW/2,y:a._y+CH/2},c2={x:b._x+CW/2,y:b._y+CH/2};
    const dx=c2.x-c1.x,dy=c2.y-c1.y;
    const p1=anchorOf(a,dx,dy),p2=anchorOf(b,-dx,-dy);
    const skip=q=>q===a||q===b;
    let d='M '+p1.x+' '+p1.y+' L '+p2.x+' '+p2.y;
    let lx=(p1.x+p2.x)/2,ly=(p1.y+p2.y)/2-9;
    if(segHits(p1.x,p1.y,p2.x,p2.y,skip)){
      const mx=(p1.x+p2.x)/2,my=(p1.y+p2.y)/2;
      const len=Math.hypot(dx,dy)||1;
      let nx=-dy/len,ny=dx/len;
      if(ny>0){nx=-nx;ny=-ny}
      let done=false;
      for(const k of [34,56,84,120]){
        const qx=mx+nx*k,qy=my+ny*k;
        if(!segHits(p1.x,p1.y,qx,qy,skip)&&!segHits(qx,qy,p2.x,p2.y,skip)){
          d='M '+p1.x+' '+p1.y+' Q '+qx+' '+qy+' '+p2.x+' '+p2.y;
          lx=(p1.x+2*qx+p2.x)/4;ly=(p1.y+2*qy+p2.y)/4-8;done=true;break;
        }
      }
      if(!done){
        const qx=mx+nx*56,qy=my+ny*56;
        d='M '+p1.x+' '+p1.y+' Q '+qx+' '+qy+' '+p2.x+' '+p2.y;
        lx=(p1.x+2*qx+p2.x)/4;ly=(p1.y+2*qy+p2.y)/4-8;
      }
    }
    const bucket=cls==='soft'?soft:cls==='kin'?kin:main;
    bucket.push('<path class="'+cls+'" data-a="'+safe(r.a)+'" data-b="'+safe(r.b)+'" d="'+d+'"/>');
    if(r.label)label(lx,ly,r.label,null,[r.a,r.b]);
  }
  const childPar=new Map();
  personRelations.forEach(r=>{
    let a=null,b=null;
    if(r.kind==='parent'){a=r.a;b=r.b}if(r.kind==='child'){a=r.b;b=r.a}
    if(!a||!b||!P(a)||!P(b))return;
    if(!relIsBlood(r))return;
    if(!childPar.has(b))childPar.set(b,[]);
    childPar.get(b).push({par:a,label:r.label});
  });
  const units=new Map();
  childPar.forEach((list,chi)=>{
    const c=P(chi);
    const ids=[...new Set(list.map(o=>o.par))];
    let groups=ids.map(i=>[i]);
    if(ids.length===2){
      const sp=personRelations.find(r=>r.kind==='spouse'&&((r.a===ids[0]&&r.b===ids[1])||(r.a===ids[1]&&r.b===ids[0])));
      if(sp)groups=[ids];
    }
    groups.forEach(grp=>{
      const parents=grp.map(P);
      const key=grp.slice().sort().join('|');
      const trunkX=(X(parents[0])+X(parents[parents.length-1]))/2;
      const startY=grp.length>1?YM(parents[0]):YB(parents[0]);
      if(!units.has(key))units.set(key,{trunkX,startY,children:[],label:list[0].label,pids:grp.slice()});
      units.get(key).children.push(c);
    });
  });
  units.forEach(u=>{
    const cxs=u.children.map(c=>X(c)),cys=u.children.map(c=>c._y);
    const busY=Math.max(u.startY+20,Math.min(...cys)-34);
    const xs=[u.trunkX,...cxs],spanMin=Math.min(...xs),spanMax=Math.max(...xs);
    const pids=u.children.length?u.pids.join(','):'',kids=u.children.map(c=>c.id).join(',');
    main.push('<path data-a="'+safe(pids)+'" data-b="'+safe(kids)+'" d="M '+u.trunkX+' '+u.startY+' V '+busY+'"/>');
    if(spanMax-spanMin>1)main.push('<path data-a="'+safe(pids)+'" data-b="'+safe(kids)+'" d="M '+spanMin+' '+busY+' H '+spanMax+'"/>');
    u.children.forEach(c=>main.push('<path data-a="'+safe(pids)+'" data-b="'+safe(c.id)+'" d="M '+X(c)+' '+busY+' V '+c._y+'"/>'));
    if(u.label)label(spanMin+2,busY+13,u.label,'start',u.pids.concat(u.children.map(c=>c.id)));
  });
  personRelations.filter(r=>r.kind==='spouse').forEach(r=>{
    const a=P(r.a),b=P(r.b);if(!a||!b)return;
    const l=X(a)<X(b)?a:b,rt=X(a)<X(b)?b:a;
    let d,ly;
    if(Math.abs(YM(a)-YM(b))<8){
      const y=(YM(a)+YM(b))/2;
      d='M '+X(l)+' '+y+' H '+X(rt);ly=y-9;
    }else{
      const x1=l._x+CW,x2=rt._x,mx=(x1+x2)/2;
      d='M '+x1+' '+YM(l)+' H '+mx+' V '+YM(rt)+' H '+x2;ly=(YM(l)+YM(rt))/2;
    }
    main.push('<path data-a="'+safe(a.id)+'" data-b="'+safe(b.id)+'" d="'+d+'"/>');
    if(r.label)label((X(a)+X(b))/2,ly,r.label,null,[a.id,b.id]);
  });
  personRelations.forEach(r=>{
    if(r.kind==='parent'||r.kind==='child'){if(!relIsBlood(r))link(r,'soft');}
    else if(r.kind==='sibling')link(r,'kin');
    else if(r.kind==='other'||!r.kind)link(r,'soft');
  });
  eg.innerHTML=soft.join('')+kin.join('')+main.join('');
  lg.innerHTML=labels.join('');
  if(w.gv.root)applyDim(w);
}function paintNodes(w){
  const ng=w.gv.eng;if(!ng)return;
  ng.innerHTML=data.people.map(p=>{
    const kind=p.gender==='男'?'m':p.gender==='女'?'f':'u';
    const sub=[p.age?p.age+'岁':'',p.identity||''].filter(Boolean).join(' · ');
    return '<g class="gnode '+kind+(w.filter!=='全部'&&p.tag!==w.filter?' dim':'')+'" data-id="'+safe(p.id)+'" transform="translate('+p._x+','+p._y+')">'+
      '<title>'+safe(p.title)+(sub?' · '+safe(sub):'')+'</title>'+
      '<rect width="'+CW+'" height="'+CH+'" rx="9"/>'+
      '<text class="gn" x="11" y="21">'+safe(clip(p.title,7))+'</text>'+
      (sub?'<text class="gs" x="11" y="37">'+safe(clip(sub,10))+'</text>':'')+'</g>';
  }).join('');
}
function bbox(){
  if(!data.people.length)return{x0:0,y0:0,x1:300,y1:200};
  let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
  data.people.forEach(p=>{x0=Math.min(x0,p._x);y0=Math.min(y0,p._y);x1=Math.max(x1,p._x+CW);y1=Math.max(y1,p._y+CH)});
  return{x0,y0,x1,y1:y1+66};
}
function applyT(w){
  const gv=w.gv;if(!gv.root)return;
  gv.root.setAttribute('transform','translate('+gv.tx+','+gv.ty+') scale('+gv.s+')');
  const b=gv.svg&&gv.svg.parentElement.querySelector('.gzoom b');
  if(b)b.textContent=Math.round(gv.s*100)+'%';
}
function fitGraph(w){
  const host=w.el.querySelector('.list');if(!host||!w.gv.root)return;
  const vw=host.clientWidth||360,vh=host.clientHeight||300;
  const b=bbox(),bw=Math.max(1,b.x1-b.x0),bh=Math.max(1,b.y1-b.y0);
  const s=Math.min(1,(vw-18)/bw,(vh-18)/bh);
  w.gv.s=Math.max(.42,s);
  w.gv.tx=(vw-w.gv.s*bw)/2-w.gv.s*b.x0;
  w.gv.ty=(vh-w.gv.s*bh)/2-w.gv.s*b.y0;
  w.gv.init=true;applyT(w);
}
function zoomAt(w,next,cx,cy){
  const host=w.el.querySelector('.list'),r=host.getBoundingClientRect();
  cx=cx==null?r.width/2:cx-r.left;cy=cy==null?r.height/2:cy-r.top;
  const gv=w.gv,s=Math.min(2.4,Math.max(.4,next));
  const wx=(cx-gv.tx)/gv.s,wy=(cy-gv.ty)/gv.s;
  gv.s=s;gv.tx=cx-wx*s;gv.ty=cy-wy*s;applyT(w);
}
function applyDim(w){
  const root=w.gv&&w.gv.root;if(!root)return;
  const sel=(w.sel||[]).filter(Boolean);
  const state={};
  const onOf=p=>{
    if(!p)return true;
    const has=p.tags||[];
    return !sel.length||(w.selMode==='or'?sel.some(t=>has.includes(t)):sel.every(t=>has.includes(t)));
  };
  root.querySelectorAll('.gnode').forEach(el=>{
    const p=data.people.find(x=>x.id===el.getAttribute('data-id'));
    const ok=onOf(p);
    if(p)state[p.id]=ok;
    el.style.opacity=ok?'':'.26';
  });
  root.querySelectorAll('.gedge path').forEach(path=>{
    if(!sel.length){path.style.opacity='';return}
    const as=(path.getAttribute('data-a')||'').split(',').filter(Boolean);
    const bs=(path.getAttribute('data-b')||'').split(',').filter(Boolean);
    const aOn=!as.length||as.some(id=>state[id]!==false);
    const bOn=!bs.length||bs.some(id=>state[id]!==false);
    path.style.opacity=aOn&&bOn?'':(aOn||bOn?'.32':'.16');
  });
  root.querySelectorAll('.glabel-item').forEach(el=>{
    if(!sel.length){el.style.opacity='';return}
    const ids=(el.getAttribute('data-ids')||'').split(',').filter(Boolean);
    const anyOn=ids.some(id=>state[id]!==false),allOn=ids.every(id=>state[id]!==false);
    el.style.opacity=allOn?'':(anyOn?'.38':'.14');
  });
}function graphFits(w){
  const host=w.el&&w.el.querySelector('.list'),gv=w.gv;if(!host||!gv)return true;
  const vw=host.clientWidth||360,vh=host.clientHeight||300,b=bbox();
  const x0=gv.tx+b.x0*gv.s,x1=gv.tx+b.x1*gv.s,y0=gv.ty+b.y0*gv.s,y1=gv.ty+b.y1*gv.s;
  return x0>=-1&&y0>=-1&&x1<=vw+1&&y1<=vh+1;
}
function drawGraph(w){
  const host=w.el&&w.el.querySelector('.list');if(!host)return;
  const content=w.el.querySelector('.content');
  if(content)content.classList.add('graph-content');
  const foot=w.el.querySelector('.foot');if(foot)foot.style.display='none';
  ensurePeopleModel();
  const sig=graphSig();
  const gv=w.gv||(w.gv={s:1,tx:0,ty:0,init:false});
  if(host.dataset.sig===sig&&host.querySelector('svg')){paintNodes(w);applyDim(w);return}
  layoutGraph();
  host.dataset.sig=sig;
  host.innerHTML='<svg class="gsvg" xmlns="http://www.w3.org/2000/svg"><g class="groot"><g class="gedge"></g><g class="glabel"></g><g class="gnodes"></g></g></svg>'+
    '<div class="gtools"><button data-g="auto">自动排布</button><button data-g="fit">适应窗口</button><span class="gzoom"><button data-g="out" aria-label="缩小">−</button><b>100%</b><button data-g="in" aria-label="放大">＋</button></span></div>'+
    '<div class="glegend"><i class="lm"></i>男<i class="lf"></i>女 · 实线亲属，虚线其他</div>';
  const svg=host.querySelector('.gsvg');
  gv.svg=svg;gv.root=svg.querySelector('.groot');
  gv.ego=svg.querySelector('.gedge');gv.egl=svg.querySelector('.glabel');gv.eng=svg.querySelector('.gnodes');
  paintEdges(w);paintNodes(w);applyDim(w);bindGraph(w);
  if(!gv.init||!graphFits(w))fitGraph(w);else applyT(w);
}
function bindGraph(w){
  const svg=w.gv.svg,gv=w.gv;
  if(!svg||svg.dataset.bound)return;svg.dataset.bound='1';
  svg.addEventListener('wheel',e=>{e.preventDefault();zoomAt(w,gv.s*Math.exp(-e.deltaY*.0016),e.clientX,e.clientY)},{passive:false});
  let node=null,moved=false,startX=0,startY=0,ox=0,oy=0,pan=null;
  svg.addEventListener('pointerdown',e=>{
    if(e.target.closest('.gtools'))return;
    const g=e.target.closest('.gnode');
    const r=svg.getBoundingClientRect();
    if(g){
      node=data.people.find(p=>p.id===g.dataset.id);if(!node)return;
      moved=false;startX=e.clientX;startY=e.clientY;
      ox=(e.clientX-r.left-gv.tx)/gv.s-node._x;oy=(e.clientY-r.top-gv.ty)/gv.s-node._y;
      g.setPointerCapture(e.pointerId);
    }else{
      pan={x:e.clientX,y:e.clientY,tx:gv.tx,ty:gv.ty};svg.setPointerCapture(e.pointerId);
    }
  });
  svg.addEventListener('pointermove',e=>{
    const r=svg.getBoundingClientRect();
    if(node){
      if(Math.abs(e.clientX-startX)+Math.abs(e.clientY-startY)>3)moved=true;
      if(!moved)return;
      node._x=Math.round(((e.clientX-r.left-gv.tx)/gv.s-ox)*10)/10;
      node._y=Math.round(((e.clientY-r.top-gv.ty)/gv.s-oy)*10)/10;
      node.mx=node._x;node.my=node._y;
      const el=svg.querySelector('.gnode[data-id="'+CSS.escape(node.id)+'"]');
      if(el)el.setAttribute('transform','translate('+node._x+','+node._y+')');
      paintEdges(w);applyDim(w);
    }else if(pan){
      gv.tx=pan.tx+(e.clientX-pan.x);gv.ty=pan.ty+(e.clientY-pan.y);applyT(w);
    }
  });
  const end=e=>{
    if(node&&!moved)openPerson(w,node);
    node=null;pan=null;
    if(svg.hasPointerCapture&&e&&e.pointerId!=null){try{svg.releasePointerCapture(e.pointerId)}catch{}}
  };
  svg.addEventListener('pointerup',end);svg.addEventListener('pointercancel',()=>{node=null;pan=null});
  svg.addEventListener('dblclick',e=>{if(!e.target.closest('.gnode'))fitGraph(w)});
  svg.parentElement.querySelector('.gtools').addEventListener('click',e=>{
    const b=e.target.closest('button');if(!b)return;
    const act=b.dataset.g;
    if(act==='in')zoomAt(w,gv.s*1.2);
    if(act==='out')zoomAt(w,gv.s/1.2);
    if(act==='fit')fitGraph(w);
    if(act==='auto'){data.people.forEach(p=>{p.mx=null;p.my=null});layoutGraph();paintEdges(w);paintNodes(w);applyDim(w);fitGraph(w);toast('已按关系重新排布')}
  });
}
/* 用关系图替换人物列表 */
const baseList=list;
list=function(w){
  const host=w.el&&w.el.querySelector('.list');
  if(w.active==='people'&&host){drawGraph(w);return}
  baseList(w);
};
/* 人物编辑表单 */
$('#personModal').innerHTML='<form class="dialog person-dialog" id="pf"><header><h3 id="pfTitle">新增人物</h3><small>填写姓名即可保存，其余信息可以随时补充。</small></header><div class="person-fields">'+
  '<section><h4>基本信息</h4>'+
  '<div class="two-fields"><label class="field" for="pfName">姓名 <span class="required">*</span><input id="pfName" maxlength="40" placeholder="人物姓名"></label>'+
  '<label class="field" for="pfGender">性别<select id="pfGender"><option value="">未标注</option><option>男</option><option>女</option></select></label></div>'+
  '<div class="two-fields"><label class="field" for="pfAge">年龄<input id="pfAge" maxlength="12" placeholder="可留空"></label>'+
  '<label class="field" for="pfIdentity">身份<input id="pfIdentity" maxlength="30" placeholder="医生、管家…"></label></div>'+
  '<label class="field" for="pfTags">标签<input id="pfTags" maxlength="80" placeholder="用顿号分隔，例如：赵家、医生、关键证人"></label>'+
  '<label class="field" for="pfSkills">技能<textarea id="pfSkills" placeholder="擅长什么，或有什么特殊能力"></textarea></label>'+
  '<label class="field" for="pfTraits">性格<textarea id="pfTraits" placeholder="谨慎、冲动、表面温和…"></textarea></label></section>'+
  '<section><h4>人物关系</h4><div id="pfRelations"></div><button class="subtle" id="pfAddRel" type="button">＋ 添加关系</button>'+
  '<div class="empty">选好关系后，标签会按两人的性别和年龄自动生成；信息不足时才需要确认。</div></section>'+
  '<section><h4>相关事件</h4><div id="pfEvents"></div></section>'+
  '<div class="error" id="pfError" role="alert"></div></div>'+
  '<div class="actions"><button type="button" class="danger" id="pfDelete">删除人物</button><button type="button" id="pfCancel">取消</button><button class="save-person" type="submit">保存</button></div></form>';
let editPerson=null,editorWin=null;
function personAgeVal(v){const m=String(v||'').match(/\d+/);return m?+m[0]:null}
function relDerive(cat,self,other,dir){
  const g1=self.gender,g2=other.gender,ya=personAgeVal(self.age),yb=personAgeVal(other&&other.age);
  if(cat==='夫妻')return{kind:'spouse',label:'夫妻'};
  if(cat==='情侣'||cat==='前任'||cat==='暧昧'||cat==='祖孙'||cat==='叔侄')return{kind:'other',label:cat};
  if(cat==='兄弟姐妹'){
    let label='兄弟姐妹';
    if(g1&&g2){
      if(g1===g2)label=g1==='男'?'兄弟':'姐妹';
      else if(ya!=null&&yb!=null&&ya!==yb)label=(ya>yb?g1:g2)==='男'?'兄妹':'姐弟';
    }
    return{kind:'sibling',label};
  }
  let selfIsParent=cat==='父母';
  if(ya!=null&&yb!=null&&ya!==yb)selfIsParent=ya>yb;
  else if(dir)selfIsParent=dir==='self';
  else return{kind:'parent',need:'dir'};
  const par=selfIsParent?self:other,kid=selfIsParent?other:self;
  const role=par.gender==='男'?'父':par.gender==='女'?'母':'';
  const label=!role?'父母':role+(kid.gender==='男'?'子':kid.gender==='女'?'女':'亲');
  return{kind:'parent',label,selfIsParent};
}
function refreshRelRows(){[...$('#pfRelations').children].forEach(r=>{if(r._paint)r._paint()})}
function relRow(edge){
  const row=document.createElement('div');row.className='rel-row';
  const others=data.people.filter(p=>!editPerson||p.id!==editPerson.id);
  const cats=['夫妻','情侣','前任','暧昧','父母','子女','兄弟姐妹','祖孙','叔侄','其他'];
  let cat='夫妻';
  if(edge){
    if(edge.kind==='spouse')cat='夫妻';
    else if(edge.kind==='sibling')cat='兄弟姐妹';
    else if(edge.kind==='parent')cat=edge.selfIsParent?'父母':'子女';
    else cat=['情侣','前任','暧昧','祖孙','叔侄'].indexOf(edge.label)>=0?edge.label:'其他';
  }
  row.innerHTML='<select class="rel-person" aria-label="关联人物"><option value="">选择人物</option>'+
    others.map(p=>'<option value="'+safe(p.id)+'">'+safe(p.title)+'</option>').join('')+'</select>'+
    '<select class="rel-cat" aria-label="关系">'+cats.map(c=>'<option>'+c+'</option>').join('')+'</select>'+
    '<button type="button" class="remove" aria-label="移除关系">×</button>'+
    '<div class="rel-note"></div>';
  row.querySelector('.rel-person').value=edge&&edge.other||'';
  row.querySelector('.rel-cat').value=cat;
  let dir=edge&&edge.kind==='parent'?(edge.selfIsParent?'self':'other'):null;
  let free=edge&&cat==='其他'?edge.label:'';
  const note=row.querySelector('.rel-note');
  function paint(){
    cat=row.querySelector('.rel-cat').value;
    const otherId=row.querySelector('.rel-person').value;
    const other=data.people.find(p=>p.id===otherId);
    if(!other){row._rel=null;note.innerHTML='选好人物后自动生成关系标签';return}
    const self={gender:$('#pfGender').value,age:$('#pfAge').value};
    if(cat==='其他'){
      row._rel={kind:'other',label:free||'其他'};
      note.innerHTML='<input class="rel-free" maxlength="20" placeholder="自定义关系，如：师徒" value="'+safe(free)+'">';
      const inp=note.querySelector('input');
      inp.oninput=()=>{free=inp.value.trim();row._rel={kind:'other',label:free||'其他'}};
      return;
    }
    const d=relDerive(cat,self,other,dir);
    if(d.need==='dir'){
      row._rel=null;
      note.innerHTML='<span>年龄未填或相同，谁是长辈？</span><button type="button" data-d="self">我是长辈</button><button type="button" data-d="other">'+safe(other.title)+'是长辈</button>';
      note.querySelectorAll('button').forEach(b=>b.onclick=()=>{dir=b.dataset.d;paint()});
      return;
    }
    row._rel={kind:d.kind,label:d.label,selfIsParent:d.selfIsParent};
    note.innerHTML='连线标签：<b>'+safe(d.label)+'</b>'+(d.kind==='parent'?' · '+(d.selfIsParent?'你是长辈':'对方是长辈'):'');
  }
  row._paint=paint;
  row.querySelector('.rel-person').onchange=()=>{dir=null;paint()};
  row.querySelector('.rel-cat').onchange=()=>{dir=null;paint()};
  row.querySelector('.remove').onclick=()=>row.remove();
  paint();
  $('#pfRelations').append(row);
}function openPersonEditor(w,r){
  editorWin=w;editPerson=r;
  $('#pfTitle').textContent=r?'编辑人物':'新增人物';
  $('#pfName').value=r?r.title||'':'';
  $('#pfGender').value=r?r.gender||'':'';
  $('#pfAge').value=r?(r.age||'').replace(/岁$/,''):'';
  $('#pfIdentity').value=r?r.identity||'':'';
  $('#pfSkills').value=r?r.skills||'':'';
  $('#pfTraits').value=r?r.traits||'':'';
  $('#pfTags').value=r?(r.tags||[]).join('、'):'';
  $('#pfRelations').innerHTML='';
  if(r)personRelations.filter(e=>e.a===r.id||e.b===r.id).forEach(e=>{
    relRow({other:e.a===r.id?e.b:e.a,kind:e.kind,label:e.label,selfIsParent:e.kind==='parent'&&e.a===r.id});
  });
  $('#pfAddRel').disabled=data.people.filter(p=>!r||p.id!==r.id).length===0;
  $('#pfDelete').hidden=!r;
  $('#pfEvents').innerHTML=data.time.length?data.time.map(e=>'<label class="event-check"><input type="checkbox" value="'+safe(e.id)+'" '+(r&&e.people&&e.people.includes(r.id)?'checked':'')+'><span>'+safe(e.title)+'<small>'+safe(e.meta||'时间未知')+'</small></span></label>').join(''):'<p class="empty">时间线还没有事件。</p>';
  $('#pfError').textContent='';$('#personModal').hidden=false;$('#pfName').focus();
}
window.openPerson=openPersonEditor;
$('#pfAddRel').onclick=()=>relRow(null);
$('#pfCancel').onclick=()=>$('#personModal').hidden=true;
$('#pfDelete').onclick=()=>{
  if(!editPerson)return;
  if(!confirm('删除「'+editPerson.title+'」？与这个人物相关的连线也会一起删除。'))return;
  data.people=data.people.filter(p=>p!==editPerson);
  for(let i=personRelations.length-1;i>=0;i--)if(personRelations[i].a===editPerson.id||personRelations[i].b===editPerson.id)personRelations.splice(i,1);
  data.time.forEach(e=>{if(e.people)e.people=e.people.filter(id=>id!==editPerson.id)});
  $('#personModal').hidden=true;refreshAll();toast('已删除人物');
};
$('#pf').onsubmit=ev=>{
  ev.preventDefault();
  const name=$('#pfName').value.trim();
  if(!name){$('#pfName').focus();$('#pfError').textContent='请填写姓名。';return}
  const rows=[...$('#pfRelations').children];
  const edges=[];
  for(const row of rows){
    const other=row.querySelector('.rel-person').value;
    if(!other)continue;
    const st=row._rel;
    if(!st){$('#pfError').textContent='有一段关系还不明确，请先选择谁是长辈。';return}
    edges.push({other,kind:st.kind,label:st.label,selfIsParent:st.selfIsParent});
  }
  const p=editPerson||{id:entityId('person'),body:''};
  Object.assign(p,{
    title:name,gender:$('#pfGender').value,age:$('#pfAge').value.trim(),
    identity:$('#pfIdentity').value.trim(),skills:$('#pfSkills').value.trim(),traits:$('#pfTraits').value.trim()
  });
  p.tags=parseTags($('#pfTags').value);
  p.meta=[p.age?p.age+'岁':'',p.identity].filter(Boolean).join(' · ')||'人物档案';
  if(!editPerson)data.people.push(p);
  for(let i=personRelations.length-1;i>=0;i--)if(personRelations[i].a===p.id||personRelations[i].b===p.id)personRelations.splice(i,1);
  edges.forEach(e=>{const swapped=e.kind==='parent'&&e.selfIsParent===false;personRelations.push({id:entityId('relation'),a:swapped?e.other:p.id,b:swapped?p.id:e.other,kind:e.kind,label:e.label})});
  const picked=new Set([...$('#pfEvents').querySelectorAll('input:checked')].map(c=>c.value));
  data.time.forEach(e=>{e.people=e.people||[];e.people=e.people.filter(id=>id!==p.id);if(picked.has(e.id))e.people.push(p.id)});
  $('#personModal').hidden=true;refreshAll();
  toast(editPerson?'人物资料已更新':'已添加人物');
};
$('#pfName').oninput=()=>$('#pfError').textContent='';
function refreshAll(){wins.forEach(w=>{if(!w.el.isConnected)return;try{filters(w);list(w)}catch(e){console.error(e)}})}
wins.forEach(w=>{if(w.active==='people')list(w)});
