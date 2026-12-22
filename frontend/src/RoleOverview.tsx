import {useEffect,useState} from 'react';
import {ResponsiveContainer,BarChart,Bar,CartesianGrid,XAxis,YAxis,Tooltip} from 'recharts';
import type {WorkspaceRole} from './workspace';

type Row = Record<string,any>;
type Api = (path:string,data?:Row,method?:string)=>Promise<any>;
type Props = {
 role:WorkspaceRole; items:Row[]; requests:Row[]; orders:Row[]; ledger:Row[];
 api:Api; school:string; department:string; teacher:string;
 navigate:(page:string,form?:string)=>void;
};

export default function RoleOverview({role,items,requests,orders,ledger,api,school,department,teacher,navigate}:Props){
 const [monthly,setMonthly]=useState<Row[]>([]);
 const [error,setError]=useState('');
 useEffect(()=>{
  if(role!=='Administrator'&&role!=='HOD') return;
  if(role==='HOD'&&!department){setMonthly([]);return}
  const query=new URLSearchParams();
  if(department) query.set('department_id',department);
  if(school) query.set('school_id',school);
  let active=true;
  api('/consumption'+(query.size?'?'+query:'')).then(data=>{
   if(active){setMonthly(data.monthly.filter((r:Row)=>r.kind==='OUT'));setError('')}
  }).catch(e=>{if(active)setError(String(e))});
  return ()=>{active=false};
 },[role,school,department,api]);
 const cards: [string,number][] = role==='Administrator' ? [] : role==='Teacher'
  ? [['Available resources',items.filter(i=>i.available>0).length],['My pending requests',requests.filter(r=>r.status==='Pending').length],['Issued requests',requests.filter(r=>r.status==='Issued').length]]
  : role==='HOD'
  ? [['Department items',items.length],['Pending approvals',requests.filter(r=>r.status==='Pending').length],['Approved requests',requests.filter(r=>r.status==='Approved').length],['Rejected requests',requests.filter(r=>r.status==='Rejected').length],['Low stock',items.filter(i=>i.available<=i.reorder).length]]
  : [['Stock movements',ledger.length],['Pending receipts',orders.reduce((n,o)=>n+o.lines.filter((l:Row)=>l.received<l.quantity).length,0)],['Ready to issue',requests.filter(r=>r.status==='Approved').length]];
 const actions=role==='Administrator'?[['Manage inventory','Inventory',''],['Manage directory','Directory',''],['View forecasts','Forecasting','']]
  :role==='Teacher'?[['Submit request','Requests','request'],['Track requests','Requests','']]
  :role==='HOD'?[['Review requests','Requests',''],['Department inventory','Inventory','']]
  :[['Record stock movement','Stock ledger','movement'],['Receive deliveries','Procurement',''],['Issue resources','Requests','']];
 return <div className="grid gap-5">
 {role==='HOD'&&!department&&<p className="panel">Choose a school and department to view departmental activity.</p>}
 {role==='Teacher'&&(!department||!teacher)&&<p className="panel">Choose a department and enter the teacher name to view matching requests.</p>}
 <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">{cards.map(([label,value])=><div className="panel" key={label}><div className="text-sm text-slate-500">{label}</div><div className={'mt-2 text-3xl font-bold '+(label==='Low stock'||label==='Rejected requests'?'text-red-700':'brand-text')}>{value}</div></div>)}</div>
 <div className="flex flex-wrap gap-3">{actions.map(([label,page,form])=><button key={label} className="secondary" disabled={role==='Teacher'&&(!department||!teacher.trim())} onClick={()=>navigate(page,form||undefined)}>{label}</button>)}</div>
 {(role==='Administrator'||role==='HOD')&&<section className="panel"><h2 className="text-xl font-semibold">Monthly consumption</h2>
 {error&&<p role="alert">{error}</p>}
 {monthly.length?<ResponsiveContainer width="100%" height={250}><BarChart data={monthly}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="month"/><YAxis/><Tooltip/><Bar dataKey="quantity" fill="var(--brand-primary)"/></BarChart></ResponsiveContainer>:<p className="text-slate-500">No consumption data for this view.</p>}
 </section>}
 </div>;
}

