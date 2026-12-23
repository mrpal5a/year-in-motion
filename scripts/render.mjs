// node render.mjs PROJECT [fromBeat-toBeat]          draws the frames that are new or changed
// node render.mjs PROJECT --frames 1,2,3 --out DIR [--scale .4]
// Each frame is saved only after its photos are decoded. Talks to Chrome over a pipe, because large pictures can get lost over a WebSocket.
import {spawn} from 'node:child_process';import fs from 'node:fs';import os from 'node:os';import path from 'node:path';import {pathToFileURL} from 'node:url';
const arg=process.argv.slice(2),opt=k=>{const i=arg.indexOf(k);return i<0?null:arg.splice(i,2)[1]},list=opt('--frames'),outArg=opt('--out'),scale=+(opt('--scale')||1),dir=path.resolve(arg[0]||'.');
const T=JSON.parse(fs.readFileSync(path.join(dir,'timeline.json'))),out=outArg?path.resolve(outArg):path.join(dir,'frames'),noteFile=path.join(out,'keys.json'),file=n=>path.join(out,`f${String(n+1).padStart(5,'0')}.png`);fs.mkdirSync(out,{recursive:true});
const at=b=>{const i=Math.min(T.beats.length-2,Math.floor(b));return Math.round(T.beats[i]+(b-i)*(T.beats[i+1]-T.beats[i]))},have=!outArg&&fs.existsSync(noteFile)?JSON.parse(fs.readFileSync(noteFile)):{};
let todo;if(list)todo=list.split(',').map(Number);else{const[a,z]=arg[1]?arg[1].split('-').map(Number):[0,1e9],hi=z>=T.beats.length-1?T.frames:Math.min(T.frames,at(z));todo=[];for(let n=at(a);n<hi;n++)if(have[n]!==T.keys[n]||!fs.existsSync(file(n)))todo.push(n)}
const tryPaths=[process.env.CHROME,'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/Applications/Chromium.app/Contents/MacOS/Chromium','/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge','C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe','C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe','C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',...['google-chrome','google-chrome-stable','chromium','chromium-browser','microsoft-edge'].flatMap(n=>(process.env.PATH||'').split(path.delimiter).map(p=>path.join(p,n)))],chrome=tryPaths.find(p=>p&&fs.existsSync(p));
if(!chrome){console.error('Chrome not found. Install Google Chrome, or set CHROME to its path.');process.exit(1)}
if(!todo.length){console.log('nothing to draw, every frame is up to date');process.exit()}
const W=Math.min(5,Math.max(1,Math.floor(os.cpus().length/2)),todo.length),tries={};let next=0,done=0,said=0,gaveUp=0;const save=()=>{if(!outArg)fs.writeFileSync(noteFile,JSON.stringify(have))};
async function worker(){
 const home=fs.mkdtempSync(path.join(os.tmpdir(),'year-in-motion-')),c=spawn(chrome,['--headless=new','--remote-debugging-pipe','--hide-scrollbars','--allow-file-access-from-files','--no-first-run','--force-color-profile=srgb','--user-data-dir='+home,'about:blank'],{stdio:['ignore','ignore','ignore','pipe','pipe']});
 let id=0,parts=[],loaded,sid;const wait=new Map(),load=new Promise(r=>loaded=r);
 c.stdio[4].on('data',d=>{let i;while((i=d.indexOf(0))>=0){parts.push(d.subarray(0,i));const m=JSON.parse(Buffer.concat(parts));parts=[];d=d.subarray(i+1);if(m.id){const w=wait.get(m.id);wait.delete(m.id);m.error?w[1](Error(m.error.message)):w[0](m.result)}else if(m.method==='Page.loadEventFired')loaded()}if(d.length)parts.push(d)});
 const limit=(p,s,what)=>{let t;return Promise.race([p,new Promise((_,j)=>t=setTimeout(()=>j(Error(what+' took too long')),s*1000))]).finally(()=>clearTimeout(t))};
 const send=(method,params={})=>limit(new Promise((r,j)=>{wait.set(++id,[r,j]);c.stdio[3].write(JSON.stringify({id,method,params,...(sid&&{sessionId:sid})})+'\0')}),20,method);
 let again=false;
 try{const t=(await send('Target.getTargets')).targetInfos.find(x=>x.type==='page');sid=(await send('Target.attachToTarget',{targetId:t.targetId,flatten:true})).sessionId;
  await send('Page.enable');await send('Emulation.setDeviceMetricsOverride',{width:1080,height:1920,deviceScaleFactor:scale,mobile:false});await send('Page.navigate',{url:pathToFileURL(path.join(dir,'page.html')).href});await limit(load,20,'page load');
  while(next<todo.length){const n=todo[next++];try{const r=await send('Runtime.evaluate',{expression:`frame(${n})`,awaitPromise:true});if(r.exceptionDetails)throw Error((r.exceptionDetails.exception?.description||r.exceptionDetails.text).slice(0,400));
    const s=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(file(n),Buffer.from(s.data,'base64'));have[n]=T.keys[n];if(++done%300===0){save();console.log(`${done} of ${todo.length} frames`)}}
   catch(e){const k=tries[n]=(tries[n]||0)+1;if(said++<12)console.error(`frame ${n}: ${e.message} ${k<3?'(trying again)':'(gave up)'}`);if(k<3)todo.push(n);else gaveUp++;again=true;break}}
 }finally{c.kill();await new Promise(r=>c.exitCode!=null||c.signalCode?r():c.once('exit',r));try{fs.rmSync(home,{recursive:true,force:true,maxRetries:5,retryDelay:100})}catch{}}
 if(again&&next<todo.length)return worker()}
const want=todo.length,t0=Date.now();await Promise.all(Array.from({length:W},worker)).catch(e=>{console.error(String(e));process.exitCode=1});save();
console.log(`${done} of ${want} frames in ${((Date.now()-t0)/1000).toFixed(1)} s`);process.exit(done<want||gaveUp?1:process.exitCode||0);
