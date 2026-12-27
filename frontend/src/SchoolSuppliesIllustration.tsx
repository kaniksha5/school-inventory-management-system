import {useId} from "react";

export default function SchoolSuppliesIllustration(){
 const id=useId();
 return <svg className="resource-scene" viewBox="0 0 480 270" focusable="false">
      <defs>
       <linearGradient id={id+"-book-top"} x1="0" y1="0" x2="1" y2="1"><stop stopColor="#eadffa"/><stop offset="1" stopColor="#c6a9e5"/></linearGradient>
       <linearGradient id={id+"-book-front"} x1="0" y1="0" x2="1" y2="1"><stop stopColor="#9b75c6"/><stop offset="1" stopColor="#67468f"/></linearGradient>
       <linearGradient id={id+"-book-side"} x1="0" y1="0" x2="1" y2="1"><stop stopColor="#765398"/><stop offset="1" stopColor="#4a3268"/></linearGradient>
       <linearGradient id={id+"-book-pink"} x1="0" y1="0" x2="1" y2="1"><stop stopColor="#e9b9d8"/><stop offset="1" stopColor="#bc77ae"/></linearGradient>
       <linearGradient id={id+"-cup-front"} x1="0" y1="0" x2="1" y2="1"><stop stopColor="#d5c1ef"/><stop offset="1" stopColor="#a484ce"/></linearGradient>
       <linearGradient id={id+"-cup-side"} x1="0" y1="0" x2="1" y2="1"><stop stopColor="#9470bd"/><stop offset="1" stopColor="#68498f"/></linearGradient>
       <filter id={id+"-scene-shadow"} x="-30%" y="-30%" width="160%" height="180%"><feGaussianBlur in="SourceAlpha" stdDeviation="7"/><feOffset dy="7"/><feComponentTransfer><feFuncA type="linear" slope=".28"/></feComponentTransfer><feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge></filter>
      </defs>
      <circle cx="238" cy="128" r="112" fill="#c6a9e5" opacity=".07"/>
      <circle cx="238" cy="128" r="88" fill="none" stroke="#eadffa" strokeOpacity=".18" strokeDasharray="2 8"/>
      <path d="M58 91h28M72 77v28M387 72h22M398 61v22" stroke="#d9c9ee" strokeOpacity=".65" strokeWidth="2" strokeLinecap="round"/>
      <circle cx="105" cy="70" r="3" fill="#f1d29a"/><circle cx="377" cy="146" r="3" fill="#f1d29a"/>
      <ellipse cx="237" cy="221" rx="170" ry="27" fill="#1d1329" opacity=".42"/>
      <g className="scene-stack" filter={`url(#${id}-scene-shadow)`}>
       <path d="m101 174 129-65 139 69-130 66z" fill={`url(#${id}-book-top)`}/>
       <path d="m101 174 138 70v16l-138-70z" fill={`url(#${id}-book-front)`}/>
       <path d="m239 244 130-66v16l-130 66z" fill={`url(#${id}-book-side)`}/>
       <path d="m119 145 111-56 119 59-111 57z" fill={`url(#${id}-book-pink)`}/>
       <path d="m119 145 119 60v17l-119-60z" fill="#a45f9c"/>
       <path d="m238 205 111-57v17l-111 57z" fill="#754878"/>
       <path d="m143 112 87-44 94 46-87 45z" fill={`url(#${id}-book-top)`}/>
       <path d="m143 112 94 47v14l-94-47z" fill="#9370b9"/>
       <path d="m237 159 87-45v14l-87 45z" fill="#664986"/>
       <path d="m116 177 119 60M133 169l119 60M153 160l119 60" fill="none" stroke="#f8f2ff" strokeOpacity=".64" strokeWidth="2"/>
       <path d="m139 145 93 47M159 135l93 47" fill="none" stroke="#f5eafa" strokeOpacity=".68" strokeWidth="2"/>
       <path d="m169 111 60 30M182 104l60 30" fill="none" stroke="#fff6fc" strokeOpacity=".7" strokeWidth="2"/>
       <path d="m103 174 129-65 137 69" fill="none" stroke="#f4ecfc" strokeOpacity=".7" strokeWidth="2"/>
      </g>
      <g className="scene-supplies" filter={`url(#${id}-scene-shadow)`}>
       <path d="m345 162 25-13 27 13-26 14z" fill="#e0d1f1"/>
       <path d="M351 159 343 116l5-8 12 48z" fill="#c6a9e5"/>
       <path d="m361 156 7-49 7-7 1 58z" fill="#f1d29a"/>
       <path d="m375 157 19-40 8-4-12 49z" fill="#bc8dcc"/>
       <path d="m343 162 27 14v36l-27-14z" fill={`url(#${id}-cup-front)`}/>
       <path d="m370 176 27-14v36l-27 14z" fill={`url(#${id}-cup-side)`}/>
       <path d="M343 162c0-7 12-13 27-13s27 6 27 13-12 14-27 14-27-7-27-14Z" fill="#dfd0f0"/>
       <path d="M351 162c0-4 9-8 19-8s19 4 19 8-9 9-19 9-19-5-19-9Z" fill="#61427f"/>
      </g>
      <g transform="translate(65 112) rotate(-28)">
       <g className="scene-book">
        <rect x="0" y="0" width="50" height="34" rx="4" fill={`url(#${id}-book-pink)`}/>
        <path d="M8 7h34M8 13h27M8 19h31" stroke="#fff2fb" strokeWidth="2" strokeLinecap="round"/>
        <path d="M0 30h50" stroke="#80527e" strokeWidth="4"/>
       </g>
      </g>
     </svg>;
}
