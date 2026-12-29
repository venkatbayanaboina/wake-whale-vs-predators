import * as THREE from "three";

/** Shared by every material, so one write per frame moves the whole sea. */
export const sea = {
  uTime: { value: 0 },
  uNow: { value: 0 },    // where the present is, in scene units
  uSpan: { value: 18 },  // how much of the past stays visible
  uDot: { value: 900 },  // point size scale, set from the canvas height
};
export const FOG = new THREE.Color("#0a4c5a");

const caustic = /* glsl */ `
float caustic(vec2 p, float t){
  vec2 q = p;
  for(int i=0;i<3;i++){ q += vec2(sin(q.y*1.7+t*.7), cos(q.x*1.5-t*.6))*.55; }
  float v = max(0.,.5+.5*sin(q.x*2.3)*sin(q.y*2.1));
  return pow(v,6.);
}
`;
const past = /* glsl */ `
uniform float uNow, uSpan;
float past(float x){ return step(x,uNow)*smoothstep(uNow-uSpan, uNow-uSpan*.5, x); }
`;

const make = (options: THREE.ShaderMaterialParameters) => new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, ...options, uniforms: { ...options.uniforms, ...sea },
});

export const backdrop = () => make({
  transparent: false, depthTest: false,
  uniforms: { a: { value: new THREE.Color("#3fb0b8") }, b: { value: new THREE.Color("#0d6573") }, c: { value: new THREE.Color("#04303c") } },
  vertexShader: `varying vec2 vP; void main(){ vP = position.xy; gl_Position = vec4(position.xy,1.,1.); }`,
  fragmentShader: `uniform vec3 a,b,c; uniform float uTime; varying vec2 vP;
    void main(){ float y=vP.y*.5+.5; vec3 k=mix(c,b,smoothstep(0.,.62,y)); k=mix(k,a,smoothstep(.5,1.25,y+.16*sin(vP.x*1.3+.4)));
    float sun=1.-smoothstep(0.,1.25,distance(vP,vec2(.5,1.25))); k+=vec3(.2,.34,.31)*sun*sun;
    gl_FragColor=vec4(k,1.);
    #include <colorspace_fragment>
    }`,
});

export const rays = () => make({
  blending: THREE.AdditiveBlending, uniforms: { uSeed: { value: 0 } },
  vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
  fragmentShader: `uniform float uTime,uSeed; varying vec2 vUv;
    void main(){ float e=smoothstep(0.,.5,vUv.x)*(1.-smoothstep(.5,1.,vUv.x));
    float f=.6+.4*sin(vUv.x*9.+uSeed*5.+uTime*.35)*sin(vUv.x*5.-uTime*.22);
    gl_FragColor=vec4(vec3(.5,.92,.86)*e*f*pow(max(vUv.y,0.),1.6)*(.8+.2*sin(uTime*.4+uSeed*3.)),.16); }`,
});

export const seabed = () => make({
  transparent: false, depthWrite: true,
  uniforms: { fogColor: { value: FOG } },
  vertexShader: `uniform float uNow; varying vec3 vP; varying float vH; varying float vD;
    void main(){ vec3 p=position; vec2 q=vec2(p.x+uNow*.8,p.y);
    vH=sin(q.x*.33)*cos(q.y*.42+q.x*.1)*.9+sin(q.x*.95+q.y*.6)*.28+sin(q.y*1.7+q.x*.5)*.1; p.z+=vH;
    vP=vec3(q,p.z); vec4 m=modelViewMatrix*vec4(p,1.); vD=-m.z; gl_Position=projectionMatrix*m; }`,
  fragmentShader: `uniform vec3 fogColor; uniform float uTime; varying vec3 vP; varying float vH; varying float vD; ${caustic}
    void main(){ vec3 k=mix(vec3(.004,.05,.065),vec3(.03,.2,.21),smoothstep(-1.,1.2,vH));
    k+=vec3(.1,.3,.27)*caustic(vP.xy*.9,uTime)*.6; k=mix(k,fogColor,smoothstep(13.,32.,vD));
    gl_FragColor=vec4(k,1.);
    #include <colorspace_fragment>
    }`,
});

/** The gap between the price and where it would have been. */
export const wake = () => make({
  side: THREE.DoubleSide,
  vertexShader: `attribute float aV; uniform float uTime; varying float vX,vV;
    void main(){ vX=position.x; vV=aV; vec3 p=position; float mid=sin(aV*3.14159);
    p.z+=mid*(.42*sin(p.x*.8+uTime*.6)+.16*sin(p.x*2.1-uTime*.9)); gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.); }`,
  fragmentShader: `uniform float uTime; varying float vX,vV; ${past}
    void main(){ float f=past(vX); if(f<.003) discard;
    float flow=.5+.5*sin(vX*3.2-uTime*1.3+sin(vV*7.+vX*1.3)*1.5);
    float a=(.17+.2*flow*flow+.3*pow(max(vV,0.),5.))*f; gl_FragColor=vec4(mix(vec3(.3,.78,.72),vec3(.85,1.,.96),flow*.6+vV*.4),a);
    #include <colorspace_fragment>
    }`,
});

export const line = (color: string, gain = 1) => make({
  uniforms: { uColor: { value: new THREE.Color(color).multiplyScalar(gain) } },
  vertexShader: `varying float vX; void main(){ vX=position.x; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
  fragmentShader: `uniform vec3 uColor; varying float vX; ${past}
    void main(){ float f=past(vX); if(f<.003) discard; gl_FragColor=vec4(uColor,f);
    #include <colorspace_fragment>
    }`,
});

/** Round dots. `drift` lets waiting orders sway in depth, never in price. */
export const dots = (color: string, alpha: number, drift = 0, gain = 1) => make({
  uniforms: { uColor: { value: new THREE.Color(color).multiplyScalar(gain) }, uAlpha: { value: alpha }, uDrift: { value: drift } },
  vertexShader: `attribute float aSize; uniform float uTime,uDot,uDrift; varying float vF; ${past}
    void main(){ vF=past(position.x); vec3 p=position; p.z+=uDrift*sin(uTime*.7+position.x*9.+position.y*13.);
    vec4 m=modelViewMatrix*vec4(p,1.); gl_Position=projectionMatrix*m; gl_PointSize=vF<.003?0.:aSize*uDot/-m.z; }`,
  fragmentShader: `uniform vec3 uColor; uniform float uAlpha; varying float vF;
    void main(){ float d=length(gl_PointCoord-.5); float a=(1.-smoothstep(.18,.5,d))*uAlpha*vF; if(a<.004) discard;
    gl_FragColor=vec4(uColor,a);
    #include <colorspace_fragment>
    }`,
});

/** Lit skin that swims: whales beat up and down, sharks side to side. */
export function swimmer(axis: "y" | "z", amount: number, rate: number, params: THREE.MeshStandardMaterialParameters) {
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .55, metalness: 0, ...params });
  const phase = { value: Math.random() * 6 };
  m.onBeforeCompile = shader => {
    shader.uniforms.uTime = sea.uTime; shader.uniforms.uPhase = phase;
    shader.vertexShader = "uniform float uTime,uPhase; varying vec3 vW; varying float vUp;\n" + shader.vertexShader.replace("#include <begin_vertex>", `
      vec3 transformed = position; float s = clamp((.55-position.x)/1.55,0.,1.2);
      transformed.${axis} += ${amount.toFixed(3)}*s*s*sin(uTime*${rate.toFixed(2)}+uPhase+position.x*2.4);
      vW = (modelMatrix*vec4(transformed,1.)).xyz; vUp = normalize(mat3(modelMatrix)*normal+vec3(0.,1e-5,0.)).y;`);
    shader.fragmentShader = "uniform float uTime; varying vec3 vW; varying float vUp;\n" + caustic + shader.fragmentShader.replace("#include <opaque_fragment>", `
      outgoingLight += outgoingLight*caustic(vW.xz*1.5+vW.y*.5,uTime*1.3)*smoothstep(.0,.8,vUp)*1.1;
      #include <opaque_fragment>`);
  };
  m.customProgramCacheKey = () => `swim-${axis}-${amount}-${rate}`;
  return m;
}
