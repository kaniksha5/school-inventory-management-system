import {useEffect,useMemo,useState} from 'react';
import {api} from './api';
import type {AuthUser} from './auth';
import type {Forecast} from './forecastAnalytics';
import {downloadCsv,type ReportRow} from './reporting';
import {makeReport,reportGroups,reportLabels,type ReportKind} from './reportTables';

type Props={user:AuthUser;items:ReportRow[];schools:ReportRow[];departments:ReportRow[];
 suppliers:ReportRow[];requests:ReportRow[];orders:ReportRow[]};
type Remote={ledger:ReportRow[];forecasts:Forecast[];consumption:{monthly:ReportRow[];departments:ReportRow[]}};
const empty=():Remote=>({ledger:[],forecasts:[],consumption:{monthly:[],departments:[]}});
const dateKinds:ReportKind[]=['movements','consumption','trends','requests','issued','orders','suppliers','deliveries'];
const departmentKinds:ReportKind[]=['movements','consumption','trends','requests','issued','forecast','reorder','shortage','underused'];

function availableKinds(role:AuthUser['role']):ReportKind[]{
 if(role==='Administrator')return Object.values(reportGroups).flat();
 if(role==='HOD')return [...reportGroups.Inventory,...reportGroups.Department,...reportGroups.AI];
 return ['stock','low','requests','issued'];
}

export default function ReportsDashboard({user,items,schools,departments,suppliers,requests,orders}:Props){
 const kinds=availableKinds(user.role);
 const [kind,setKind]=useState<ReportKind>('stock');
 const [school,setSchool]=useState(String(user.school_id||''));
 const [department,setDepartment]=useState(user.role==='Administrator'?'':String(user.department_id||''));
 const [start,setStart]=useState(''),[end,setEnd]=useState('');
 const [remote,setRemote]=useState<Remote>(empty),[loading,setLoading]=useState(false),[error,setError]=useState('');
 const [retry,setRetry]=useState(0);
 const usesDates=dateKinds.includes(kind);
 const usesDepartment=departmentKinds.includes(kind);
 const effectiveDepartment=usesDepartment?department:'';
 const effectiveStart=usesDates?start:'',effectiveEnd=usesDates?end:'';
 const invalid=!!(effectiveStart&&effectiveEnd&&effectiveStart>effectiveEnd);
 useEffect(()=>{
  let active=true;
  setRemote(empty());setError('');
  if(invalid){setLoading(false);setError('The end date must be on or after the start date.');return}
  const q=new URLSearchParams();
  if(school)q.set('school_id',school);
  if(effectiveDepartment)q.set('department_id',effectiveDepartment);
  const suffix=q.size?'?'+q.toString():'';
  const load=async():Promise<Remote>=>{
   const data=empty();
   if(kind==='movements'){
    for(let offset=0;;offset+=1000){
     const page:ReportRow[]=await api('/ledger?limit=1000&offset='+offset);
     data.ledger.push(...page);
     if(!active||page.length<1000)break;
    }
   }else if(kind==='consumption'||kind==='trends'){
    if(effectiveStart)q.set('start',effectiveStart);
    if(effectiveEnd)q.set('end',effectiveEnd);
    data.consumption=await api('/consumption'+(q.size?'?'+q.toString():''));
   }else if(reportGroups.AI.includes(kind)){
    data.forecasts=await api('/analytics'+suffix,{});
   }
   return data;
  };
  setLoading(true);
  void load().then(data=>{if(active)setRemote(data)}).catch(e=>{if(active)setError(String(e))})
   .finally(()=>{if(active)setLoading(false)});
  return ()=>{active=false};
 },[kind,school,effectiveDepartment,effectiveStart,effectiveEnd,invalid,retry]);
 const report=useMemo(()=>makeReport(kind,{items,departments,suppliers,requests,orders,
  ledger:remote.ledger,forecasts:remote.forecasts,consumption:remote.consumption,
  school,department:effectiveDepartment,start:effectiveStart,end:effectiveEnd}),
 [kind,items,departments,suppliers,requests,orders,remote,school,effectiveDepartment,effectiveStart,effectiveEnd]);
 const canExport=!loading&&!error&&!invalid&&report.rows.length>0;
 const schoolName=schools.find(s=>s.id===+school)?.name||(school?'School #'+school:'All available schools');
 const departmentName=departments.find(d=>d.id===+effectiveDepartment)?.name;
 return <div className="grid gap-5">
  <section className="panel"><h2 className="text-xl font-semibold">Reports dashboard</h2>
   <p className="text-sm text-slate-600">Generate reports from the current workspace data and existing reporting APIs.</p>
   <div className="mt-4 flex flex-wrap items-end gap-3">
    <label className="grid gap-1 text-sm">Report<select className="field" value={kind} onChange={e=>setKind(e.target.value as ReportKind)}>
     {Object.entries(reportGroups).map(([group,entries])=>{
      const available=entries.filter(k=>kinds.includes(k));
      return available.length?<optgroup label={group} key={group}>{available.map(k=><option key={k} value={k}>{reportLabels[k]}</option>)}</optgroup>:null;
     })}</select></label>
    <label className="grid gap-1 text-sm">School<select className="field" value={school} disabled={user.role!=='Administrator'} onChange={e=>{setSchool(e.target.value);setDepartment('')}}>
     {user.role==='Administrator'&&<option value="">All available schools</option>}
     {schools.filter(s=>user.role==='Administrator'||s.id===user.school_id).map(s=><option key={s.id} value={s.id}>{s.name}</option>)}
    </select></label>
    {usesDepartment&&<label className="grid gap-1 text-sm">Department<select className="field" value={department}
     disabled={user.role!=='Administrator'} onChange={e=>setDepartment(e.target.value)}>
     {user.role==='Administrator'&&<option value="">All departments</option>}
     {departments.filter(d=>(!school||d.school_id===+school)&&(user.role==='Administrator'||d.id===user.department_id))
      .map(d=><option key={d.id} value={d.id}>{d.name}</option>)}
    </select></label>}
    {usesDates&&<>
     <label className="grid gap-1 text-sm">From<input className="field" type="date" value={start} onChange={e=>setStart(e.target.value)}/></label>
     <label className="grid gap-1 text-sm">To<input className="field" type="date" value={end} min={start||undefined} onChange={e=>setEnd(e.target.value)}/></label>
    </>}
   </div>
   <p className="mt-2 text-xs text-slate-600">
    {usesDates?'Dates apply to movement, request or order dates, or to consumption records as appropriate.':
     'This report uses current balances or the fixed forecast window. Historical date filtering is unavailable.'}
    {kind==='issued'?' Issued quantities are filtered by request date.':''}
    {reportGroups.AI.includes(kind)?' Forecasts use school-wide stock and demand for items associated with the selected department.':''}
   </p>
   <div className="mt-4 flex flex-wrap gap-2">
    <button className="secondary" disabled={!canExport} onClick={()=>downloadCsv(report)}>Export CSV</button>
    <button className="secondary" disabled={!canExport} onClick={()=>window.print()}>Print / Save PDF</button>
   </div>
  </section>
  {loading&&<p role="status" className="panel">Loading report data…</p>}
  {error&&<p role="alert" className="panel text-red-800">{error} <button className="secondary" onClick={()=>setRetry(n=>n+1)}>Retry</button></p>}
  {!loading&&!error&&<section className="panel report-print" id="print-report">
   <h3 className="text-xl font-semibold">{report.title}</h3>
   <p className="text-sm text-slate-600">{schoolName}{departmentName?' · '+departmentName:''}
    {usesDates&&(start||end)?' · '+(start||'Beginning')+' to '+(end||'Present'):''}</p>
   {!report.rows.length?<p className="mt-3">No records match this report.</p>:<>
    <p className="my-2 text-xs text-slate-600">{report.rows.length} rows</p>
    <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr>
     {report.headers.map(h=><th key={h} scope="col" className="p-2 text-left">{h}</th>)}
    </tr></thead><tbody>{report.rows.map((row,i)=><tr key={i} className="border-b border-slate-200">
     {row.map((value,j)=><td key={j} className="p-2">{value??'—'}</td>)}
    </tr>)}</tbody></table></div>
   </>}
  </section>}
 </div>;
}
