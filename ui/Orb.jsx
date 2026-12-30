import React, {useEffect, useRef} from "react";

// Sample a twisted glass tube with a pearlescent studio reflection.
export function Orb({busy}) {
  const canvas=useRef(null);
  useEffect(()=>{
    const ctx=canvas.current.getContext("2d");
    const size=540, mid=size/2;
    const image=ctx.createImageData(size,size);
    const depth=new Float32Array(size*size).fill(-Infinity);
    const {sin,cos,PI,exp,pow}=Math;
    const palette=[[0,22,54,169],[.13,47,102,234],[.27,118,184,255],[.34,210,250,255],[.39,252,255,255],[.42,148,211,253],[.53,58,122,246],[.63,66,65,207],[.7,145,148,255],[.8,230,246,255],[.86,103,191,245],[.94,33,98,217],[1,10,42,133]];
    const colors=Array.from({length:1001},(_,i)=>{
      const t=i/1000;
      const j=Math.max(1,palette.findIndex(p=>p[0]>=t));
      const a=palette[j-1],b=palette[j];
      return a.slice(1).map((c,k)=>c+(b[k+1]-c)*(t-a[0])/(b[0]-a[0]));
    });
    // Trefoil centreline with three lobes and alternating crossings.
    function path(t){
      const r=136+51*cos(3*t);
      return [r*cos(2*t+.42), r*sin(2*t+.42), 88*sin(3*t)];
    }
    for(let i=0;i<5800;i++){
      const t=i*2*PI/5800, [x,y,z]=path(t), [x1,y1,z1]=path(t+.0001);
      const len=Math.hypot(x1-x,y1-y,z1-z);
      const u=(x1-x)/len,v=(y1-y)/len,w=(z1-z)/len, l=Math.hypot(u,v);
      const width=66+6*cos(3*t+.9);
      for(let j=0;j<=360;j++){
        const a=(j/360-.5)*PI, ca=cos(a),sa=sin(a);
        const nx=(-v*sa-u*w*ca)/l, ny=(u*sa-v*w*ca)/l,nz=l*ca;
        const h=z+width*nz;
        const p=Math.round(mid+x+width*nx)+size*Math.round(mid+y+width*ny);
        if(h<depth[p])continue;
        depth[p]=h;
        const f=.49+.28*sa+.14*sin(3*t+.7)+.13*ny+.085*sin(4*a+3*t);
        const color=colors[Math.min(1000,Math.max(0,Math.floor(f*1000)))];
        const shine=.87*exp(-230*pow(a-.78-.38*sin(3*t),2))+
          .76*exp(-330*pow(a+1.12-.15*cos(3*t),2))+
          .67*pow(1-nz,5)+.55*pow(Math.max(0,-.4*nx-.68*ny+.61*nz),16);
        const light=.76+.24*Math.tanh((h+20)/70);
        for(let k=0;k<3;k++){
          const base=color[k]*light+ (k===1?26*cos(3*t):0);
          image.data[p*4+k]=base+(255-base)*Math.min(1,shine);
        }
        image.data[p*4+3]=255;
      }
    }
    ctx.putImageData(image,0,0);
  },[]);
  return <canvas width="540" height="540" ref={canvas} aria-hidden="true" className={"jewel"+(busy?" working":"")}/>;
}
