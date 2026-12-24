// The hero at given scroll positions, 0..1.   node source/dev/heroscroll.mjs <outprefix> <w> <h> p p p ...
import pw from '/opt/node-tools/node_modules/playwright/index.mjs';
const [out,w,h,...ps]=process.argv.slice(2);
const b=await pw.chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const p=await b.newPage({viewport:{width:+w,height:+h}}); p.on('console',m=>{if(m.type()==='error')console.log('ERR',m.text())}); p.on('pageerror',e=>console.log('PAGEERR',e.message));
await p.goto('http://localhost:8080/',{waitUntil:'load'}); await p.waitForFunction(()=>window.__ilios&&window.__ilios.cam().cup,null,{timeout:60000}); 
for(const q of ps){ await p.evaluate(v=>{window.__ilios.setP(+v)},q); await p.waitForTimeout(400); const d=await p.evaluate(v=>{window.__ilios.setP(+v);window.__ilios.render();return [...document.querySelectorAll('canvas')][0].toDataURL('image/jpeg',.92)},q); (await import('fs')).writeFileSync(`${out}-${q}.jpg`,Buffer.from(d.split(',')[1],'base64')); console.log(q); }
await b.close();
