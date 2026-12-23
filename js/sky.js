import * as THREE from 'three';

// A mesma textura periódica alimenta a cobertura no céu e a luz no chão.
// A geração usa seu próprio estado para preservar a semente do mapa.
let weather;
function cloudMap() {
  if (weather) return weather;
  const size = 256, values = new Float32Array(size*size);
  let seed = 3701;
  const fade = x => x*x*(3-2*x);
  for (let n=4, weight=.46; n<=128; n*=2, weight*=.57) {
    const grid = Float32Array.from({length:n*n}, () => (seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
    const at = (x,y) => grid[(y%n)*n+x%n];
    for (let y=0; y<size; ++y) for (let x=0; x<size; ++x) {
      const u=x*n/size, v=y*n/size, i=Math.floor(u), j=Math.floor(v);
      const a=fade(u-i), b=fade(v-j);
      values[y*size+x]+=weight*((1-b)*((1-a)*at(i,j)+a*at(i+1,j))+b*((1-a)*at(i,j+1)+a*at(i+1,j+1)));
    }
  }
  weather=new THREE.DataTexture(Uint8Array.from(values,v=>Math.min(255,255*v)),size,size,THREE.RedFormat);
  weather.wrapS=weather.wrapT=THREE.RepeatWrapping;
  weather.magFilter=THREE.LinearFilter;
  weather.minFilter=THREE.LinearMipmapLinearFilter;
  weather.generateMipmaps=true;
  weather.needsUpdate=true;
  return weather;
}

// Horizonte, zênite, cobertura, horário fixo no Arcade.
const climates = {
  city:     [0xbba58a,0x344e68,.53,16.4],
  suburb:   [0xcd9b73,0x435d74,.46,17.35],
  port:     [0x99adba,0x2e485e,.68,10],
  military: [0xb0ad95,0x384f5a,.57,7.1],
  camp:     [0x242f44,0x0a1224,.45,22]
};
const skyFragment = `
  uniform vec3 horizon, zenith, bodyDir, solar, cloudTone;
  uniform float day, dusk, density;
  uniform vec2 drift;
  uniform sampler2D weatherMap;
  varying vec3 vRay;
  float randCell(vec2 p) {
    vec3 q=fract(p.xyx*vec3(.1031,.1030,.0973));
    q+=dot(q,q.yzx+33.33);
    return fract((q.x+q.y)*q.z);
  }
  void main() {
    vec3 ray=normalize(vRay);
    float h=max(0.,ray.y);
    float align=clamp(dot(ray,bodyDir),0.,1.);
    float climb=smoothstep(0.,.78,pow(h,.64));
    vec3 sky=mix(horizon,zenith,climb);
    vec2 uv=ray.xz/(h+.105)*vec2(.128,.174)+drift;
    float bands=texture2D(weatherMap,uv).r;
    float detail=texture2D(weatherMap,uv*3.7-drift*1.31).r;
    float field=.73*bands+.27*detail+.24*(density-.5);
    float clouds=smoothstep(.423,.635,field);
    float rim=smoothstep(.42,.515,field)*(1.-smoothstep(.515,.62,field));
    float halo=pow(align,14.)*.23+pow(align,185.)*.5;
    float radius=mix(.034,.023,day);
    vec2 offset=vec2(dot(ray,normalize(cross(bodyDir,vec3(0.,1.,0.)))),ray.y-bodyDir.y);
    float disc=1.-smoothstep(radius-.0015,radius+.0015,distance(ray,bodyDir));
    float lunarTexture=texture2D(weatherMap,offset*6.+.25).r;
    vec2 cell=ray.xz/(1.+h)*155.;
    float star=randCell(floor(cell));
    float stars=step(.984,star)*exp(-dot(fract(cell)-.5,fract(cell)-.5)*62.);
    sky+=stars*(1.-day)*(1.-dusk)*smoothstep(.08,.44,h)*.44;
    sky+=solar*(halo+disc*mix(.4+lunarTexture,3.,day))*smoothstep(.02,.22,bodyDir.y);
    vec3 cloud=mix(vec3(.018,.029,.047),cloudTone,day);
    cloud=mix(cloud,vec3(.24,.132,.109),dusk*.82);
    cloud*=max(.22,.98-2.1*max(0.,field-.46));
    cloud+=solar*rim*(.11+pow(align,5.)*.65);
    sky=mix(sky,cloud,clouds*.94);
    sky+=solar*pow(align,4.)*.26*dusk;
    gl_FragColor=vec4(mix(horizon,sky,smoothstep(0.,.135,h)),1.);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

export function makeSky(scene,theme) {
  const [base,top,density,hour]=climates[theme] || climates.city;
  const horizon=new THREE.Color(base), zenith=new THREE.Color(top);
  const noon=new THREE.Color(0xffeed0);
  const sunset=new THREE.Color(0xe98d60), dawn=new THREE.Color(0xbd8280);
  const cloudTone=new THREE.Color(theme==='port'?0x95a3b0:theme==='military'?0xb9b6a7:0xc6c3bc);
  const drift=new THREE.Vector2(), direction=new THREE.Vector3();
  const uniforms={
    cloudTone:{value:cloudTone},weatherMap:{value:cloudMap()},density:{value:density},drift:{value:drift},
    horizon:{value:scene.fog.color},zenith:{value:new THREE.Color()},solar:{value:new THREE.Color()},
    bodyDir:{value:direction},day:{value:1},dusk:{value:0}
  };
  const material=new THREE.ShaderMaterial({
    uniforms,side:THREE.BackSide,depthWrite:false,
    vertexShader:`varying vec3 vRay;
      void main(){
        vRay=position;
        vec3 dir=mat3(viewMatrix)*position;
        gl_Position=(projectionMatrix*vec4(dir,1.)).xyww;
      }`,
    fragmentShader:skyFragment
  });
  const dome=new THREE.Mesh(new THREE.BoxGeometry(2,2,2),material);
  dome.frustumCulled=false;
  dome.renderOrder=900;
  scene.add(dome);
  return {
    direction,
    update(t,show,h=hour) {
      dome.visible=show;
      const phase=(h-6)*Math.PI/12, elevation=Math.sin(phase);
      const day=THREE.MathUtils.smoothstep(elevation,-.18,.34);
      const dusk=1-THREE.MathUtils.smoothstep(Math.abs(elevation-.015),.01,.34);

      const x=-Math.cos(phase);
      direction.set(x, Math.abs(elevation)*.86+.042, (.35+.51*Math.abs(x))*Math.tanh(elevation*4)).normalize();
      if(theme==='camp') direction.set(-.38,.177,-1).normalize();
      drift.set(t*.0026,t*.00063);
      uniforms.day.value=day;
      uniforms.dusk.value=dusk;
      uniforms.zenith.value.setHex(0x070f20).lerp(zenith,day);
      uniforms.solar.value.setHex(0x859ec9).lerp(noon,day).lerp(sunset,dusk*.82);
      scene.fog.color.setHex(theme==='camp'?base:0x213047).lerp(horizon,day).lerp(h<12?dawn:sunset,dusk*.75);
      scene.fog.color.multiplyScalar(1-dusk*.51);
      scene.background.copy(scene.fog.color);
      return dusk;
    },
    dispose() {scene.remove(dome);material.dispose();dome.geometry.dispose();}
  };
}

// A sombra de nuvem modula a luz direta, sem escurecer o luar nem a lanterna.
export function cloudShade(ground,size) {
  const shift={value:new THREE.Vector2()}, sun={value:0};
  const m=ground.material, prev=m.onBeforeCompile, own=Object.hasOwn(m,'customProgramCacheKey')?m.customProgramCacheKey():'';
  m.onBeforeCompile=(shader,renderer)=>{
    prev.call(m,shader,renderer); // trama do asfalto (scenery.js)
    Object.assign(shader.uniforms,{weatherMap:{value:cloudMap()},cloudShift:shift,sunWeight:sun});
    shader.fragmentShader='uniform sampler2D weatherMap; uniform vec2 cloudShift; uniform float sunWeight;\n'+
      shader.fragmentShader.replace('#include <lights_fragment_end>',`
      #include <lights_fragment_end>
      vec2 skyUV=(vMapUv-.5)*vec2(${size.toFixed(1)},-${size.toFixed(1)})*vec2(.0053,.00725)+cloudShift;
      float cloud=smoothstep(.39,.66,texture2D(weatherMap,skyUV).r);
      reflectedLight.directDiffuse*=1.-cloud*sunWeight*.36;
    `);
  };
  ground.material.customProgramCacheKey=()=> 'ground-clouds-'+size+own;
  return (t,day)=>{shift.value.set(t*.0026,t*.00063);sun.value=day;};
}
