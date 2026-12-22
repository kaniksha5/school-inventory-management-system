import React,{useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import ForecastChart from './ForecastChart';
import ForecastJob from './ForecastJob';
import Login from './Login';
import RoleOverview from './RoleOverview';
import {api,ApiError,type AuthUser} from './auth';
import {workspaceItems,workspaceRequests,type WorkspaceRole} from './workspace';
import './style.css';
type Row = Record<string,any>;
const pages=['Overview','Inventory','Requests','Procurement','Stock ledger','Forecasting','Directory','Users'];
const navIcons:Record<string,string>={
 Overview:'M3 10l9-7 9 7v10h-6v-6H9v6H3z',
 Inventory:'M3 7l9-4 9 4v10l-9 4-9-4z M3 7l9 4 9-4 M12 11v10',
 Requests:'M6 3h9l4 4v14H6z M14 3v5h5 M9 12h7 M9 16h7',
 Procurement:'M3 4h3l3 12h10l2-9H7 M10 20h.01 M18 20h.01',
 'Stock ledger':'M5 4h14v16H5z M9 8h6 M9 12h6 M9 16h6',
 Forecasting:'M3 19h18 M5 15l5-5 4 3 6-8',
 Directory:'M8 7a4 4 0 1 0 8 0 4 4 0 0 0-8 0 M4 21v-2a8 8 0 0 1 16 0v2',
 Users:'M16 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2 M9.5 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M20 8v6 M23 11h-6'
};
function NavIcon({page}:{page:string}){
 return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" className="nav-icon"><path d={navIcons[page]}/></svg>;
}
function RoleSelect({value,onChange}:{value:string;onChange:(value:string)=>void}){
 return <label className="grid gap-1 text-sm font-medium">Role<select className="field" value={value} onChange={e=>onChange(e.target.value)}>{(['Administrator','HOD','Teacher','Staff'] as WorkspaceRole[]).map(role=><option key={role}>{role}</option>)}</select></label>;
}
function cellText(value:React.ReactNode):string{
 if(typeof value==='string'||typeof value==='number') return String(value);
 if(Array.isArray(value)) return value.map(cellText).join(' ');
 if(React.isValidElement<{children?:React.ReactNode}>(value)) return cellText(value.props.children);
 return '';
}
function DataTable({heads,rows}:{heads:string[];rows:React.ReactNode[][]}){
 const [search,setSearch]=useState(''),[filterColumn,setFilterColumn]=useState(''),[filterValue,setFilterValue]=useState('');
 const [sortColumn,setSortColumn]=useState(''),[direction,setDirection]=useState<'asc'|'desc'>('asc');
 const [optionsOpen,setOptionsOpen]=useState(false);
 const [draftFilter,setDraftFilter]=useState(''),[draftValue,setDraftValue]=useState('');
 const [draftSort,setDraftSort]=useState(''),[draftDirection,setDraftDirection]=useState<'asc'|'desc'>('asc');
 const dialogRef=React.useRef<HTMLDialogElement>(null);
 useEffect(()=>{
  const dialog=dialogRef.current;
  if(optionsOpen&&!dialog?.open) dialog?.showModal();
  if(!optionsOpen&&dialog?.open) dialog.close();
 },[optionsOpen]);
 function openOptions(){
  setDraftFilter(filterColumn);setDraftValue(filterValue);
  setDraftSort(sortColumn);setDraftDirection(direction);setOptionsOpen(true);
 }
 const columns=heads.filter(h=>!['Actions','Lines'].includes(h));
 const filterIndex=heads.indexOf(filterColumn), sortIndex=heads.indexOf(sortColumn);
 const normalized=(v:React.ReactNode)=>cellText(v).trim().toLocaleLowerCase();
 const visible=rows.filter(row=>
  (!search||columns.some(h=>normalized(row[heads.indexOf(h)]).includes(search.trim().toLocaleLowerCase())))&&
  (filterIndex<0||!filterValue||normalized(row[filterIndex])===filterValue.trim().toLocaleLowerCase()));
 if(sortIndex>=0) visible.sort((a,b)=>{
  const x=cellText(a[sortIndex]).trim(), y=cellText(b[sortIndex]).trim();
  const comparison=x.localeCompare(y,undefined,{numeric:true,sensitivity:'base'});
  return direction==='asc'?comparison:-comparison;
 });
 function sortBy(column:string){
  if(sortColumn===column) setDirection(d=>d==='asc'?'desc':'asc');
  else {setSortColumn(column);setDirection('asc')}
 }
 return <div className="data-table">
  <div className="table-tools">
   <label>Search records<input className="field" type="search" placeholder="Search table" value={search} onChange={e=>setSearch(e.target.value)}/></label>
   <button className="secondary" onClick={openOptions}>Sort &amp; filter</button>
   {(search||filterColumn||sortColumn)&&<button className="secondary" onClick={()=>{setSearch('');setFilterColumn('');setFilterValue('');setSortColumn('');setDirection('asc')}}>Reset</button>}
  </div>
  <dialog ref={dialogRef} className="options-dialog" aria-label="Sort and filter records" onClose={()=>setOptionsOpen(false)} onClick={e=>{if(e.target===e.currentTarget)setOptionsOpen(false)}}>
   <div className="dialog-header"><h2 className="text-xl font-semibold">Sort &amp; filter</h2><button className="secondary" onClick={()=>setOptionsOpen(false)}>Close</button></div>
   <div className="options-fields">
    <label>Filter column<select className="field" value={draftFilter} onChange={e=>{setDraftFilter(e.target.value);setDraftValue('')}}><option value="">All columns</option>{columns.map(h=><option key={h}>{h}</option>)}</select></label>
    <label>Filter value<select className="field" disabled={!draftFilter} value={draftValue} onChange={e=>setDraftValue(e.target.value)}><option value="">All values</option>{draftFilter&&Array.from(new Set(rows.map(r=>cellText(r[heads.indexOf(draftFilter)]).trim()).filter(Boolean))).sort((a,b)=>a.localeCompare(b,undefined,{numeric:true})).map(v=><option key={v} value={v}>{v}</option>)}</select></label>
    <label>Sort column<select className="field" value={draftSort} onChange={e=>setDraftSort(e.target.value)}><option value="">Original order</option>{columns.map(h=><option key={h}>{h}</option>)}</select></label>
    <fieldset><legend>Sort order</legend><div className="sort-choices">
     <label><input type="radio" name="sort-direction" checked={draftDirection==='asc'} onChange={()=>setDraftDirection('asc')}/> Ascending</label>
     <label><input type="radio" name="sort-direction" checked={draftDirection==='desc'} onChange={()=>setDraftDirection('desc')}/> Descending</label>
    </div></fieldset>
    <div className="options-actions"><button className="secondary" onClick={()=>{setDraftFilter('');setDraftValue('');setDraftSort('');setDraftDirection('asc')}}>Clear</button>
    <button className="primary" onClick={()=>{setFilterColumn(draftFilter);setFilterValue(draftValue);setSortColumn(draftSort);setDirection(draftDirection);setOptionsOpen(false)}}>Apply</button></div>
   </div>
  </dialog>
  <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr>{heads.map(h=><th key={h} aria-sort={sortColumn===h?(direction==='asc'?'ascending':'descending'):undefined}>{columns.includes(h)?<button className="sort-button" onClick={()=>sortBy(h)}>{h} <span aria-hidden="true">{sortColumn===h?(direction==='asc'?'↑':'↓'):'↕'}</span></button>:h}</th>)}</tr></thead>
   <tbody>{visible.map((r,i)=><tr key={i}>{r.map((c,j)=><td key={j}>{c}</td>)}</tr>)}</tbody></table>
   {!visible.length&&<p className="p-4 text-slate-500">No matching records.</p>}
  </div>
  <p className="table-count">Showing {visible.length} of {rows.length} records</p>
 </div>;
}
function WorkspaceApp({user,onLogout}:{user:AuthUser;onLogout:()=>void}){
 const role=user.role as WorkspaceRole;
 const teacher=user.username;
 const rolePages:Record<WorkspaceRole,string[]>={Administrator:pages,HOD:['Overview','Inventory','Requests'],Teacher:['Overview','Inventory','Requests'],Staff:['Overview','Requests','Procurement','Stock ledger']};
 const [page,setPage]=useState('Overview'),[items,setItems]=useState<Row[]>([]),[masters,setMasters]=useState<Row>({schools:[],departments:[],categories:[],suppliers:[]}),[requests,setRequests]=useState<Row[]>([]),[orders,setOrders]=useState<Row[]>([]),[ledger,setLedger]=useState<Row[]>([]),[summary,setSummary]=useState<Row>({}),[forecasts,setForecasts]=useState<Row[]>([]),[users,setUsers]=useState<Row[]>([]),[error,setError]=useState(''),[notice,setNotice]=useState(''),[search,setSearch]=useState(''),[form,setForm]=useState(''),[values,setValues]=useState<Row>({}),[school,setSchool]=useState(''),[department,setDepartment]=useState(''),[selected,setSelected]=useState('');
 const [category,setCategory]=useState(''),[ledgerMore,setLedgerMore]=useState(false),[ledgerLoading,setLedgerLoading]=useState(false);
 async function load(){try{const [i,m,r,o,l,s]=await Promise.all(['/items','/masters','/requests','/orders','/ledger','/summary'].map(p=>api(p)));setItems(i);setMasters(m);setRequests(r);setOrders(o);setLedger(l);setLedgerMore(l.length===1000);setSummary(s);if(role==='Administrator')setUsers(await api('/users'));setError('');}catch(e){setError(String(e))}}
 useEffect(()=>{load()},[]);
 useEffect(()=>{
  if(!form) return;
  const previous=document.activeElement as HTMLElement|null;
  const previousOverflow=document.body.style.overflow;
  document.body.style.overflow='hidden';
  const dialog=document.getElementById('record-dialog');
  const focusable=()=>Array.from(dialog?.querySelectorAll<HTMLElement>('input:not([disabled]), select:not([disabled]), textarea:not([disabled]), button:not([disabled])')||[]);
  const first=dialog?.querySelector<HTMLElement>('input:not([disabled]), select:not([disabled]), textarea:not([disabled])');
  (first||focusable()[0])?.focus();
  function handleKeys(e:KeyboardEvent){
   if(e.key==='Escape'){setForm('');return}
   if(e.key==='Tab'){
    const elements=focusable(), start=elements[0], end=elements[elements.length-1];
    if(e.shiftKey&&document.activeElement===start){e.preventDefault();end?.focus()}
    else if(!e.shiftKey&&document.activeElement===end){e.preventDefault();start?.focus()}
   }
  }
  document.addEventListener('keydown',handleKeys);
  return ()=>{document.removeEventListener('keydown',handleKeys);document.body.style.overflow=previousOverflow;previous?.focus()};
 },[form]);

 function open(f:string, v:Row={}){setForm(f);setValues(v);setError('');setNotice('')}
 function change(k:string,v:any){setValues(old=>({...old,[k]:v,...(k==='school_id'?{department_id:''}:{})}))}
 const name=(id:any, list:Row[])=>list.find(x=>x.id===Number(id))?.name||'#'+id;
 const itemName=(id:any)=>name(id,items);
 const scoped=role==='HOD'||role==='Teacher';
 const scopeItems=workspaceItems(items,role,school,department);
 const scopeRequests=workspaceRequests(requests,role,department,teacher);
 const filtered=scopeItems.filter(i=>(!school||i.school_id===+school)&&(!department||i.department_id===+department)&&(!category||i.category_id===+category)&&(!search||[i.name,i.sku,name(i.department_id,masters.departments),name(i.category_id,masters.categories)].join(' ').toLowerCase().includes(search.toLowerCase())));
 async function moreLedger(){setLedgerLoading(true);try{const next=await api('/ledger?limit=1000&offset='+ledger.length);setLedger(old=>[...old,...next.filter((r:Row)=>!old.some(x=>x.id===r.id))]);setLedgerMore(next.length===1000)}catch(e){setError(String(e))}finally{setLedgerLoading(false)}}
 async function action(path:string,data:Row,method?:string){try{await api(path,data,method);setForm('');setNotice('Changes saved successfully.');await load()}catch(e){setError(String(e))}}
 async function submit(e:React.FormEvent){e.preventDefault();
 if(form==='item'){const d={...values};for(const k of ['school_id','department_id','category_id','supplier_id','lead_days','safety','reorder','minimum','price']) d[k]=Number(d[k]); const id=d.id;delete d.id;await action(id?'/items/'+id:'/items',d,id?'PUT':'POST')}
 if(form==='request') await action('/requests',{item_id:+values.item_id,quantity:+values.quantity,reason:values.reason});
 if(form==='movement') await action('/movements',{item_id:+values.item_id,quantity:+values.quantity,kind:values.kind});
 if(form==='order') await action('/orders',{supplier_id:+values.supplier_id,expected:values.expected,lines:[...(values.lines||[]),...(values.item_id&&+values.quantity>0?[{item_id:+values.item_id,quantity:+values.quantity}]:[])]});
 if(form==='master') await action('/masters/'+values.kind+(values.id?'/'+values.id:''),{name:values.name,school_id:+values.school_id||null,lead_days:+values.lead_days||14},values.id?'PUT':'POST');
 if(form==='decision') await action('/requests/'+values.request_id+'/decision',{action:values.action,comment:values.comment||''});
 if(form==='receipt') await action('/receipts',{line_id:+values.line_id,quantity:+values.quantity});
 if(form==='user'){const d={...values,department_id:+values.department_id||null};delete d.id;await action('/users',d)}
 if(form==='user-edit'){await action('/users/'+values.id,{role:values.role,department_id:+values.department_id||null,is_active:values.is_active==='true'||values.is_active===true},'PATCH')}
 }
 async function forecast(){try{const q=new URLSearchParams();if(school)q.set('school_id',school);if(department)q.set('department_id',department);setForecasts(await api('/analytics'+(q.size?'?'+q.toString():''),{}));setNotice('Forecasts calculated from ledger history.')}catch(e){setError(String(e))}}
 function field(k:string,label:string,type='text',required=true){return <label className="grid gap-1 text-sm font-medium">{label}<input className="field" type={type} step={k==='price'?'any':undefined} required={required} min={type==='number'?0:undefined} minLength={k==='password'?12:undefined} maxLength={k==='password'?128:undefined} value={values[k]??''} onChange={e=>change(k,e.target.value)}/></label>}
 function select(k:string,label:string,rows:Row[],required=true){return <label className="grid gap-1 text-sm font-medium">{label}<select required={required} className="field" value={values[k]??''} onChange={e=>change(k,e.target.value)}><option value="">Select {label.toLowerCase()}</option>{rows.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}</select></label>}
 const table=(heads:string[],rows:React.ReactNode[][])=><DataTable heads={heads} rows={rows}/>;
 const badge=(s:string)=><span className={'status-badge '+(['Rejected','High','OUT'].includes(s)?'status-danger':['Pending','Partial','Underutilised'].includes(s)?'status-warning':'status-positive')}>{s}</span>;
 return <div className="min-h-screen md:flex">
 <aside className="workspace-sidebar">
  <div className="sidebar-brand"><span className="brand-mark">SI</span><div><strong>School Inventory</strong><small>Resource planning</small></div></div>
  <div className="sidebar-caption">WORKSPACE</div>
  <nav aria-label="Main navigation" className="sidebar-nav">
   {rolePages[role].map(p=><button key={p} aria-current={page===p?'page':undefined} onClick={()=>{setPage(p);setForm('');setNotice('');setSearch('');setCategory('')}} className={'nav-button '+(page===p?'nav-active':'')}><NavIcon page={p}/><span>{p==='Overview'?'Home':p==='Inventory'?'Inventory Stock':p}</span></button>)}
  </nav>
 </aside>
 <main className="min-w-0 flex-1"><header className="border-b border-slate-200 bg-white px-6 py-4 flex flex-wrap items-center justify-between gap-3"><span className="text-sm font-semibold text-slate-500">Resource management / {page==='Overview'?'Home':page==='Inventory'?'Inventory Stock':page}</span><div className="flex items-center gap-3"><span className="workspace-select">{user.role} · {user.username}</span><button className="secondary" onClick={onLogout}>Log out</button></div></header>
 <div className="mx-auto max-w-7xl p-5 lg:p-9 grid gap-6"><div><div className="text-xs font-bold tracking-widest brand-text uppercase">School operations</div><h1 className="mt-1 text-3xl font-bold">{page==='Overview'?'Inventory overview':page==='Inventory'?'Inventory Stock':page}</h1><p className="mt-1 text-slate-500">Manage school resources, procurement and demand planning.</p></div>
 {error&&<div role="alert" className="rounded-lg bg-red-50 p-3 text-red-800">{error}</div>}{notice&&<div className="rounded-lg bg-purple-50 p-3 text-purple-800">{notice}</div>}
 {scoped&&<div className="panel flex flex-wrap gap-3 items-end"><label>School<select className="field block" value={school} onChange={e=>{setSchool(e.target.value);setDepartment('')}}><option value="">Choose school</option>{masters.schools.map((s:Row)=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label><label>Department<select className="field block" value={department} onChange={e=>setDepartment(e.target.value)}><option value="">Choose department</option>{masters.departments.filter((d:Row)=>d.school_id===+school).map((d:Row)=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label>{role==='Teacher'&&<label>Teacher name<input className="field block" value={teacher} onChange={e=>setTeacher(e.target.value)} placeholder="Enter your name"/></label>}</div>}
 {(!scoped&&(page==='Inventory'||page==='Forecasting'||(page==='Overview'&&role==='Administrator')))&&<div className="flex flex-wrap gap-3"><input className="field" placeholder="Search inventory" value={search} onChange={e=>setSearch(e.target.value)}/><select className="field" value={school} onChange={e=>{setSchool(e.target.value);setDepartment('')}}><option value="">All schools</option>{masters.schools.map((r:Row)=><option key={r.id} value={r.id}>{r.name}</option>)}</select><select className="field" value={department} onChange={e=>setDepartment(e.target.value)}><option value="">All departments</option>{masters.departments.filter((d:Row)=>!school||d.school_id===+school).map((r:Row)=><option key={r.id} value={r.id}>{r.name}</option>)}</select></div>}
 {page==='Overview'&&role==='Administrator'&&<><div className="grid grid-cols-2 lg:grid-cols-4 gap-4">{[['Total items',summary.items],['Available units',summary.available],['Low stock',summary.low],['Pending requests',summary.pending],['Active orders',summary.orders],['Inventory value',Number(summary.value||0).toLocaleString()]].map(([k,v])=><div className="panel" key={k}><div className="text-sm text-slate-500">{k}</div><div className={'mt-2 text-3xl font-bold '+(k==='Low stock'&&Number(v)>0?'text-red-700':'brand-text')}>{v??'—'}</div></div>)}</div><section className="panel"><h2 className="mb-3 text-xl font-semibold">Stock alerts</h2>{table(['Item','Department','Available','Reorder level'],filtered.filter(i=>i.available<=i.reorder).map(i=>[i.name,name(i.department_id,masters.departments),i.available,i.reorder]))}</section></>}
 {page==='Overview'&&<RoleOverview role={role} items={scopeItems} requests={scopeRequests} orders={orders} ledger={ledger} api={api} school={school} department={department} teacher={teacher} navigate={(p,f)=>{setPage(p);if(f)open(f, f==='request'?{teacher}:{});}}/>}
 {page==='Inventory'&&<div className="flex flex-wrap gap-3"><select className="field" aria-label="Filter category" value={category} onChange={e=>setCategory(e.target.value)}><option value="">All categories</option>{masters.categories.map((c:Row)=><option key={c.id} value={c.id}>{c.name}</option>)}</select>{scoped&&<input className="field" placeholder="Search inventory" value={search} onChange={e=>setSearch(e.target.value)}/>}</div>}
 {page==='Inventory'&&<section className="panel">
  <div className="mb-4 flex justify-between">
   <h2 className="text-xl font-semibold">Inventory items</h2>
   {['Administrator','HOD'].includes(role)&&<button className="primary" onClick={()=>open('item',{lead_days:14,safety:5,reorder:10,minimum:1,price:0,department_id:user.department_id||''})}>Add item</button>}
  </div>
  {table(['Item','School','Department','Category','On hand','Available','Reserved','Issued','Actions'],filtered.map(i=>[
   i.name,name(i.school_id,masters.schools),name(i.department_id,masters.departments),name(i.category_id,masters.categories),
   i.on_hand,i.available,i.reserved,i.used,
   ['Administrator','HOD'].includes(role)?<div className="flex gap-2">
    <button className="secondary" onClick={()=>open('item',i)}>Edit</button>
    {role==='Administrator'&&<button className="secondary danger-button" onClick={async()=>{
     try{await api('/items/'+i.id,undefined,'DELETE');await load()}catch(e){setError(String(e))}
    }}>Delete</button>}
   </div>:'—'
  ]))}
 </section>}
 {page==='Requests'&&<section className="panel"><div className="mb-4 flex justify-between"><h2 className="text-xl font-semibold">Resource requests</h2>{role==='Teacher'&&<button className="primary" disabled={!department||!teacher.trim()} onClick={()=>open('request',{teacher})}>Submit request</button>}</div>{table(['Teacher','Item','Quantity','Reason','Status','Comments','Actions'],scopeRequests.filter(r=>role!=='Staff'||['Approved','Issued'].includes(r.status)).map(r=>[r.teacher,itemName(r.item_id),r.quantity,r.reason,badge(r.status),r.comment||'—',<div className="flex gap-2">{(role==='HOD'&&r.status==='Pending'?['Approve','Reject']:role==='Staff'&&r.status==='Approved'?['Issue']:[]).map(a=><button className={'secondary '+(a==='Reject'?'danger-button':'')} key={a} onClick={()=>a==='Issue'?action('/requests/'+r.id+'/decision',{action:a,comment:r.comment||''}):open('decision',{request_id:r.id,action:a,comment:''})}>{a}</button>)}</div>]))}</section>}
 {page==='Procurement'&&<section className="panel"><div className="mb-4 flex justify-between"><h2 className="text-xl font-semibold">Purchase orders</h2><button className="primary" onClick={()=>open('order')}>Create order</button></div>{table(['Order','Supplier','Expected','Status','Lines'],orders.map(o=>['PO-'+o.id,name(o.supplier_id,masters.suppliers),o.expected,badge(o.status),<div>{o.lines.map((l:Row)=><div className="py-1" key={l.id}>{itemName(l.item_id)} · {l.received}/{l.quantity} {l.received<l.quantity&&<button className="secondary" onClick={()=>open('receipt',{line_id:l.id,quantity:l.quantity-l.received})}>Receive</button>}</div>)}</div>]))}</section>}
 {page==='Stock ledger'&&<section className="panel"><div className="mb-4 flex justify-between"><h2 className="text-xl font-semibold">Stock transactions</h2><button className="primary" onClick={()=>open('movement')}>Record movement</button></div>{table(['Date','Item','Type','Quantity','Recorded by'],ledger.map(l=>[new Date(l.timestamp).toLocaleDateString(),itemName(l.item_id),badge(l.kind),l.quantity,l.actor]))}{ledgerMore&&<button className="secondary mt-4" disabled={ledgerLoading} onClick={moreLedger}>Load earlier entries</button>}</section>}
 {page==='Forecasting'&&<section className="panel">
 <div className="mb-4 flex justify-between"><h2 className="text-xl font-semibold">Demand forecasts</h2><button className="primary" onClick={forecast}>Calculate forecasts</button></div>
 <ForecastJob api={api}/>
 {table(['Item','Model','Monthly demand','Available','Incoming','Risk','Shortage','Suggested order','Utilisation'],forecasts.filter(f=>filtered.some(i=>i.id===f.item_id)).map(f=>[itemName(f.item_id),f.model,f.monthly_demand,f.available,f.incoming,badge(f.risk),f.shortage>0?<span className="shortage-number">{f.shortage}</span>:f.shortage,f.quantity,f.underutilised?'Underutilised':'Normal']))}
 {(()=>{const visible=forecasts.filter(f=>filtered.some(i=>i.id===f.item_id));const current=visible.find(f=>String(f.item_id)===selected)||visible[0];return current&&<div className="mt-6">
 <label className="grid gap-1 text-sm font-medium">Chart item<select className="field" value={current.item_id} onChange={e=>setSelected(e.target.value)}>{visible.map(f=><option key={f.item_id} value={f.item_id}>{itemName(f.item_id)} · {items.find(i=>i.id===f.item_id)?.sku}</option>)}</select></label>
 <h3 className="mt-4 font-semibold">Monthly consumption · {itemName(current.item_id)}</h3><ForecastChart forecast={current}/>
 <p className="text-sm text-slate-500">{current.explanation} {current.limitation}</p>
 <p className="text-sm text-slate-500">Observed peak {current.peak_month||'N/A'} · Unusual months {current.unusual_months?.map((m:Row)=>m.month).join(', ')||'None'} · {current.shortage_period_days?'Shortage expected within '+current.shortage_period_days+' days':'No lead-time shortage predicted'}</p>
 <div className="mt-3 grid gap-2">
 <h4 className="font-semibold">Model comparison · first 10 months training, last 2 testing</h4>
 {Object.entries(current.metrics as Record<string,Row>).map(([model,m])=><p key={model} className="text-sm text-slate-600">{model} · MAE {m.mae?.toFixed(2)??'N/A'} · WAPE {m.wape!=null?(100*m.wape).toFixed(2)+'%':'N/A'}</p>)}
 {current.underutilised&&<p className="text-sm text-amber-800">Underutilised stock. Review future purchases or transfer surplus to another department.</p>}
 </div>
 <p className="text-sm text-slate-500">Holdout MAE {current.metrics[current.model]?.mae?.toFixed(2)??'N/A'} · WAPE {current.metrics[current.model]?.wape!=null?(100*current.metrics[current.model].wape).toFixed(2)+'%':'N/A'}</p>
 </div>})()}
 </section>}
 {page==='Directory'&&<section className="panel"><div className="mb-4 flex justify-between"><h2 className="text-xl font-semibold">School directory</h2><button className="primary" onClick={()=>open('master',{kind:'schools'})}>Add record</button></div>{Object.entries(masters).map(([k,rs])=><div className="mb-5" key={k}><h3 className="capitalize font-semibold">{k}</h3>{table(['Name','ID','Actions'],(rs as Row[]).map(r=>[r.name,r.id,<button className="secondary" onClick={()=>open('master',{...r,kind:k})}>Edit</button>]))}</div>)}</section>}
 {page==='Users'&&<section className="panel"><div className="mb-4 flex flex-wrap items-center justify-between gap-3"><div><h2 className="text-xl font-semibold">User accounts</h2><p className="mt-1 text-sm text-slate-500">New registrations remain inactive until you assign a role and department.</p></div><button className="primary" onClick={()=>open('user',{role:'Teacher',is_active:true})}>Add user</button></div>{table(['Username','Email','Role','Department','Access','Actions'],users.map(account=>[account.username,account.email,account.role,account.department_id?name(account.department_id,masters.departments):'—',account.is_active?'Active':'Pending approval',<button className="secondary" onClick={()=>open('user-edit',{...account,is_active:String(account.is_active)})}>Manage</button>]))}</section>}
 {form&&<div className="dialog-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)setForm('')}}>
 <section id="record-dialog" className="record-dialog" role="dialog" aria-modal="true" aria-labelledby="record-dialog-title">
 <div className="dialog-header"><div><p className="dialog-eyebrow">School inventory</p><h2 id="record-dialog-title" className="text-xl font-semibold capitalize">{form==='master'?'Directory record':form==='decision'?'Review request':form}</h2></div><button className="secondary" aria-label="Close dialog" onClick={()=>setForm('')}>Close</button></div>
 <form onSubmit={submit} className="record-form">
 {form==='item'&&<>{field('name','Item name')}{field('sku','SKU')}{select('school_id','School',masters.schools)}{select('department_id','Department',masters.departments.filter((d:Row)=>d.school_id===+values.school_id))}{select('category_id','Category',masters.categories)}{select('supplier_id','Supplier',masters.suppliers)}{field('lead_days','Lead days','number')}{field('safety','Safety stock','number')}{field('reorder','Reorder level','number')}{field('minimum','Minimum order','number')}{field('price','Unit price','number')}</>}
 {['request','movement','order'].includes(form)&&select('item_id','Item',form==='request'?scopeItems:items,form!=='order'||!(values.lines?.length))}
 {['request','movement','order','receipt'].includes(form)&&field('quantity','Quantity','number',form!=='order'||!(values.lines?.length))}
 {form==='request'&&field('reason','Reason')}
 {form==='movement'&&<label>Type<select className="field" value={values.kind||''} required onChange={e=>change('kind',e.target.value)}><option value="">Select type</option><option>IN</option><option>OUT</option></select></label>}
 {form==='order'&&<>{select('supplier_id','Supplier',masters.suppliers)}{field('expected','Expected date','date')}<button type="button" className="secondary" onClick={()=>{if(values.item_id&&+values.quantity>0){setValues({...values,lines:[...(values.lines||[]),{item_id:+values.item_id,quantity:+values.quantity}],item_id:'',quantity:''})}}}>Add another line</button><div>{(values.lines||[]).map((l:Row,n:number)=><div key={n}>{itemName(l.item_id)} × {l.quantity} <button type="button" onClick={()=>change('lines',values.lines.filter((_:Row,i:number)=>i!==n))}>Remove</button></div>)}</div></>}
 {form==='user'&&<>{field('username','Username')}{field('email','Email','email')}{field('password','Temporary password','password')}<RoleSelect value={values.role||'Teacher'} onChange={v=>change('role',v)}/>{select('department_id','Department',masters.departments,false)}<label className="grid gap-1 text-sm font-medium">Access<select className="field" value={String(values.is_active)} onChange={e=>change('is_active',e.target.value)}><option value="true">Active</option><option value="false">Pending approval</option></select></label></>}
 {form==='user-edit'&&<><p className="text-sm text-slate-600">{values.username} · {values.email}</p><RoleSelect value={values.role} onChange={v=>change('role',v)}/>{select('department_id','Department',masters.departments,false)}<label className="grid gap-1 text-sm font-medium">Access<select className="field" value={String(values.is_active)} onChange={e=>change('is_active',e.target.value)}><option value="true">Active</option><option value="false">Inactive / pending</option></select></label></>}
 {form==='master'&&<><label>Record type<select disabled={!!values.id} className="field" value={values.kind} onChange={e=>change('kind',e.target.value)}>{Object.keys(masters).map(k=><option key={k}>{k}</option>)}</select></label>{field('name','Name')}{values.kind==='departments'&&select('school_id','School',masters.schools)}{values.kind==='suppliers'&&field('lead_days','Lead days','number')}</>}
 {form==='decision'&&<><p>{values.action} request #{values.request_id}</p>{field('comment','HOD comments','text',false)}</>}
 <button className="primary self-end" type="submit">Save record</button></form></section></div>}
 </div></main></div>
}
function App(){
 const [path,setPath]=useState(()=>window.location.pathname);
 const [user,setUser]=useState<AuthUser|null>(null);
 const [checkingSession,setCheckingSession]=useState(true);
 const [restoreError,setRestoreError]=useState('');
 useEffect(()=>{
  const syncPath=()=>setPath(window.location.pathname);
  window.addEventListener('popstate',syncPath);
  return ()=>window.removeEventListener('popstate',syncPath);
 },[]);
 useEffect(()=>{
  let active=true;
  api('/auth/me').then((account:AuthUser)=>{if(active)setUser(account)}).catch(error=>{
   if(active&&(!(error instanceof ApiError)||error.status!==401))setRestoreError(error instanceof Error?error.message:'Could not restore the sign-in session.');
  }).finally(()=>{if(active)setCheckingSession(false)});
  return ()=>{active=false};
 },[]);
 useEffect(()=>{
  const expire=()=>{setUser(null);setRestoreError('Your session expired. Please sign in again.');window.history.replaceState({},'','/login');setPath('/login')};
  window.addEventListener('auth:expired',expire);
  return ()=>window.removeEventListener('auth:expired',expire);
 },[]);
 useEffect(()=>{
  if(!user)return;
  const expectedPath='/workspace/'+user.role.toLowerCase();
  if(path!==expectedPath){
   window.history.replaceState({},'',expectedPath);
   setPath(expectedPath);
  }
 },[user,path]);
 function navigate(nextPath:string){
  window.history.pushState({},'',nextPath);
  setPath(nextPath);
 }
 async function signIn(identity:string,password:string,rememberMe:boolean){
  const result=await api('/auth/login',{identity,password,remember_me:rememberMe});
  const account=result.user as AuthUser;
  setUser(account);
  setRestoreError('');
  navigate('/workspace/'+account.role.toLowerCase());
 }
 async function register(username:string,email:string,password:string){
  await api('/auth/register',{username,email,password});
 }
 async function signOut(){
  await api('/auth/logout');
  setUser(null);
  setRestoreError('');
  navigate('/login');
 }
 if(checkingSession)return <main className="session-loading" aria-live="polite">Restoring your secure session…</main>;
 if(!user)return <><Login onLogin={signIn} onRegister={register}/>{restoreError&&<div className="session-error" role="alert">{restoreError}</div>}</>;
 return <><WorkspaceApp user={user} onLogout={async()=>{try{await signOut()}catch(error){setRestoreError(error instanceof Error?error.message:'Sign out failed. Please retry.')}}}/>{restoreError&&<div className="session-error" role="alert">{restoreError}</div>}</>;
}
createRoot(document.getElementById('root')!).render(<App/>);


