// year-in-motion engine: drawing tools, calendars, maps, transitions.
// Every frame is a pure function of B, the time in beats. No CSS animation and no Math.random: a frame drawn twice is identical.
const D=window.DATA,Y=D.year,T=D.words,A=D.style.accent,ON=D.style.on,W=D.style.paper,K=D.style.ink,PAL=D.style.palette,BT=D.bt,F='IT,system-ui,Noto Sans,sans-serif',TAU=Math.PI*2;
let B=0,H='',sigImg;
const beatAt=n=>{const g=D.beats;let lo=0,hi=g.length-2;while(lo<hi){const m=(lo+hi+1)>>1;g[m]<=n?lo=m:hi=m-1}return lo+(n-g[lo])/(g[lo+1]-g[lo])}; // real beat times, so a song that drifts stays in sync

// ---- numbers
const clamp=(x,a=0,b=1)=>x<a?a:x>b?b:x,P=(from,to,t=B)=>clamp((t-from)/(to-from)),L=(a,b,u)=>a+(b-a)*u;
const out3=u=>1-Math.pow(1-u,3),out5=u=>1-Math.pow(1-u,5),in3=u=>u*u*u,inout=u=>u<.5?4*u*u*u:1-4*Math.pow(1-u,3);
const spring=(b,k=420,d=19)=>{if(b<=0)return 0;const t=b*BT/30,c=d/2,w=Math.sqrt(Math.max(1,k-c*c));return 1-Math.exp(-c*t)*(Math.cos(w*t)+c/w*Math.sin(w*t))};
const rnd=i=>{const s=Math.sin(i*127.1+311.7)*43758.5453;return s-Math.floor(s)}; // the same "random" numbers in every frame
const pulse=(k=6)=>Math.exp(-(((B%1)+1)%1)*k);

// ---- boxes and text
const put=s=>{H+=s},div=(st,inner='')=>`<div style="${st}">${inner}</div>`,at=(x,y,w,h)=>`left:${x}px;top:${y}px;width:${w}px;height:${h}px;`;
const group=(st,fn)=>{put(`<div style="inset:0;${st}">`);fn();put('</div>')},fill=(c,st='')=>put(div(`inset:0;background:${c};${st}`));
const box=(x,y,w,h,st,inner)=>put(div(at(x,y,w,h)+st,inner)),svg=(s,st='')=>put(`<svg style="left:0;top:0;overflow:visible;${st}" width="1080" height="1920">${s}</svg>`);
const disc=(x,y,r,c=A,op=1)=>{if(r>0)box(x-r,y-r,2*r,2*r,`border-radius:50%;background:${c};opacity:${op}`)};
const shade=(a=.5)=>fill(`linear-gradient(rgba(0,0,0,${a}),rgba(0,0,0,0) 34%,rgba(0,0,0,0) 60%,rgba(0,0,0,${a}))`);
const esc=t=>String(t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c]);
const pen=document.createElement('canvas').getContext('2d'),wide=(t,size=1,wt=800)=>{pen.font=`${wt} 100px ${F}`;return(pen.measureText(t).width/100-.035*[...t].length)*size};
const fit=(t,max,w=900,wt=800)=>Math.min(max,w/wide(t,1.02,wt));
const text=(t,x,y,size,wt,col,st='')=>put(div(`left:${x}px;top:${y}px;white-space:nowrap;font:${wt} ${size}px/1.2 ${F};letter-spacing:-.03em;color:${col};font-variant-numeric:tabular-nums;${st}`,esc(t)));
const middle=(t,y,size,wt,col,st='')=>put(div(`left:-600px;width:2280px;text-align:center;top:${y}px;white-space:nowrap;font:${wt} ${size}px/1.2 ${F};letter-spacing:-.04em;color:${col};${st}`,esc(t)));
// letters rise one after another. Joined scripts (Arabic, Devanagari, Thai...) rise word by word, because their letters must not be split.
const JOINED=/[\u0590-\u109f\u1780-\u17ff]/,bits=t=>JOINED.test(t)?t.split(/(\s+)/):[...new Intl.Segmenter().segment(t)].map(x=>x.segment);
const roll=(t,x,y,size,wt,col,b0,o={})=>{let s='';bits(String(t)).forEach((c,i)=>{const u=out5(P(b0+i*.06,b0+i*.06+.8));
 s+=`<span style="display:inline-block;overflow:hidden;height:${size*1.28}px;vertical-align:top;padding:0 .03em;margin:0 -.03em"><span style="display:inline-block;transform:translateY(${(1-u)*112}%)${o.spin?` rotate(${(1-u)*25}deg)`:''};color:${o.cols?o.cols[i%o.cols.length]:col}">${/^\s+$/.test(c)?'&nbsp;':esc(c)}</span></span>`});
 put(`<div dir="auto" style="${x==null?'left:-600px;width:2280px;text-align:center':`left:${x}px`};top:${y}px;white-space:nowrap;font:${wt} ${size}px/1.28 ${F};letter-spacing:-.04em;${o.st||''}">${s}</div>`)};
// a headline that always fits: shrinks, and breaks into two lines when one line would be too small. Returns its height.
const lines=(t,max,w)=>{t=String(t);const one=fit(t,max,w),ws=t.split(' ');if(one>=max*.55||ws.length<2)return[[t],one];let best=[[t],one];for(let i=1;i<ws.length;i++){const p=[ws.slice(0,i).join(' '),ws.slice(i).join(' ')],s=Math.min(fit(p[0],max,w),fit(p[1],max,w));if(s>best[1])best=[p,s]}return best};
const tall=(t,max,w=910)=>{const[l,s]=lines(t,max,w);return l.length*s*1.08+s*.12};
const head=(t,x,y,max,col,b0,o={})=>{const[l,s]=lines(t,max,o.w||910);l.forEach((p,i)=>roll(p,x,y+i*s*1.08,s,o.wt||800,col,b0+i*.25,o));return l.length*s*1.08+s*.12};
const marquee=(t,y,size,dx,col,hollow)=>{const n=Math.ceil(3400/wide(t+'  ',size))+1;put(div(`left:${-1100+dx}px;top:${y}px;white-space:nowrap;font:800 ${size}px/1.1 ${F};letter-spacing:-.04em;${hollow?`color:transparent;-webkit-text-stroke:3px ${col}`:`color:${col}`}`,(esc(t)+'&nbsp; ').repeat(n)))};

// ---- pictures. A shot has a focus point (fx, fy from 0 to 1) that stays in view whatever the crop.
const shot=id=>D.shots[id],src=(id,b=0,speed=1)=>{const s=shot(id);if(!s.clip)return`media/img/${id}.jpg`;const n=s.clip;let f=Math.max(0,Math.floor(b*BT*speed));if(n>1){f%=2*n-2;if(f>=n)f=2*n-2-f}else f=0;return`media/clips/${id}/${String(f+1).padStart(4,'0')}.jpg`}; // short clips play forward, then back
const aim=(id,w,h,dx=0)=>{const s=shot(id),k=Math.max(w/s.w,h/s.h),one=(p,full,box,mid)=>full-box<1?50:clamp((p*full-box*mid)/(full-box)*100,0,100);return`${clamp(one(s.fx,s.w*k,w,.5)+dx,0,100)}% ${one(s.fy,s.h*k,h,.42)}%`};
const image=(id,w,h,o={})=>{const p=aim(id,w,h,o.dx);return`<img src="${o.cut?`media/cut/${id}.png`:o.small?`media/small/${id}.jpg`:src(id,o.b,o.speed)}" style="width:100%;height:100%;object-fit:cover;object-position:${p};transform-origin:${o.origin||p};transform:scale(${(o.k||1.02)*(shot(id).zoom||1)});${o.filter?`filter:${o.filter};`:''}">`};
const pic=(id,x,y,w,h,o={})=>box(x,y,w,h,`border-radius:${o.r??40}px;overflow:hidden;transform:${o.tf||'none'};opacity:${o.op??1};${o.flat?'':'box-shadow:0 22px 60px rgba(0,0,0,.34);'}`,image(id,w,h,o)+(o.over||''));
const full=(id,o={})=>box(0,0,1080,1920,'overflow:hidden',image(id,1080,1920,o));
const layered=(id,b,d,behind,k0=1.04)=>{const k=L(k0,k0+.09,clamp(b/d));full(id,{k,b});behind();full(id,{k:k*1.006,cut:1})}; // photo, then anything, then the person on top
const over=id=>{const s=shot(id),H=s.h*Math.max(1080/s.w,1920/s.h),f=parseFloat(aim(id,1080,1920).split(' ')[1])/100;return s.top==null?620:s.top*H-(H-1920)*f}; // where the top of the head is on a full-screen photo
// a cut-out person as a sticker, or a small tilted photo when there is no cut-out
const piece=(id,cx,cy,h,b0,o={})=>{const s=shot(id),u=spring(B-b0,o.k||300,o.c||15);if(u<=0)return;const r=s.sticker?s.sticker[0]/s.sticker[1]:clamp(s.w/s.h,.7,1.3);let hh=h,w=h*r;if(w>(o.maxw||1000)){w=o.maxw||1000;hh=w/r}if(!s.sticker){hh*=.8;w*=.8}
 const st=`${at(cx-w/2+(o.fx||0)*(1-u),cy-hh/2+(o.fy||0)*(1-u)+(s.sticker?(h-hh)/2:0),w,hh)}transform:rotate(${(o.rot||0)+(o.wob??1.5)*Math.sin(B*Math.PI/2)+(1-u)*(o.spin??20)}deg) scale(${(o.fx||o.fy?1:u)*(1+.018*pulse())});transform-origin:50% 85%;`;
 s.sticker?put(`<img class="a" src="media/cut/s_${id}.png" style="${st}filter:drop-shadow(0 20px 26px rgba(0,0,0,.35))">`):put(div(st+`border-radius:${Math.min(44,h*.08)}px;overflow:hidden;border:${Math.max(6,h*.014)}px solid #fff;box-shadow:0 22px 50px rgba(0,0,0,.35)`,image(id,w,hh,{b:B-b0})))};
// a photo card whose subject steps out over the top edge
const popout=(id,x,y,w,h,b,grow=.2)=>{const u=spring(b,300,18),v=spring(b-.45,300,15),s=shot(id);if(u<=0)return;group(`transform-origin:540px ${y+h}px;transform:translateY(${(1-u)*500}px)`,()=>{pic(id,x,y,w,h,{k:1,b});
 if(s.sticker)box(x,y,w,h,'clip-path:inset(-700px 0 0 0 round 0 0 40px 40px)',image(id,w,h,{cut:1,k:1+grow*v,origin:`${s.fx*100}% 100%`}))})};

// ---- calendars
const MN=T.months,MS=T.months_short,lead=m=>(new Date(Y,m,1).getDay()-D.week+7)%7,len=m=>new Date(Y,m+1,0).getDate(),nice=(m,d)=>T.date.replace(/[dMY]/g,c=>({d,M:MN[m],Y})[c]);
// tear-off date block that flips up to the day of the photo
function chip(m,d,x,y,b0,o={}){const u=spring(B-b0,360,18);if(u<=0)return;const n=Math.min(3,d-1),q=P(b0+.15,b0+1.15)*n,i=Math.min(n,Math.floor(q)),f=i<n?q-i:0,z=o.size||1;
 const face=(v,tf='')=>div(`left:0;top:62px;width:190px;height:148px;background:#fff;border-radius:0 0 26px 26px;transform-origin:50% 0;text-align:center;font:800 124px/142px ${F};letter-spacing:-.05em;color:#111;${tf}`,v);
 box(x,y,190,210,`transform:scale(${z*u}) rotate(${(o.rot??-5)*u}deg);filter:drop-shadow(0 14px 22px rgba(0,0,0,.35));perspective:900px;perspective-origin:50% 0`,div(`left:0;top:0;width:190px;height:63px;background:${A};border-radius:26px 26px 0 0;text-align:center;font:800 38px/64px ${F};color:${ON};letter-spacing:.04em`,esc(MS[m]))+(i<n?face(d-n+i+1)+face(d-n+i,`transform:rotateX(${in3(f)*89}deg);filter:brightness(${1-f*.3})`):face(d)))}
const PX=90,PY=470,PW=900,PH=980,cell=(m,d)=>{const i=lead(m)+d-1;return[PX+90+(i%7)*120,PY+401+Math.floor(i/7)*102]};
function page(m,o){let s=div(at(0,0,PW,215)+`background:${A};border-radius:48px 48px 0 0`,div(`left:50px;top:44px;font:800 ${fit(MN[m],104,600)}px/125px ${F};letter-spacing:-.04em;color:${ON}`,esc(MN[m]))+div(`right:50px;top:76px;font:300 64px/1.2 ${F};color:${ON}`,Y));
 for(let i=0;i<7;i++)s+=div(at(30+i*120,245,120,60)+`text-align:center;font:600 34px/60px ${F};color:#999`,esc(T.weekdays[(i+D.week)%7]));
 for(let d=1;d<=len(m);d++){const[x,y]=cell(m,d),r=o.wave==null?1:spring(o.wave-Math.hypot(x-o.tx,y-o.ty)/900),h=o.days&&o.days[d];
  s+=div(at(x-PX-60,y-PY-51,120,102)+`text-align:center;font:${h?800:400} 48px/102px ${F};color:${h>.5?ON:'#111'};transform:scale(${r.toFixed(3)});opacity:${h?1:1-.72*(o.dim||0)}`,(h>0?div(at(60-54*h,51-54*h,108*h,108*h)+`border-radius:50%;background:${A}`):'')+`<span style="position:relative">${d}</span>`)}
 return div('inset:0;background:#fff;border-radius:48px;box-shadow:0 30px 90px rgba(0,0,0,.18)',s+(o.over||''))}
const spine=()=>{let r='';for(let q=0;q<9;q++)r+=div(at(76+q*92,-26,14,52)+'border-radius:8px;background:#222');return r};
// wall calendar: pages lift over the spine, days ripple in, a pen circles the date
function wallpages(b,from,m,day,turn){const[tx,ty]=cell(m,day),n=m-from,st=turn/Math.max(1,n),i=Math.min(n,Math.floor(Math.max(0,b)/st)),u=i<n?inout(clamp((b/st-i)*1.2)):1;
 const ring=inout(P(turn+.7,turn+1.5,b)),ink=out3(P(turn+1.5,turn+1.9,b)),dim=P(turn+.7,turn+1.4,b),R=52,ln=TAU*R*1.18,o={tx,ty},sheet=(k,e,tf='')=>div(`inset:0;transform-origin:50% 0;${tf}`,page(k,e));
 const over=`<svg style="left:0;top:0;overflow:visible" width="${PW}" height="${PH}"><g transform="translate(${tx-PX} ${ty-PY}) rotate(-70)"><path d="M${R} 4C${R} ${R*1.4},${-R*1.1} ${R*1.35},${-R*1.08} 0S${R*.9} ${-R*1.4},${R*1.1} 14" fill="none" stroke="${A}" stroke-width="9" stroke-linecap="round" stroke-dasharray="${ln}" stroke-dashoffset="${ln*(1-ring)}"/></g></svg>`;
 const s=i<n?sheet(from+i+1,o)+(u<1?sheet(from+i,o,`transform:rotateX(${u*90}deg);filter:brightness(${1-u*.25})`):''):sheet(m,{...o,days:{[day]:ink},dim,wave:b-(n?turn:0)+.35,over});
 box(PX,PY,PW,PH,`perspective:2600px;perspective-origin:50% 0;transform:translateY(${(1-spring(b+.4,260,24))*900}px) scale(${1+.05*inout(P(turn+.6,turn+2,b))})`,s+spine())}
// one month page where the dot jumps from trip to trip
function hoppage(b,m,days,t0){const pts=days.map(d=>cell(m,d)),n=days.length-1,q=n?inout(P(t0,t0+.9,b)):1,a=pts[Math.max(0,n-1)],z=pts[n],s={};days.forEach((d,i)=>s[d]=i<n?.72:0);
 const x=L(a[0],z[0],q),y=L(a[1],z[1],q)-(n?Math.sin(Math.PI*q)*230:0),land=P(t0+.9,t0+1.5,b);
 box(PX,PY,PW,PH,`transform:translateY(${(1-spring(b+.3,260,24))*900}px)`,page(m,{tx:z[0],ty:z[1],days:s,dim:.75})+spine());
 const drop=n?1:out3(P(.8,1.4,b));if(drop>0){disc(x,n?y:L(y-900,y,drop),54);if(land>0&&land<1)disc(z[0],z[1],54+land*150,A,.4*(1-land));if(q>.85&&drop>.9)box(x-60,y-51,120,102,`text-align:center;font:800 48px/102px ${F};color:${ON}`,days[n])}}
// spinning date wheel, like setting a date on a phone
function datewheel(b,m,d,col){const u=out5(P(0,1.9,b)),cy=960;box(70,cy-95,940,190,`background:#8882;border-radius:46px;transform:scaleX(${spring(b+.3)})`);
 const column=(name,end,x,w,al,size,turns)=>{const p=end-(1-u)*turns;for(let k=-4;k<=4;k++){const i=Math.round(p)+k,a=(i-p)*.36;if(Math.abs(a)>1.5)continue;const v=name(i);box(x,cy+Math.sin(a)*412-90,w,180,`text-align:${al};white-space:nowrap;font:${Math.abs(i-p)<.5?800:400} ${fit(String(v),size,w)}px/180px ${F};letter-spacing:-.04em;color:${col};transform:scale(${Math.cos(a)*.35+.65},${Math.cos(a)});opacity:${Math.cos(a)**3};filter:blur(${((1-u)*6).toFixed(1)}px)`,esc(v))}};
 const wrap=(i,n)=>((i%n)+n)%n;column(i=>wrap(i-1,31)+1,d,90,200,'right',130,26);column(i=>MN[wrap(i,12)],m,300,440,'center',98,9);column(i=>i,Y,770,240,'left',98,7)}
// twelve small months at once
const YG=(m,d)=>{const i=lead(m)+d-1;return[96+(m%3)*314+(i%7)*39,400+Math.floor(m/3)*322+Math.floor(i/7)*39]};
function yeargrid(c,tf='none'){let s='',k=0;for(let m=0;m<12;m++){const y0=YG(m,1)[1],h=c.head(m);if(h>0)s+=`<text x="${81+(m%3)*314}" y="${y0-36}" font-family='${F}' font-weight="800" font-size="36" letter-spacing="-1" fill="${c.ink}" opacity="${h}">${esc(MN[m])}</text>`;
  for(let d=1;d<=len(m);d++,k++){const[x,y]=YG(m,d),[r,f]=c.day(k,m,d);if(r>.01)s+=`<rect x="${(x-15*r).toFixed(1)}" y="${(y-15*r).toFixed(1)}" width="${(30*r).toFixed(1)}" height="${(30*r).toFixed(1)}" rx="${(8*r).toFixed(1)}" fill="${f}"/>`+(c.num?`<text x="${x}" y="${y+5.5}" text-anchor="middle" font-family='${F}' font-weight="600" font-size="16" fill="${c.num(m,d)}" opacity="${c.numop}">${d}</text>`:'')}}
 svg(s,`transform-origin:0 0;transform:${tf}`)}

// ---- maps. Points are [longitude, mercator y]; build.py cuts the land shapes to what the camera will see.
const SKY='#0a0f18',LENS=2200,flat=(a,c)=>Math.hypot(a[0]-c[0],a[1]-c[1]);
const unproject=y=>(2*Math.atan(Math.exp(-y*Math.PI/180))-Math.PI/2)*180/Math.PI;
function ground(M,{cam,z,tilt=0,oy=1080,op=1,rings=[]}){const th=tilt*Math.PI/180,c=Math.cos(th),s=Math.sin(th),still='vector-effect="non-scaling-stroke"';
 const see=(p,h=0)=>{const dx=(p[0]-cam[0])*z,dy=(p[1]-cam[1])*z,k=LENS/(LENS-(dy*s+h*c));return[540+dx*k,oy+(dy*c-h*s)*k]};
 const st=[.05,.1,.25,.5,1,2,5,10,20,45].find(v=>v*z>75)||90;let g='';for(let x=Math.floor((cam[0]-1400/z)/st)*st;x<cam[0]+1400/z;x+=st)g+=`M${x} ${cam[1]-3700/z}V${cam[1]+2000/z}`;for(let y=Math.floor((cam[1]-3700/z)/st)*st;y<cam[1]+2000/z;y+=st)g+=`M${cam[0]-1400/z} ${y}H${cam[0]+1400/z}`;
 const glow=[90,56,26].map(w=>`<path d="${M.coast}" fill="none" stroke="#4b8fd6" stroke-opacity=".13" stroke-width="${w}" ${still} stroke-linejoin="round"/>`).join('');
 put(`<svg style="left:-860px;top:${oy-3700}px;transform-origin:50% 3700px;transform:perspective(${LENS}px) rotateX(${tilt}deg);opacity:${op}" width="2800" height="5700"><g transform="translate(${1400-cam[0]*z} ${3700-cam[1]*z}) scale(${z})"><path d="${g}" stroke="#2c4058" stroke-width="1.5" ${still}/>${glow}<path d="${M.land}" fill="#30353e" stroke="#b4bbc6" stroke-width="2.5" ${still}/><path d="${M.lakes}" fill="${SKY}" stroke="#4b8fd6" stroke-width="1.5" ${still}/><path d="${M.states}" fill="none" stroke="#5d6470" stroke-width="1.5" ${still}/>${M.region?`<path d="${M.region}" fill="${A}" fill-opacity=".2" stroke="${A}" stroke-opacity=".75" stroke-width="2.5" ${still}/>`:''}<path d="${M.rivers}" fill="none" stroke="#58a6ee" stroke-opacity=".8" stroke-width="${z>150?4:1.6}" ${still}/>${rings.map(([p,r,q])=>`<circle cx="${p[0]}" cy="${p[1]}" r="${r/z}" fill="none" stroke="${A}" stroke-width="5" opacity="${q}" ${still}/>`).join('')}</g></svg>`);
 fill(`linear-gradient(${SKY} 13%,#0a0f1800 40%,#0a0f1800 74%,#0a0f18e6 100%)`);return see}
function flight(see,from,to,t,z,o={}){if(t<=0)return;const hh=(o.h??.3)*flat(from,to)*z,n=60;let a='',g='',tip,foot;for(let i=0;i<=n;i++){const u=t*i/n,p=[L(from[0],to[0],u),L(from[1],to[1],u)];tip=see(p,hh*4*u*(1-u));foot=see(p);a+=(i?'L':'M')+tip[0].toFixed(1)+' '+tip[1].toFixed(1);g+=(i?'L':'M')+foot[0].toFixed(1)+' '+foot[1].toFixed(1)}
 const w=o.w||9;svg(`<path d="${g}" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="4" stroke-dasharray="1 13" stroke-linecap="round"/><path d="${a}" fill="none" stroke="${A}" stroke-opacity=".3" stroke-width="${w*2.4}" stroke-linecap="round"/><path d="${a}" fill="none" stroke="${D.style.bright}" stroke-width="${w}" stroke-linecap="round"/>${t<1?`<path d="M${tip}L${foot}" stroke="#fff" stroke-opacity=".5" stroke-width="2"/>`:''}`);if(t<1)disc(tip[0],tip[1],18,'#fff')}
const pin=(p,u,c=A,s=1)=>{if(u<=0)return;const y=p[1]-(1-Math.min(1,u))*700,k=u>1?1/u:1;svg(`<g transform="translate(${p[0]} ${y}) scale(${s/Math.sqrt(k)} ${s*k})"><path d="M0 0C-12 -34 -46 -52 -46 -92A46 46 0 1 1 46 -92C46 -52 12 -34 0 0Z" fill="${c}"/><circle cy="-92" r="18" fill="#fff"/></g>`)};
// label placement: first side that stays on screen and touches nothing already placed. Returns [x, y] or null.
const clash=(a,c)=>a[0]<c[2]&&a[2]>c[0]&&a[1]<c[3]&&a[3]>c[1];
const settle=(t,p,size,taken,order=['r','l','d','u'],gap=34)=>{const w=wide(t,size,800)+8,h=size*1.2,spots={r:[p[0]+gap,p[1]-h-16],l:[p[0]-gap-w,p[1]-h-16],d:[p[0]-w/2,p[1]+16],u:[p[0]-w/2,p[1]-h-(gap>20?96:20)]};
 for(const k of order){const[x,y]=spots[k],r=[x,y,x+w,y+h];if(x>30&&x+w<1050&&y>560&&y+h<1470&&!taken.some(q=>clash(r,q))){taken.push(r);return[x-p[0],y-p[1]]}}return null};

// ---- moving shapes
const rays=(cx,cy,n,rot,c,op)=>{let d='';for(let i=0;i<n;i++){const a=rot+i*TAU/n,w=TAU/n/4;d+=`M${cx} ${cy}L${cx+2400*Math.cos(a-w)} ${cy+2400*Math.sin(a-w)}L${cx+2400*Math.cos(a+w)} ${cy+2400*Math.sin(a+w)}Z`}svg(`<path d="${d}" fill="${c}" opacity="${op}"/>`)};
const waves=(y,cols,amp=34,sp=1)=>{let s='';cols.forEach((c,j)=>{let d='M0 2000';for(let x=0;x<=1080;x+=30)d+=`L${x} ${(y+j*95+amp*Math.sin(x/(150+j*30)+B*sp*(.7+j*.22)*(j%2?-1:1)+j*2)).toFixed(1)}`;s+=`<path d="${d}L1080 2000Z" fill="${c}"/>`});svg(s)};
const contours=(cx,cy,c,g,op=.5)=>{let s='';for(let j=0;j<15;j++){const u=out3(clamp(g*2-j*.07));if(u<=0)continue;let d='';for(let i=0;i<=72;i++){const a=i*TAU/72,r=(70+j*92)*(1+.17*Math.sin(a*3+j*.35+B*.05)+.1*Math.sin(a*5-j*.5+1)+.06*Math.cos(a*2+j));d+=(i?'L':'M')+(cx+r*Math.cos(a)).toFixed(0)+' '+(cy+r*.92*Math.sin(a)).toFixed(0)}s+=`<path d="${d}Z" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${1-u}" stroke-width="${j%4?2.5:5}"/>`}svg(`<g fill="none" stroke="${c}" opacity="${op}">${s}</g>`)};
const streaks=b=>{let l='';for(let i=0;i<16;i++)l+=`<rect x="${((rnd(i+40)*2200+b*(500+rnd(i+7)*900))%2300)-500}" y="${1000+rnd(i)*780}" width="${180+rnd(i+3)*320}" height="${2+rnd(i+1)*5}" rx="3" fill="${i%3?'#fff':A}" opacity="${.15+.35*rnd(i+12)}"/>`;svg(l,'filter:blur(2px)')};
function powder(b0,cx,cy,col,R=900,seed=1){const b=B-b0;if(b<0||b>4.5)return;const r=out5(clamp(b/2.2)),o=1-P(1.2,4.2,b);let a='',f='';for(let i=0;i<34;i++){const t=rnd(seed*97+i)*TAU,q=Math.sqrt(rnd(seed*31+i*7))*R*.62*r;a+=`<circle cx="${(cx+q*Math.cos(t)).toFixed(0)}" cy="${(cy+q*Math.sin(t)+b*b*9).toFixed(0)}" r="${(40+rnd(i+seed)*120*r).toFixed(0)}"/>`}
 for(let i=0;i<130;i++){const t=rnd(seed*17+i*3)*TAU,q=(.35+.65*rnd(seed*5+i*11))*R*r;f+=`<circle cx="${(cx+q*Math.cos(t)).toFixed(0)}" cy="${(cy+q*Math.sin(t)+b*b*16).toFixed(0)}" r="${(2+rnd(i*5+seed)*11).toFixed(1)}"/>`}svg(`<g fill="${col}" opacity="${(o*.5).toFixed(3)}" style="filter:blur(26px)">${a}</g><g fill="${col}" opacity="${o.toFixed(3)}">${f}</g>`)}
function mandala(cx,cy,r,rot,cols,g=1,w=5){let s='';[[.24,8,.13],[.42,12,.15],[.62,18,.16],[.84,27,.15]].forEach(([q,n,l],j)=>{const u=clamp(g*4-j);if(u<=0)return;const R=r*q,h=r*l*out3(u),c=cols[j%cols.length];let d='',dd='';for(let i=0;i<n;i++){const a=i*360/n;d+=`<path transform="rotate(${a})" d="M0 ${-R}C${h*.62} ${-R-h*.35} ${h*.4} ${-R-h*.85} 0 ${-R-h*1.15}C${-h*.4} ${-R-h*.85} ${-h*.62} ${-R-h*.35} 0 ${-R}Z"/>`;dd+=`<circle transform="rotate(${a+180/n})" cy="${-R-h*.55}" r="${w*1.5}"/>`}
  s+=`<g transform="rotate(${rot*(j%2?-1:1)*(1.2-j*.2)})"><g fill="none" stroke="${c}" stroke-width="${w}">${d}<circle r="${R}" stroke-width="${w*.7}"/></g><g fill="${c}">${dd}</g></g>`});svg(`<g transform="translate(${cx} ${cy})">${s}</g>`)}
function firework(b0,x,y,c,R=330,seed=1){const b=B-b0;if(b<-.7||b>2.4)return;if(b<0){const u=out3(P(-.7,0,b));return svg(`<path d="M${x} ${L(1950,y,u)}V${L(1950,y,u)+130*(1-u)+20}" stroke="${c}" stroke-width="5" stroke-linecap="round"/>`)}
 const r=out5(clamp(b/1.4)),o=1-P(.7,2.3,b);let d='',p='';for(let i=0;i<26;i++){const a=i*TAU/26+rnd(seed)*2,q=R*(i%2?.66:1),r0=q*Math.max(0,r-.45*(1-P(.5,2,b))),r1=q*r,g=b*b*22;d+=`M${x+r0*Math.cos(a)} ${y+r0*Math.sin(a)+g}L${x+r1*Math.cos(a)} ${y+r1*Math.sin(a)+g}`;p+=`<circle cx="${x+r1*Math.cos(a)}" cy="${y+r1*Math.sin(a)+g}" r="${5+4*rnd(i+seed)}"/>`}svg(`<g opacity="${o}"><path d="${d}" stroke="${c}" stroke-width="4" stroke-linecap="round" style="filter:drop-shadow(0 0 12px ${c})"/><g fill="#fff">${p}</g></g>`)}
const garland=b=>{let g='';for(let r=0;r<2;r++){const a=[-30,300,640,1110],y0=30+r*110,sag=130+r*50;for(let k=0;k<3;k++){const x0=a[k]+r*50,x1=a[k+1]+r*50;g+=`<path d="M${x0} ${y0}Q${(x0+x1)/2} ${y0+sag*2} ${x1} ${y0}" fill="none" stroke="#5b3a1a" stroke-width="3"/>`;for(let i=1;i<8;i++){const t=i/8,x=L(x0,x1,t),y=y0+sag*4*t*(1-t)+10,on=.35+.65*Math.max(0,Math.sin(B*Math.PI+i*1.7+k+r*2)),v=P(.1+r*.2+(k*8+i)*.02,.4+r*.2+(k*8+i)*.02,b);g+=`<circle cx="${x}" cy="${y}" r="22" fill="#ffb52e" opacity="${.22*on*v}"/><circle cx="${x}" cy="${y}" r="9" fill="${['#ffd56b','#ff7d5c','#ffe9b0'][i%3]}" opacity="${v*(.4+.6*on)}"/>`}}}svg(g)};
const lamp=(x,y,s,u)=>{const f=1+.12*Math.sin(B*9+x),g=clamp(u);return`<g transform="translate(${x} ${y}) scale(${s})">${g>0?`<circle cy="-46" r="${70*g*f}" fill="#ffb52e" opacity=".22"/><path transform="scale(${g} ${g*f})" d="M0 -22C-20 -44 -9 -62 0 -92C9 -62 20 -44 0 -22Z" fill="#ffd56b"/><path transform="scale(${g} ${g*f})" d="M0 -24C-9 -38 -4 -48 0 -64C4 -48 9 -38 0 -24Z" fill="#ff7a1a"/>`:''}<path d="M-62 -26Q0 -6 62 -26Q50 26 0 28Q-50 26 -62 -26Z" fill="#b4501e"/><path d="M-62 -26Q0 -6 62 -26Q0 -40 -62 -26Z" fill="#7a3010"/></g>`};
const falling=(b,n,snow)=>{let s='';for(let i=0;i<n;i++){const sp=(snow?120:330)*(.5+rnd(i+9)),y=((rnd(i)*2300+b*sp)%2200)-140,x=rnd(i+50)*1180-50+Math.sin(b*(.6+rnd(i+3))+i)*(snow?34:60),z=8+rnd(i+20)*(snow?12:22);s+=snow?`<circle cx="${x.toFixed(0)}" cy="${y.toFixed(0)}" r="${(z*.6).toFixed(1)}" fill="#fff" opacity="${(.4+.6*rnd(i+5)).toFixed(2)}"/>`:`<rect x="${-z/2}" y="${-z}" width="${z}" height="${z*1.7}" rx="3" fill="${PAL[i%PAL.length]}" transform="translate(${x.toFixed(0)} ${y.toFixed(0)}) rotate(${(b*160*(rnd(i)-.5)*3+i*40).toFixed(0)}) scale(1 ${Math.cos(b*4+i).toFixed(2)})"/>`}svg(s)};
const levels=(x,y,w,h,c,op=1)=>{const f=D.eq?.[Math.min(D.eq.length-1,Math.max(0,Math.round(B*BT)))],n=12,g=w/n;let s='';for(let i=0;i<n;i++){const v=Math.max(.04,f?f[i]/99:(.3+.7*rnd(i+Math.floor(B*4)))*pulse(2))*h;s+=`<rect x="${x+i*g+g*.14}" y="${y-v}" width="${g*.72}" height="${v}" rx="${g*.3}" fill="${c}"/>`}svg(`<g opacity="${op}">${s}</g>`)};
// signature: ink appears in the order the pen travelled (build.py stores that order in the picture)
const SIGW=820;function signature(u,y,col){const c=document.createElement('canvas');c.width=sigImg.width;c.height=sigImg.height;const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(sigImg,0,0);const d=x.getImageData(0,0,c.width,c.height),q=d.data,[r,g,b]=col;
 for(let i=0;i<q.length;i+=4){const o=(q[i]*256+q[i+1])/65535;q[i+3]=q[i+2]*clamp((u*1.02-o)*120);q[i]=r;q[i+1]=g;q[i+2]=b}x.putImageData(d,0,0);const w=Math.min(SIGW,430*c.width/c.height);put(`<img class="a" style="left:${(1080-w)/2}px;top:${y}px;width:${w}px" src="${c.toDataURL()}">`)}

// ---- transitions: the new scene arrives over the old one
const bars=(n,u,side)=>{let d='';for(let i=0;i<n;i++){const v=inout(clamp(u*1.5-i*.5/(n-1)));if(side){const h=1920/n+1,w=1080*v;d+=`M${i%2?1080-w:0} ${i*1920/n}h${w}v${h}h${-w}z`}else{const w=1080/n+1,h=1920*v;d+=`M${i*1080/n} ${i%2?1920-h:0}h${w}v${h}h${-w}z`}}return`clip-path:path('${d}')`};
const tiles=u=>{let d='';for(let r=0;r<11;r++)for(let c=0;c<6;c++){const s=181*out3(clamp(u*2-(c/6+r/11)*.5-rnd(r*6+c)*.35));d+=`M${c*180+90-s/2} ${r*175+87-s/2}h${s}v${s}h${-s}z`}return`clip-path:path('${d}')`};
const slide=dir=>(u,a,n)=>{const e=inout(u),bl=Math.sin(Math.PI*u)*14;group(`transform:translateX(${-dir*e*1080}px);filter:blur(${bl}px)`,a);group(`transform:translateX(${dir*(1-e)*1080}px);filter:blur(${bl}px)`,n)};
const TR={left:slide(1),right:slide(-1),
 circle:(u,a,n,o)=>{a();const r=2150*(in3(u)+inout(u))/2;disc(o[0],o[1],Math.min(2300,r*1.12));group(`clip-path:circle(${r*.9}px at ${o[0]}px ${o[1]}px)`,n)},
 up:(u,a,n)=>{const e=inout(u);group(`transform:translateY(${-e*620}px);filter:brightness(${1-e*.5})`,a);group(`transform:translateY(${(1-e)*1920}px)`,n)},
 flip:(u,a,n)=>{group(`filter:brightness(${.55+.45*u})`,n);group('perspective:3200px;perspective-origin:50% 0;overflow:hidden',()=>group(`transform-origin:50% 0;transform:rotateX(${inout(u)*90}deg);filter:brightness(${1-u*.35})`,a))},
 bars:(u,a,n)=>{a();group(bars(6,u),n)},hbars:(u,a,n)=>{a();group(bars(8,u,1),n)},tiles:(u,a,n)=>{a();group(tiles(u),n)},
 diag:(u,a,n)=>{a();const e=inout(u)*3100;fill(A,`clip-path:polygon(0 0,${e+200}px 0,0 ${e+200}px)`);group(`clip-path:polygon(0 0,${e}px 0,0 ${e}px)`,n)},
 zoom:(u,a,n)=>{const e=inout(u);group(`transform:scale(${1+e*1.6});opacity:${1-e}`,a);group(`transform:scale(${.55+.45*e});opacity:${P(.2,.7,u)};border-radius:60px;overflow:hidden`,n)}};
