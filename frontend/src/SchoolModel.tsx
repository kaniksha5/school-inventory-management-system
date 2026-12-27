import {useEffect,useRef,useState} from 'react';
import fallbackImage from './assets/school-building-3d.png';

type Vec=[number,number,number];
const subtract=(a:Vec,b:Vec):Vec=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
const cross=(a:Vec,b:Vec):Vec=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const normal=(v:Vec):Vec=>{const l=Math.hypot(...v)||1;return [v[0]/l,v[1]/l,v[2]/l]};
const rgb=(hex:string):Vec=>[0,2,4].map(i=>parseInt(hex.slice(i,i+2),16)/255) as Vec;

// Interleaved positions, normals and colours for a small, original school model.
function schoolGeometry(){
 const data:number[]=[];
 function triangle(a:Vec,b:Vec,c:Vec,na:Vec,nb:Vec,nc:Vec,colour:Vec){
  for(const [p,n] of [[a,na],[b,nb],[c,nc]])data.push(...p,...n,...colour);
 }
 function box(center:Vec,size:Vec,r:number,hex:string){
  const h=size.map(v=>v/2) as Vec, tint=rgb(hex);
  r=Math.min(r,...h.map(v=>v*.95));
  const samples=(v:number)=>[-v,-v+r*.3,-v+r*.65,-v+r,0,v-r,v-r*.65,v-r*.3,v];
  for(let axis=0;axis<3;axis++)for(const sign of [-1,1]){
   const [a,b]=[0,1,2].filter(i=>i!==axis), us=samples(h[a]),vs=samples(h[b]);
   function point(u:number,v:number):[Vec,Vec]{
    const p:Vec=[0,0,0];p[axis]=sign*h[axis];p[a]=u;p[b]=v;
    const inner=p.map((n,i)=>Math.max(-h[i]+r,Math.min(h[i]-r,n))) as Vec;
    const n=normal(subtract(p,inner));
    return [inner.map((q,i)=>q+n[i]*r+center[i]) as Vec,n];
   }
   for(let i=0;i<us.length-1;i++)for(let j=0;j<vs.length-1;j++){
    const [p,n]=point(us[i],vs[j]),[q,m]=point(us[i+1],vs[j]);
    const [s,t]=point(us[i],vs[j+1]),[v,k]=point(us[i+1],vs[j+1]);
    triangle(p,q,s,n,m,t,tint);triangle(s,q,v,t,m,k,tint);
   }
  }
 }
 function disc(x:number,y:number,z:number,r:number,hex:string){
  const n:Vec=[0,0,1], tint=rgb(hex);
  for(let i=0;i<48;i++){
   const a=i*Math.PI/24,b=(i+1)*Math.PI/24;
   triangle([x,y,z],[x+r*Math.cos(a),y+r*Math.sin(a),z],[x+r*Math.cos(b),y+r*Math.sin(b),z],n,n,n,tint);
  }
 }
 function face(points:Vec[],hex:string){
  const n=normal(cross(subtract(points[1],points[0]),subtract(points[2],points[0]))), tint=rgb(hex);
  for(let i=1;i<points.length-1;i++)triangle(points[0],points[i],points[i+1],n,n,n,tint);
 }
 function roof(x:number,w:number,d:number,y:number,rise:number){
  const l=x-w/2,r=x+w/2,f=d/2,b=-d/2;
  face([[l,y,f],[r,y,f],[x,y+rise,f]],'efd0a0');
  face([[r,y,b],[l,y,b],[x,y+rise,b]],'efd0a0');
  face([[l,y,b],[l,y,f],[x,y+rise,f],[x,y+rise,b]],'d77b71');
  face([[r,y,f],[r,y,b],[x,y+rise,b],[x,y+rise,f]],'c76a66');
  box([x,y+rise,0],[.065,.065,d+.03],.025,'e89580');
 }
 box([0,.08,0],[4.65,.16,2.65],.075,'75579e');
 box([0,.20,0],[4.42,.12,2.43],.05,'c9b9df');
 for(const x of [-1.36,1.36]){
  box([x,.94,0],[1.55,1.38,1.70],.07,'e8bd86');
  box([x,1.60,0],[1.68,.12,1.84],.05,'e7d1ae');
  roof(x,1.72,1.91,1.66,.40);
  for(const wx of [x-.36,x+.36]){
   box([wx,1.02,.87],[.49,.69,.09],.04,'f6dfbb');
   box([wx,1.02,.925],[.36,.55,.035],.015,'478995');
   box([wx,1.02,.95],[.37,.035,.025],.01,'e5c89d');
   box([wx,1.02,.95],[.025,.55,.025],.01,'e5c89d');
  }
 }
 for(const z of [-.39,.39]){
  box([2.15,1.02,z],[.08,.66,.48],.035,'f6dfbb');
  box([2.197,1.02,z],[.025,.52,.35],.01,'478995');
 }
 box([0,1.19,0],[1.40,1.90,1.95],.07,'efd2a1');
 box([0,2.10,0],[1.56,.11,2.06],.04,'f5dfbd');
 roof(0,1.68,2.13,2.15,.56);
 box([0,.73,1.00],[.65,1,.10],.05,'b28a67');
 box([0,.70,1.06],[.49,.87,.055],.025,'745396');
 box([0,.70,1.10],[.025,.82,.025],.01,'bfa4d7');
 for(const x of [-.10,.10])disc(x,.66,1.12,.035,'efc16f');
 box([0,.30,1.13],[.93,.12,.40],.05,'d4b9a0');
 disc(0,1.73,1.01,.26,'a87855');disc(0,1.73,1.02,.22,'fff0d7');
 box([0,1.80,1.035],[.025,.17,.02],.008,'57416d');
 box([.06,1.71,1.035],[.13,.025,.02],.008,'57416d');
 disc(0,1.73,1.05,.035,'d69a52');
 return new Float32Array(data);
}

const vertexSource=`
attribute vec3 a_position; attribute vec3 a_normal; attribute vec3 a_colour;
uniform vec2 u_angles; uniform float u_aspect;
varying vec3 v_normal; varying vec3 v_colour;
vec3 rotateModel(vec3 p){
 float cy=cos(u_angles.x), sy=sin(u_angles.x), cx=cos(u_angles.y), sx=sin(u_angles.y);
 p=vec3(cy*p.x+sy*p.z,p.y,-sy*p.x+cy*p.z);
 return vec3(p.x,cx*p.y-sx*p.z,sx*p.y+cx*p.z);
}
void main(){
 vec3 p=rotateModel(a_position-vec3(0.,1.32,0.));
 float scale=min(u_aspect*1.72/5.6,1.72/4.1);
 gl_Position=vec4(p.x*scale/u_aspect,p.y*scale,-p.z*.19,1.);
 v_normal=rotateModel(a_normal);v_colour=a_colour;
}`;
const fragmentSource=`
precision mediump float;
varying vec3 v_normal; varying vec3 v_colour;
void main(){
 vec3 n=normalize(v_normal), l=normalize(vec3(-.45,.8,1.));
 float diffuse=max(dot(n,l),0.);float fill=max(dot(n,normalize(vec3(1.,.3,.4))),0.);
 float shine=pow(max(dot(n,normalize(l+vec3(0.,0.,1.))),0.),28.);
 gl_FragColor=vec4(v_colour*(.57+.40*diffuse+.10*fill)+.12*shine,1.);
}`;

export default function SchoolModel(){
 const canvas=useRef<HTMLCanvasElement>(null);
 const angles=useRef({yaw:-.48,pitch:.37});
 const drag=useRef<{x:number;y:number}|null>(null);
 const [fallback,setFallback]=useState(false);
 useEffect(()=>{
  const el=canvas.current;
  if(!el)return;
  const gl=el.getContext('webgl',{alpha:true,antialias:true});
  if(!gl){setFallback(true);return}
  const shaders:WebGLShader[]=[];
  function compile(type:number,source:string){
   const shader=gl!.createShader(type);
   if(!shader)throw new Error('Shader unavailable');
   shaders.push(shader);gl!.shaderSource(shader,source);gl!.compileShader(shader);
   if(!gl!.getShaderParameter(shader,gl!.COMPILE_STATUS))throw new Error('Shader compilation failed');
   return shader;
  }
  let program:WebGLProgram|null=null,buffer:WebGLBuffer|null=null,frame=0;
  try{
   program=gl.createProgram();if(!program)throw new Error('Program unavailable');
   gl.attachShader(program,compile(gl.VERTEX_SHADER,vertexSource));
   gl.attachShader(program,compile(gl.FRAGMENT_SHADER,fragmentSource));
   gl.linkProgram(program);
   if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw new Error('Program linking failed');
   gl.useProgram(program);
   const vertices=schoolGeometry();buffer=gl.createBuffer();
   gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.bufferData(gl.ARRAY_BUFFER,vertices,gl.STATIC_DRAW);
   ['a_position','a_normal','a_colour'].forEach((name,i)=>{
    const loc=gl.getAttribLocation(program!,name);gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,3,gl.FLOAT,false,36,i*12);
   });
   const angleLoc=gl.getUniformLocation(program,'u_angles'),aspectLoc=gl.getUniformLocation(program,'u_aspect');
   const reduced=window.matchMedia('(prefers-reduced-motion: reduce)');
   gl.enable(gl.DEPTH_TEST);gl.clearColor(0,0,0,0);
   function render(time:number){
    const ratio=Math.min(window.devicePixelRatio||1,2);
    const width=Math.max(1,Math.round(el!.clientWidth*ratio)),height=Math.max(1,Math.round(el!.clientHeight*ratio));
    if(el!.width!==width||el!.height!==height){el!.width=width;el!.height=height;gl!.viewport(0,0,width,height)}
    gl!.clear(gl!.COLOR_BUFFER_BIT|gl!.DEPTH_BUFFER_BIT);
    gl!.uniform2f(angleLoc,angles.current.yaw+(reduced.matches||drag.current?0:Math.sin(time/2500)*.045),angles.current.pitch);
    gl!.uniform1f(aspectLoc,width/height);gl!.drawArrays(gl!.TRIANGLES,0,vertices.length/9);
    frame=requestAnimationFrame(render);
   }
   frame=requestAnimationFrame(render);
  }catch{
   if(buffer)gl.deleteBuffer(buffer);if(program)gl.deleteProgram(program);shaders.forEach(s=>gl.deleteShader(s));
   setFallback(true);return;
  }
  return ()=>{cancelAnimationFrame(frame);if(buffer)gl.deleteBuffer(buffer);if(program)gl.deleteProgram(program);shaders.forEach(s=>gl.deleteShader(s))};
 },[]);
 if(fallback)return <img className="login-hero-image" src={fallbackImage} alt="Miniature school building" width="800" height="560"/>;
 return <>
  <canvas ref={canvas} className="school-model-canvas" tabIndex={0} role="img" aria-label="Interactive 3D school building. Drag or use arrow keys to rotate."
   onPointerDown={e=>{drag.current={x:e.clientX,y:e.clientY};e.currentTarget.setPointerCapture(e.pointerId)}}
   onPointerMove={e=>{if(!drag.current)return;angles.current.yaw+=(e.clientX-drag.current.x)*.009;angles.current.pitch=Math.max(.12,Math.min(.85,angles.current.pitch+(e.clientY-drag.current.y)*.006));drag.current={x:e.clientX,y:e.clientY}}}
   onPointerUp={()=>{drag.current=null}} onPointerCancel={()=>{drag.current=null}} onLostPointerCapture={()=>{drag.current=null}}
   onKeyDown={e=>{if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key))return;e.preventDefault();
    if(e.key==='ArrowLeft')angles.current.yaw-=.12;if(e.key==='ArrowRight')angles.current.yaw+=.12;
    if(e.key==='ArrowUp')angles.current.pitch=Math.min(.85,angles.current.pitch+.08);
    if(e.key==='ArrowDown')angles.current.pitch=Math.max(.12,angles.current.pitch-.08);
   }}/>
  <span className="school-model-hint">Drag to rotate</span>
 </>;
}
