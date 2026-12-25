import {useEffect,useState} from 'react';
import {ResponsiveContainer,BarChart,Bar,CartesianGrid,XAxis,YAxis,Tooltip} from 'recharts';
import type {WorkspaceRole} from './workspace';

type Row = Record<string,any>;
type Api = (path:string,data?:Row,method?:string)=>Promise<any>;
type Props = {
 role:WorkspaceRole; items:Row[]; requests:Row[]; ledger:Row[];
 loading:boolean;
 api:Api; school:string; department:string; teacher:string;
 navigate:(page:string,form?:string)=>void;
};

export default function RoleOverview({role,items,requests,ledger,loading:workspaceLoading,api,school,department,navigate}:Props){
 const [monthly,setMonthly]=useState<Row[]>([]);
 const [error,setError]=useState(''),[loading,setLoading]=useState(false);
 useEffect(()=>{
  if(role!=='Administrator'&&role!=='HOD') return;
  if(role==='HOD'&&!department){setMonthly([]);return}
  const query=new URLSearchParams();
  if(department) query.set('department_id',department);
  if(school) query.set('school_id',school);
  let active=true;setLoading(true);
  api('/consumption'+(query.size?'?'+query:'')).then(data=>{
   if(active){setMonthly(data.monthly.filter((r:Row)=>r.kind==='OUT'));setError('')}
  }).catch(e=>{if(active)setError(String(e))}).finally(()=>{if(active)setLoading(false)});
  return ()=>{active=false};
 },[role,school,department,api]);
 const issued = ledger.filter(l=>l.kind==='OUT'&&l.reference_type==='request').reduce((n,l)=>n+Number(l.quantity||0),0);
 const reserved = requests.filter(r=>r.status==='Approved').reduce((n,r)=>n+(r.items||[]).reduce((sum:number,l:Row)=>sum+Math.max(0,Number(l.requested_quantity)-Number(l.issued_quantity)),0),0);
 const cards: [string,number][] = role==='Administrator' ? [] : role==='Teacher'
  ? [['Available resources',items.filter(i=>i.available>0).length],['My pending requests',requests.filter(r=>r.status==='Pending').length],['Issued requests',requests.filter(r=>r.status==='Issued').length],['Issued units',requests.reduce((n,r)=>n+(r.items||[]).reduce((sum:number,l:Row)=>sum+Number(l.issued_quantity||0),0),0)]]
  : [['School items',items.length],['Available units',items.reduce((n,i)=>n+Number(i.available||0),0)],['Reserved for requests',reserved],['Issued units in ledger',issued],['Pending approvals',requests.filter(r=>r.status==='Pending').length],['Approved requests',requests.filter(r=>r.status==='Approved').length],['Rejected requests',requests.filter(r=>r.status==='Rejected').length],['Low stock',items.filter(i=>i.available<=i.reorder).length]];
 const actions=role==='Administrator'?[['Manage inventory','Inventory',''],['Manage directory','Directory',''],['Manage users','Users',''],['Purchase orders','Procurement',''],['View forecasts','Forecasting','']]
  :role==='Teacher'?[['Submit request','Requests','request'],['Track requests','Requests','']]
  :[['Review requests','Requests',''],['School inventory','Inventory',''],['Purchase orders','Procurement',''],['View forecasts','Forecasting','']];
 if(workspaceLoading)return <p role="status" className="panel">Loading workspace overview…</p>;
 return <div className="grid gap-5">
 <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">{cards.map(([label,value])=><div className="panel metric-card" key={label}><div className="text-sm text-slate-500">{label}</div><div className={'mt-2 text-3xl font-bold '+(label==='Low stock'||label==='Rejected requests'?'text-red-700':'brand-text')}>{value}</div></div>)}</div>
 {role==='Teacher'&&<section className="panel"><h2 className="text-xl font-semibold">Request updates</h2>
 <p className="text-sm text-slate-600">Latest statuses from your resource requests.</p>
 {requests.length?<ul className="mt-3 grid gap-2">{requests.slice(0,5).map(r=><li key={r.id} className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 py-2">
 <span>Request #{r.id} · {r.reason}</span><span className="status-badge">{r.status}</span></li>)}</ul>:<p className="mt-3 text-slate-500">No requests yet.</p>}</section>}
 {role==='HOD'&&<section className="panel"><h2 className="text-xl font-semibold">Pending department requests</h2>
 {requests.some(r=>r.status==='Pending')?<ul className="mt-3 grid gap-2">{requests.filter(r=>r.status==='Pending').map(r=><li key={r.id} className="border-b border-slate-200 py-2">Request #{r.id} · {r.reason}</li>)}</ul>:<p className="text-slate-500">No pending requests.</p>}
 <button className="secondary mt-3" onClick={()=>navigate('Requests')}>Review requests</button></section>}
 <div className="flex flex-wrap gap-3">{actions.map(([label,page,form])=><button key={label} className="secondary" onClick={()=>navigate(page,form||undefined)}>{label}</button>)}</div>
 {(role==='Administrator'||role==='HOD')&&<section className="panel"><h2 className="text-xl font-semibold">Monthly consumption</h2>
 {loading&&<p role="status">Loading consumption…</p>}
 {error&&<p role="alert">{error}</p>}
 {!loading&&(monthly.length?<ResponsiveContainer width="100%" height={250}><BarChart data={monthly}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="month"/><YAxis/><Tooltip/><Bar dataKey="quantity" fill="var(--brand-primary)"/></BarChart></ResponsiveContainer>:<p className="text-slate-500">No consumption data for this view.</p>)}
 </section>}
 </div>;
}

