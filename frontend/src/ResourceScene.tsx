import {useEffect,useRef,useState} from 'react';

type V=[number,number,number];
type Mesh={positions:number[];normals:number[];indices:number[]};
type Geometry='box'|'sphere'|'ring';
type Object3D={shape:Geometry;position:V;size:V;rotation:V;colour:V;glass?:boolean;motion?:number;pick?:number};
const colour=(hex:string):V=>[0,2,4].map(i=>parseInt(hex.slice(i,i+2),16)/255) as V;
function normal(v:V):V{const n=Math.hypot(...v)||1;return v.map(x=>x/n) as V}
function rotate(v:V,r:V):V{
 const [a,b,c]=r;let [x,y,z]=v;
 [y,z]=[y*Math.cos(a)-z*Math.sin(a),y*Math.sin(a)+z*Math.cos(a)];
 [x,z]=[x*Math.cos(b)+z*Math.sin(b),-x*Math.sin(b)+z*Math.cos(b)];
 return [x*Math.cos(c)-y*Math.sin(c),x*Math.sin(c)+y*Math.cos(c),z];
}
function geometry(kind:Geometry):Mesh{
 const m:Mesh={positions:[],normals:[],indices:[]};
 const vertex=(p:V,n:V)=>{m.positions.push(...p);m.normals.push(...n)};
 const grid=(base:number,rows:number,cols:number)=>{
  for(let i=0;i<rows;i++)for(let j=0;j<cols;j++){
   const a=base+i*(cols+1)+j,b=a+cols+1;m.indices.push(a,b,a+1,a+1,b,b+1);
  }
 };
 if(kind==='box'){
  const samples=[-.5,-.48,-.44,-.39,0,.39,.44,.48,.5],radius=.11;
  for(let axis=0;axis<3;axis++)for(const sign of [-1,1]){
   const [a,b]=[0,1,2].filter(n=>n!==axis),base=m.positions.length/3;
   for(const u of samples)for(const v of samples){
    const p:V=[0,0,0];p[axis]=sign*.5;p[a]=u;p[b]=v;
    const inner=p.map(x=>Math.max(-.5+radius,Math.min(.5-radius,x))) as V;
    const n=normal(p.map((x,i)=>x-inner[i]) as V);
    vertex(inner.map((x,i)=>x+n[i]*radius) as V,n);
   }
   grid(base,8,8);
  }
 }else{
  const rows=kind==='sphere'?20:48,cols=kind==='sphere'?28:12;
  for(let i=0;i<=rows;i++)for(let j=0;j<=cols;j++){
   const a=i/rows*(kind==='sphere'?Math.PI:Math.PI*2),b=j/cols*Math.PI*2;
   if(kind==='sphere'){
    const n:V=[Math.sin(a)*Math.cos(b),Math.cos(a),Math.sin(a)*Math.sin(b)];
    vertex(n.map(x=>x*.5) as V,n);
   }else{
    const n:V=[Math.cos(a)*Math.cos(b),Math.sin(b),Math.sin(a)*Math.cos(b)];
    vertex([(.5+.025*Math.cos(b))*Math.cos(a),.025*Math.sin(b),(.5+.025*Math.cos(b))*Math.sin(a)],n);
   }
  }
  grid(0,rows,cols);
 }
 return m;
}
function objects():Object3D[]{
 const list:Object3D[]=[];
 const add=(shape:Geometry,position:V,size:V,hex:string,rotation:V=[0,0,0],extra:Partial<Object3D>={})=>{
  list.push({shape,position,size,colour:colour(hex),rotation,...extra});
 };
 // Open warehouse with a plinth, steel frame, roof and stocked shelving.
 add('box',[0,-1.05,0],[3.05,.20,2.05],'7895c3');
 add('box',[0,-.92,0],[2.82,.08,1.85],'9cbae7');
 add('box',[0,-1.18,0],[2.75,.035,1.80],'b4ccef');
 add('box',[0,.87,0],[2.95,.16,1.98],'829bc8');
 add('box',[0,.97,0],[2.80,.07,1.84],'b2cef3');
 add('box',[0,.82,1.005],[2.70,.035,.035],'d0e0fa');
 for(const x of [-1.27,1.27])for(const z of [-.78,.78]){
  add('box',[x,0,z],[.12,1.8,.12],'93aed8');
  add('box',[x,-.82,z],[.21,.13,.21],'c0d5f2');
 }
 for(const x of [-.64,.64]){
  for(const y of [-.67,-.05,.57]){
   add('box',[x,y,0],[1.16,.10,1.50],'819bc7');
   if(y<.5)for(const z of [-.39,.34]){
    const tint=y<-.5?'c5a9df':'b4b5e9';
    add('box',[x,y+.065,z],[.86,.035,.62],'7189ae');
    add('box',[x,y+.27,z],[.80,.44,.57],tint);
    add('box',[x,y+.27,z+.291],[.23,.10,.018],'e9e5f7');
   }
  }
 }
 add('box',[0,0,-.86],[2.44,1.65,.04],'a9c2e6',[0,0,0],{glass:true});
 // Satellite objects have independent motion and hover targets.
 add('box',[-2.0,.65,.25],[.52,.52,.52],'a3c0ed',[.2,.3,.1],{motion:1,pick:1});
 add('sphere',[1.95,.42,.25],[.56,.56,.56],'b9b2e8',[0,0,0],{motion:2,pick:2,glass:true});
 add('ring',[0,-1.28,0],[3.7,3.7,3.7],'a5bce6',[0,0,0],{motion:3});
 add('ring',[1.75,-.63,.15],[.78,.78,.78],'b9a5e8',[.8,0,.4],{motion:4,pick:4});
 add('box',[-1.7,-.65,.75],[.30,.30,.30],'bdaae7',[0,.4,.3],{motion:5,pick:5,glass:true});
 for(let i=0;i<32;i++){
  const a=i*2.39996,r=1.8+(i%5)*.14,s=.018+(i%3)*.009;
  add('sphere',[Math.cos(a)*r,Math.sin(a)*1.45,(i%7-3)*.22],[s,s,s],i%2?'9ab8e7':'bcafe8',[0,0,0],{motion:10+i});
 }
 return list;
}
const vertex=`
attribute vec3 position; attribute vec3 normal;
uniform vec3 u_pos,u_size,u_rot,u_scene; uniform float u_aspect; uniform mediump float u_time;
varying mediump vec3 n; varying mediump vec3 p;
vec3 rot(vec3 v,vec3 r){
 vec3 c=cos(r),s=sin(r);
 v=vec3(v.x,c.x*v.y-s.x*v.z,s.x*v.y+c.x*v.z);
 v=vec3(c.y*v.x+s.y*v.z,v.y,-s.y*v.x+c.y*v.z);
 return vec3(c.z*v.x-s.z*v.y,s.z*v.x+c.z*v.y,v.z);
}
void main(){
 p=rot(rot(position*u_size,u_rot)+u_pos,u_scene);
 n=normalize(rot(rot(normal/u_size,u_rot),u_scene));
 p.y+=sin(u_time*.8)*.035;
 float scale=min(.42,u_aspect*.43);
 gl_Position=vec4(p.x*scale/u_aspect,p.y*scale,-p.z*.16,1.);
}`;
const fragment=`
precision mediump float;
uniform vec3 u_color; uniform float u_glass; uniform mediump float u_time;
varying mediump vec3 n; varying mediump vec3 p;
void main(){
 vec3 N=normalize(n),L=normalize(vec3(-.6,.9,1.)),V=vec3(0.,0.,1.);
 float d=max(dot(N,L),0.), fill=max(dot(N,normalize(vec3(.8,.2,.5))),0.);
 vec3 rimLight=normalize(vec3(1.,.3+sin(u_time*.45)*.12,-.35));
 float spec=pow(max(dot(N,normalize(L+V)),0.),32.);
 float blue=max(dot(N,rimLight),0.);
 float rim=pow(1.-abs(dot(N,V)),3.);
 vec3 col=u_color*(.66+.36*d+.12*fill)+vec3(.93,.95,1.)*spec*.24;
 col+=vec3(.035,.05,.09)*blue+vec3(.035,.025,.07)*rim;
 col+=u_glass*rim*vec3(.14,.19,.28);
 gl_FragColor=vec4(col,mix(1.,.32+rim*.35,u_glass));
}`;

export default function ResourceScene(){
 const canvas=useRef<HTMLCanvasElement>(null);
 const [unavailable,setUnavailable]=useState(false);
 useEffect(()=>{
  const el=canvas.current;if(!el)return;
  const gl=el.getContext('webgl',{alpha:true,antialias:true});
  if(!gl){setUnavailable(true);return}
  const shaders:WebGLShader[]=[],buffers:WebGLBuffer[]=[];
  let program:WebGLProgram|null=null,frame=0,disposed=false;
  function compile(type:number,source:string){
   const s=gl!.createShader(type);if(!s)throw Error('Shader unavailable');
   shaders.push(s);gl!.shaderSource(s,source);gl!.compileShader(s);
   if(!gl!.getShaderParameter(s,gl!.COMPILE_STATUS))throw Error('Shader failed');
   return s;
  }
  const cleanup=()=>{cancelAnimationFrame(frame);buffers.forEach(b=>gl.deleteBuffer(b));if(program)gl.deleteProgram(program);shaders.forEach(s=>gl.deleteShader(s))};
  try{
   program=gl.createProgram();if(!program)throw Error('Program unavailable');
   gl.attachShader(program,compile(gl.VERTEX_SHADER,vertex));gl.attachShader(program,compile(gl.FRAGMENT_SHADER,fragment));
   gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error('Link failed');
   gl.useProgram(program);
   const meshes={} as Record<Geometry,{position:WebGLBuffer;normal:WebGLBuffer;index:WebGLBuffer;count:number}>;
   for(const kind of ['box','sphere','ring'] as const){
    const mesh=geometry(kind);
    function buffer(target:number,data:Float32Array|Uint16Array){
     const b=gl!.createBuffer();if(!b)throw Error('Buffer unavailable');
     buffers.push(b);gl!.bindBuffer(target,b);gl!.bufferData(target,data,gl!.STATIC_DRAW);return b;
    }
    meshes[kind]={position:buffer(gl.ARRAY_BUFFER,new Float32Array(mesh.positions)),
     normal:buffer(gl.ARRAY_BUFFER,new Float32Array(mesh.normals)),
     index:buffer(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(mesh.indices)),count:mesh.indices.length};
   }
   const pos=gl.getAttribLocation(program,'position'),norm=gl.getAttribLocation(program,'normal');
   const uniforms=Object.fromEntries(['u_pos','u_size','u_rot','u_scene','u_aspect','u_color','u_glass','u_time'].map(k=>[k,gl.getUniformLocation(program!,k)]));
   const scene=objects(),target={x:0,y:0,scroll:0,hover:-1},current={x:0,y:0,scroll:0};
   const reduced=window.matchMedia('(prefers-reduced-motion: reduce)');
   let visible=true,aspect=1;
   const resize=()=>{
    const dpr=Math.min(window.devicePixelRatio||1,1.75);
    el.width=Math.max(1,Math.round(el.clientWidth*dpr));el.height=Math.max(1,Math.round(el.clientHeight*dpr));
    aspect=el.width/el.height;gl.viewport(0,0,el.width,el.height);if(reduced.matches)draw(0);
   };
   const move=(e:PointerEvent)=>{
    if(reduced.matches||e.pointerType!=='mouse')return;
    const r=el.getBoundingClientRect();target.x=(e.clientX-r.left)/r.width*2-1;target.y=(e.clientY-r.top)/r.height*2-1;
    let best=.23;target.hover=-1;
    scene.forEach(o=>{
     if(!o.pick)return;
     const p=rotate(o.position,[-.16+current.y*.14,-.35+current.x*.22,0]);
     const scale=Math.min(.42,aspect*.43);
     const distance=Math.hypot(p[0]*scale/aspect-target.x,-p[1]*scale-target.y);
     if(distance<best){best=distance;target.hover=o.pick!}
    });
    el.style.cursor=target.hover>0?'pointer':'default';
   };
   const leave=()=>{target.x=0;target.y=0;target.hover=-1};
   const scroll=()=>{target.scroll=Math.min(1,window.scrollY/600)};
   function draw(time:number){
    if(disposed)return;
    for(const key of ['x','y','scroll'] as const)current[key]+=(target[key]-current[key])*.065;
    const t=reduced.matches?0:time/1000;
    const sceneRot:V=[-.16+current.y*.14+current.scroll*.10,-.35+current.x*.22+current.scroll*.18,0];
    gl!.clearColor(0,0,0,0);gl!.clear(gl!.COLOR_BUFFER_BIT|gl!.DEPTH_BUFFER_BIT);
    gl!.enable(gl!.DEPTH_TEST);gl!.enable(gl!.BLEND);gl!.blendFunc(gl!.SRC_ALPHA,gl!.ONE_MINUS_SRC_ALPHA);
    gl!.uniform3fv(uniforms.u_scene,sceneRot);gl!.uniform1f(uniforms.u_aspect,aspect);
    gl!.uniform1f(uniforms.u_time,t);
    gl!.enableVertexAttribArray(pos);gl!.enableVertexAttribArray(norm);
    for(const glass of [false,true]){
     gl!.depthMask(!glass);
     for(const o of scene){
      if(!!o.glass!==glass)continue;
      const m=meshes[o.shape],id=o.motion||0,p=[...o.position] as V,r=[...o.rotation] as V;
      const size=[...o.size] as V;
      if(id){
       p[1]+=Math.sin(t*(.65+(id%4)*.13)+id)*.09;
       if(o.pick){r[0]+=t*.22;r[1]+=t*.31;r[2]+=t*.12}
       if(id===3||id===4)r[1]+=Math.sin(t*.45)*.2;
      }
      if(o.pick&&o.pick===target.hover)for(let i=0;i<3;i++)size[i]*=1.18;
      gl!.bindBuffer(gl!.ARRAY_BUFFER,m.position);gl!.vertexAttribPointer(pos,3,gl!.FLOAT,false,0,0);
      gl!.bindBuffer(gl!.ARRAY_BUFFER,m.normal);gl!.vertexAttribPointer(norm,3,gl!.FLOAT,false,0,0);
      gl!.bindBuffer(gl!.ELEMENT_ARRAY_BUFFER,m.index);
      gl!.uniform3fv(uniforms.u_pos,p);gl!.uniform3fv(uniforms.u_size,size);gl!.uniform3fv(uniforms.u_rot,r);
      gl!.uniform3fv(uniforms.u_color,o.colour);gl!.uniform1f(uniforms.u_glass,glass?1:0);
      gl!.drawElements(gl!.TRIANGLES,m.count,gl!.UNSIGNED_SHORT,0);
     }
    }
    gl!.depthMask(true);
   }
   function tick(time:number){if(visible&&!document.hidden)draw(time);if(!disposed&&!reduced.matches)frame=requestAnimationFrame(tick)}
   const observer=new IntersectionObserver(entries=>{visible=entries[0].isIntersecting});
   observer.observe(el);const ro=new ResizeObserver(resize);ro.observe(el);
   el.addEventListener('pointermove',move);el.addEventListener('pointerleave',leave);window.addEventListener('scroll',scroll,{passive:true});
   const motion=()=>{cancelAnimationFrame(frame);target.x=target.y=target.scroll=0;current.x=current.y=current.scroll=0;frame=requestAnimationFrame(tick)};
   reduced.addEventListener('change',motion);resize();frame=requestAnimationFrame(tick);
   return ()=>{disposed=true;observer.disconnect();ro.disconnect();el.removeEventListener('pointermove',move);
    el.removeEventListener('pointerleave',leave);window.removeEventListener('scroll',scroll);reduced.removeEventListener('change',motion);cleanup()};
  }catch{cleanup();setUnavailable(true)}
 },[]);
 return <div className="resource-webgl">
  {unavailable?<div className="webgl-fallback" role="status">3D preview unavailable on this device</div>:
   <canvas ref={canvas} aria-label="Animated 3D inventory warehouse with floating geometric objects" role="img"/>}
 </div>;
}
