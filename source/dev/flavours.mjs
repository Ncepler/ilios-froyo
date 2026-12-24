// The hero in all six flavours at 67% of the scroll, plus: is a scroll position the same picture from either side (same: true).   node source/dev/flavours.mjs <outdir>
import pw from '/opt/node-tools/node_modules/playwright/index.mjs';import fs from 'fs';
const S=process.argv[2];
const b=await pw.chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const p=await b.newPage({viewport:{width:700,height:600}});p.on('console',m=>{if(m.type()==='error')console.log('ERR',m.text())});p.on('pageerror',e=>console.log('PAGEERR',e.message));
await p.goto('http://localhost:8080/');await p.waitForFunction(()=>window.__ilios?.cam().cup,null,{timeout:60000});
for(const f of [0,1,2,3,4,5]){const d=await p.evaluate(f=>{const i=window.__ilios;i.setP(.05);i.setFlavor(f,true);i.setP(.67);i.render();return document.querySelector('#gl').toDataURL('image/jpeg',.92)},f);fs.writeFileSync(`${S}/f-${f}.jpg`,Buffer.from(d.split(',')[1],'base64'))}
// scrub both ways: same picture; and cost of a step
console.log(await p.evaluate(()=>{const i=window.__ilios,g=document.querySelector('#gl'),s=q=>{i.setP(q);i.render();return g.toDataURL()};const a=s(.55);s(.8);s(.3);const c=s(.55);const r=i.pour();const T=[];for(let k=0;k<60;k++){const t0=performance.now();r.setTime(3+k*.1);T.push(performance.now()-t0)}T.sort((x,y)=>x-y);return {same:a===c,setTimeMs:[T[30],T[58]]}}));
await b.close();
