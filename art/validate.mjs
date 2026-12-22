// Exercise the actual map factory in Chrome, without a login or player save.
import { chromium } from 'playwright-core';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']});
const errors=[];
const host='http://127.0.0.1:5173/';
const index=readFileSync('index.html','utf8');
const imports=index.match(/<script type="importmap">[\s\S]*?<\/script>/)[0]
  .replaceAll('https://cdn.jsdelivr.net/npm/three@0.170.0/','/vendor/three/');
try {
  const page=await browser.newPage({viewport:{width:840,height:510}});
  page.on("response",r=>{if(r.status()>=400 && r.url().includes(".js"))console.log("ERROR",r.status(),r.url())});
  page.on("requestfailed",r=>console.log("REQUEST",r.url().slice(0,120),r.failure()?.errorText));
  page.on('pageerror',e=>{console.log('ERROR',e.message);errors.push(e.message)});
  page.on('console',m=>{if(m.type()==='error' && /THREE|WebGL|shader/i.test(m.text()))errors.push(m.text())});
  await page.goto(host,{waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>document.querySelector('#loading').classList.contains('hidden'));
  await page.evaluate(()=>import('./js/main.js').then(()=>true));
  await page.route('**/preview.html',route=>route.fulfill({
    contentType:'text/html',body:'<!doctype html>'+imports+'<body style="margin:0"><canvas id="gl"></canvas></body>'}));
  for(const zone of ['acampamento','centro','suburbio','porto','militar']){
    await page.goto(host+'preview.html');
    const report=await page.evaluate(async zone=>{
      const T=await import("three");
      const renderer=new T.WebGLRenderer({canvas:document.getElementById('gl'),antialias:true,preserveDrawingBuffer:true});
      renderer.setSize(840,510);
      const camera=new T.PerspectiveCamera(46,840/510,.1,240);
      if(zone==='acampamento'){
        const {buildCampScene}=await import('./js/camp.js');
        const camp=buildCampScene();
        camp.update(.12);camera.position.set(-1.6,1.75,6.65);camera.lookAt(.25,1.13,-.2);
        renderer.render(camp.scene,camera);
        return {zone,error:renderer.getContext().getError()};
      }
      const {MAPS}=await import('./js/data.js');
      const {expedition}=await import('./js/expedition.js');
      const {createWorld}=await import('./js/world.js');
      const {createWorld:reference}=await import('./js/baselineWorld.js');
      const map=MAPS.find(m=>m.id===zone);
      const summary=w=>JSON.stringify([w.colliders,w.types,w.containers.map(c=>[c.type,c.x,c.z]),Array.from(w.blocked)]);
      const counts=[];
      for(const sim of [true,false]){
        const def=expedition(map,sim),seed=sim?1957:7249;
        const before=reference(new T.Scene(),def,seed);
        const layout=summary(before);
        before.dispose();
        const scene=new T.Scene();
        const w=createWorld(scene,def,seed);
        if(summary(w)!==layout)throw Error("Divergência no mapa "+zone+" "+sim);
        const radar=w.group.getObjectByName("Radar da zona segura");
        const first=radar.rotation.y;
        w.update(.3,w.safe);
        if(radar.rotation.y===first)throw Error("Radar parado");
        const wreck=w.group.getObjectByName("sucata");
        counts.push([w.N,w.containers.length,wreck.instanceMatrix.count]);
        if(sim){w.dispose();continue}
        const {x,z}=w.safe;
        scene.background=new T.Color(0x969287);
        scene.fog=new T.FogExp2(0xa79c86,.036);
        scene.add(new T.HemisphereLight(0xfff8df,0x9db0ce,1.76));
        const sun=new T.DirectionalLight(0xffdb9a,2.69);
        sun.position.set(-6,12,7);scene.add(sun);
        let target=new T.Vector3(x,1,z);
        if(zone==='centro'||zone==='suburbio'){
          const prop=zone==='centro'?wreck:w.group.getObjectByName('bomba')||wreck;
          const matrix=new T.Matrix4();prop.getMatrixAt(0,matrix);
          target.setFromMatrixPosition(matrix);target.y=.58;
          camera.position.copy(target).add(new T.Vector3(3.55,3.36,4.28));
        } else if(zone==='militar'){
          target.copy(radar.position);target.y+=.28;
          camera.position.copy(target).add(new T.Vector3(3.25,2.51,5.67));
        } else camera.position.set(x+5,14,z+13);
        camera.lookAt(target);
        camera.updateMatrixWorld();
        w.update(.2,target);w.daylight(2,1);w.updateOcclusion(camera,target,.02,true);
        const {buildHumanoid,zombieAppearance}=await import('./js/character.js');
        const {respirator}=await import('./js/salvage.js');
        const rig=buildHumanoid(zombieAppearance('blindado',1),{zombie:true});
        respirator(rig);
        if(!rig.head.getObjectByName('Respirador'))throw Error('Máscara ausente');
        if(zone==='centro'){
          rig.root.position.set(target.x+1.55,0,target.z+.3);
          rig.root.rotation.y=.44;scene.add(rig.root);
        }
        renderer.render(scene,camera);
      }
      return {zone,counts,error:renderer.getContext().getError()};
    },zone);
    console.log("STAGE",JSON.stringify(report));
    assert.equal(report.error,0);
    const jpg=await page.screenshot({path:zone+'.jpg',type:'jpeg',quality:85});
    if(['centro','acampamento','militar'].includes(zone)){
      const b=jpg.toString('base64');
      for(let i=0;i<b.length;i+=4096)console.log('VIEW',zone,i,b.slice(i,i+4096));
    }
  }
  assert.deepEqual(errors,[]);
}finally{await browser.close()}
