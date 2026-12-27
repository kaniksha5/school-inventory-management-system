import React,{useCallback,useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import AnalyticsDashboard from './AnalyticsDashboard';
import {NotificationBell,NotificationCenter,useNotifications} from './NotificationCenter';
import ReportsDashboard from './ReportsDashboard';
import Login from './Login';
import LandingPage from './LandingPage';
import RoleOverview from './RoleOverview';
import SidebarProfile from './SidebarProfile';
import BrandMark from './BrandMark';
import {requestLines} from './requestDraft';
import {api,ApiError} from './api';
import {workspacePathForRole} from './auth';
import type {AuthUser,RegistrationInput} from './auth';
import {clearEmailValidationMessage,setEmailValidationMessage} from './validation';
import {workspaceItems,workspaceRequests,type WorkspaceRole} from './workspace';
import './style.css';
import './theme.css';
type Row = Record<string,any>;
const pages=['Overview','Inventory','Requests','Procurement','Stock ledger','Forecasting','Reports','Directory','Users'];
const navIcons:Record<string,string>={
 Overview:'M3 10l9-7 9 7v10h-6v-6H9v6H3z',
 Inventory:'M3 7l9-4 9 4v10l-9 4-9-4z M3 7l9 4 9-4 M12 11v10',
 Requests:'M6 3h9l4 4v14H6z M14 3v5h5 M9 12h7 M9 16h7',
 Procurement:'M3 4h3l3 12h10l2-9H7 M10 20h.01 M18 20h.01',
 'Stock ledger':'M5 4h14v16H5z M9 8h6 M9 12h6 M9 16h6',
 Forecasting:'M3 19h18 M5 15l5-5 4 3 6-8',
 Reports:'M5 3h14v18H5z M8 8h8 M8 12h8 M8 16h5',
 Notifications:'M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9 M10 20h4',
 Directory:'M8 7a4 4 0 1 0 8 0 4 4 0 0 0-8 0 M4 21v-2a8 8 0 0 1 16 0v2',
 Users:'M16 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2 M9.5 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M20 8v6 M23 11h-6'
};
function NavIcon({page}:{page:string}){
 return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" className="nav-icon"><path d={navIcons[page]}/></svg>;
}
function RoleSelect({value,onChange}:{value:string;onChange:(value:string)=>void}){
 return <label className="grid gap-1 text-sm font-medium">Role<select className="field" value={value} onChange={e=>onChange(e.target.value)}>{(['Administrator','HOD','Teacher'] as WorkspaceRole[]).map(role=><option key={role}>{role}</option>)}</select></label>;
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
 const rolePages:Record<WorkspaceRole,string[]>={Administrator:pages,HOD:['Overview','Inventory','Requests','Procurement','Forecasting','Reports'],Teacher:['Overview','Inventory','Requests','Reports']};
 const [page,setPage]=useState('Overview'),[items,setItems]=useState<Row[]>([]),[masters,setMasters]=useState<Row>({schools:[],departments:[],categories:[],suppliers:[]}),[requests,setRequests]=useState<Row[]>([]),[orders,setOrders]=useState<Row[]>([]),[ledger,setLedger]=useState<Row[]>([]),[summary,setSummary]=useState<Row>({}),[users,setUsers]=useState<Row[]>([]),[error,setError]=useState(''),[notice,setNotice]=useState(''),[search,setSearch]=useState(''),[form,setForm]=useState(''),[values,setValues]=useState<Row>({}),[school,setSchool]=useState(''),[department,setDepartment]=useState('');
 const [lowOnly,setLowOnly]=useState(false);
 const [requestStatus,setRequestStatus]=useState('');
 const [requestError,setRequestError]=useState('');
 const [category,setCategory]=useState(''),[ledgerMore,setLedgerMore]=useState(false),[ledgerLoading,setLedgerLoading]=useState(false);
 const [loading,setLoading]=useState(true),[saving,setSaving]=useState(false),[formError,setFormError]=useState(''),[reconciliation,setReconciliation]=useState<Row[]|null>(null);
 const notifications=useNotifications(user,{items,requests,orders,ledger});
 const load=useCallback(async()=>{
  setLoading(true);
  setRequestError('');
  const endpoints=['/items','/masters','/requests','/orders','/summary',...(role!=='Teacher'?['/ledger']:[]),...(role==='Administrator'?['/users']:[])];
  const responses=await Promise.allSettled(endpoints.map(p=>api(p)));
  const failures:string[]=[];
  responses.forEach((result,index)=>{
   const path=endpoints[index];
   if(result.status==='rejected'){
    if(path==='/requests')setRequestError(String(result.reason));
    failures.push(path+': '+String(result.reason));return
   }
   const data=result.value;
   if(path==='/items')setItems(data);
   if(path==='/masters')setMasters(data);
   if(path==='/requests')setRequests(data);
   if(path==='/orders')setOrders(data);
   if(path==='/summary')setSummary(data);
   if(path==='/ledger'){setLedger(data);setLedgerMore(data.length===1000)}
   if(path==='/users')setUsers(data);
  });
  setError(failures.join(' · '));setLoading(false);
 },[role]);
 useEffect(()=>{void load()},[load]);
 useEffect(()=>{
  if(role==='Administrator'||!user.department_id||!masters.departments.length)return;
  const assigned=masters.departments.find((entry:Row)=>entry.id===user.department_id);
  if(assigned){setSchool(String(assigned.school_id));setDepartment(String(assigned.id))}
 },[role,user.department_id,masters.departments]);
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

 function open(f:string, v:Row={}){setForm(f);setValues(v);setFormError('');setError('');setNotice('')}
 function navigate(p:string,f?:string){
  setPage(p);setForm('');setNotice('');setSearch('');setCategory('');setLowOnly(false);
  setRequestStatus(p==='Requests'&&role==='HOD'?'Pending':'');setError('');
  if(f)open(f);
 }
 function change(k:string,v:any){setValues(old=>({...old,[k]:v,...(k==='school_id'?{department_id:'',category_id:'',supplier_id:'',item_id:'',lines:[]}:{})}))}
 const name=(id:any, list:Row[])=>list.find(x=>x.id===Number(id))?.name||'#'+id;
 const itemName=(id:any)=>name(id,items);
 const syntheticDemoServer=import.meta.env.DEV&&window.location.port==='5181';
 const isSyntheticDemoItem=(itemName:string)=>{
  const normalized=itemName.trim().toLowerCase();
  return normalized.startsWith('demo only')||normalized.includes('synthetic forecast item');
 };
 const scoped=role==='HOD'||role==='Teacher';
 const assigned=masters.departments.find((d:Row)=>d.id===user.department_id);
 const scopeItems=workspaceItems(items,role,scoped?String(assigned?.school_id||''):school)
  .filter(item=>syntheticDemoServer||!isSyntheticDemoItem(item.name));
 const scopeRequests=workspaceRequests(requests,role,String(user.department_id||''));
 const filtered=scopeItems.filter(i=>(!lowOnly||page!=='Inventory'||i.available<=i.reorder)&&(!school||i.school_id===+school)&&(!category||i.category_id===+category)&&(!search||[i.name,name(i.category_id,masters.categories)].join(' ').toLowerCase().includes(search.toLowerCase())));
 async function moreLedger(){setLedgerLoading(true);try{const next=await api('/ledger?limit=1000&offset='+ledger.length);setLedger(old=>[...old,...next.filter((r:Row)=>!old.some(x=>x.id===r.id))]);setLedgerMore(next.length===1000)}catch(e){setError(String(e))}finally{setLedgerLoading(false)}}
 async function action(path:string,data?:Row,method?:string){
  if(saving)return;
  setSaving(true);setFormError('');setError('');
  try{await api(path,data,method);setForm('');setNotice('Changes saved successfully.');setReconciliation(null);await load()}
  catch(e){if(form)setFormError(String(e));else setError(String(e))}
  finally{setSaving(false)}
 }
 async function reconcile(){
  setSaving(true);setError('');
  try{setReconciliation(await api('/reconciliation'))}catch(e){setError(String(e))}finally{setSaving(false)}
 }
 async function submit(e:React.FormEvent){e.preventDefault();
 if(form==='item'){
  const d={name:values.name,school_id:+values.school_id,category_id:+values.category_id,unit:values.unit,
   lead_days:+values.lead_days,safety:+values.safety,reorder:+values.reorder,minimum:+values.minimum,
   suppliers:values.suppliers||[]};
  await action(values.id?'/items/'+values.id:'/items',d,values.id?'PUT':'POST');return;
 }
 if(form==='request'){
  const {lines,error}=requestLines(values.lines||[],values.item_id,values.quantity,
   scopeItems.map(i=>({id:i.id,available:i.available,name:i.name})));
  if(error){setFormError(error);return}
  const reason=String(values.reason||'').trim();
  if(!reason){setFormError('Enter a reason for the request.');return}
  await action(values.id?'/requests/'+values.id:'/requests',{items:lines,reason},values.id?'PUT':'POST');return;
 }
 if(form==='request-quantity'){
  const quantity=Number(values.quantity);
  if(!Number.isInteger(quantity)||quantity<1){setFormError('Enter a positive whole quantity.');return}
  await action('/requests/'+values.request_id+'/items/'+values.item_id,{quantity},'PATCH');return;
 }
 if(form==='movement'){await action('/movements',{item_id:+values.item_id,quantity:+values.quantity,kind:values.kind,department_id:+values.department_id||null,notes:values.notes||null});return}
 if(form==='order'){
  const lines=[...(values.lines||[]),...(values.item_id&&+values.quantity>0?[{item_id:+values.item_id,quantity:+values.quantity}]:[])];
  if(!lines.length||new Set(lines.map(l=>l.item_id)).size!==lines.length){setFormError('Add at least one unique item with a positive quantity.');return}
  await action('/orders',{school_id:+values.school_id,supplier_id:+values.supplier_id,expected:values.expected,lines});return;
 }
 if(form==='master'){await action('/masters/'+values.kind+(values.id?'/'+values.id:''),{name:values.name,school_id:+values.school_id||null},values.id?'PUT':'POST');return}
 if(form==='decision'){await action('/requests/'+values.request_id+'/decision',{action:values.action});return}
 if(form==='receipt'){await action('/receipts',{line_id:+values.line_id,quantity:+values.quantity,notes:values.notes||null});return}
 if(form==='user'){const d:Row={...values,department_id:+values.department_id||null};delete d.id;await action('/users',d)}
 if(form==='user-edit'){await action('/users/'+values.id,{role:values.role,department_id:+values.department_id||null},'PATCH')}
 }
 function field(k:string,label:string,type='text',required=true){return <label className="grid gap-1 text-sm font-medium">{label}<input className="field" type={type} step={k==='price'?'any':undefined} required={required} min={type==='number'?(['quantity','minimum','lead_days'].includes(k)?1:0):undefined} max={k==='quantity'?values.max_quantity:undefined} minLength={k==='password'?12:undefined} maxLength={k==='password'?128:type==='email'?150:undefined} value={values[k]??''} onChange={e=>change(k,e.target.value)} onInvalid={type==='email'?e=>setEmailValidationMessage(e.currentTarget):undefined} onInput={type==='email'?e=>clearEmailValidationMessage(e.currentTarget):undefined}/></label>}
 function select(k:string,label:string,rows:Row[],required=true){return <label className="grid gap-1 text-sm font-medium">{label}<select required={required} className="field" value={values[k]??''} onChange={e=>change(k,e.target.value)}><option value="">Select {label.toLowerCase()}</option>{rows.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}</select></label>}
 const table=(heads:string[],rows:React.ReactNode[][])=><DataTable heads={heads} rows={rows}/>;
 const reconciliationTable=()=>table(
  ['School','Item','Ledger expected','On hand','Difference','Reserved','Expected reserved','Reserve difference','Status','Details'],
  (reconciliation||[]).map(r=>[
   name(r.school_id,masters.schools),itemName(r.item_id),r.expected_balance,r.recorded_balance,r.difference,
   r.reserved,r.expected_reserved,r.reserved_difference,r.status,
   (r.error_details||[]).join(' ')||'No discrepancies detected'
  ])
 );
 const badge=(s:string)=><span className={'status-badge '+(['Rejected','High','OUT'].includes(s)?'status-danger':['Pending','Partial','Underutilised'].includes(s)?'status-warning':'status-positive')}>{s}</span>;
 return <div className="min-h-screen md:flex">
 <aside className="workspace-sidebar">
  <div className="sidebar-brand"><span className="brand-mark"><BrandMark/></span><div><strong>School Inventory</strong><small>Resource planning</small></div></div>
  <div className="sidebar-caption">WORKSPACE</div>
  <nav aria-label="Main navigation" className="sidebar-nav">
   {[...rolePages[role],'Notifications'].map(p=><button key={p} aria-current={page===p?'page':undefined} onClick={()=>navigate(p)} className={'nav-button '+(page===p?'nav-active':'')}><NavIcon page={p}/><span>{p==='Overview'?'Home':p==='Inventory'?'Inventory Stock':p==='Forecasting'?'Analytics & Planning':p}</span></button>)}
  </nav>
  <SidebarProfile user={user} onLogout={onLogout}/>
 </aside>
 <main className="min-w-0 flex-1"><header className="border-b border-slate-200 bg-white px-6 py-4 flex flex-wrap items-center justify-between gap-3"><span className="text-sm font-semibold text-slate-500">Resource management / {page==='Overview'?'Home':page==='Inventory'?'Inventory Stock':page==='Forecasting'?'Analytics & Planning':page}</span><div className="flex items-center gap-3"><NotificationBell count={notifications.unread} onClick={()=>setPage('Notifications')}/></div></header>
 <div className="workspace-content mx-auto max-w-7xl p-5 lg:p-9 grid gap-6"><div className="page-heading"><h1 className="mt-1 text-3xl font-bold">{page==='Overview'?'Inventory overview':page==='Inventory'?'Inventory Stock':page==='Forecasting'?'Analytics & Planning':page}</h1><p className="mt-1 text-slate-500">Manage school resources, procurement and demand planning.</p></div>
 {loading&&<p role="status" className="panel">Loading workspace data…</p>}
 {error&&<div role="alert" className="rounded-lg bg-red-50 p-3 text-red-800">{error}</div>}{notice&&<div role="status" className="rounded-lg bg-teal-50 p-3 text-teal-800">{notice}</div>}
 {(!scoped&&page==='Inventory')&&<div className="flex flex-wrap gap-3"><input className="field" placeholder="Search inventory" value={search} onChange={e=>setSearch(e.target.value)}/><select className="field" value={school} onChange={e=>{setSchool(e.target.value);setDepartment('')}}><option value="">All schools</option>{masters.schools.map((r:Row)=><option key={r.id} value={r.id}>{r.name}</option>)}</select><select className="field" value={department} onChange={e=>setDepartment(e.target.value)}><option value="">All departments</option>{masters.departments.filter((d:Row)=>!school||d.school_id===+school).map((r:Row)=><option key={r.id} value={r.id}>{r.name}</option>)}</select></div>}
 {page==='Overview'&&role==='Administrator'&&<><div className="grid grid-cols-2 lg:grid-cols-4 gap-4">{[['Total items',summary.items],['On-hand units',items.reduce((n,i)=>n+Number(i.on_hand||0),0)],['Available units',summary.available],['Reserved units',items.reduce((n,i)=>n+Number(i.reserved||0),0)],['Low stock',summary.low],['Pending requests',summary.pending],['Active orders',summary.orders]].map(([k,v])=><div className="panel metric-card" key={k}><div className="text-sm text-slate-500">{k}</div><div className={'mt-2 text-3xl font-bold '+(k==='Low stock'&&Number(v)>0?'text-red-700':'brand-text')}>{v??'—'}</div></div>)}</div><section className="panel"><h2 className="mb-3 text-xl font-semibold">Stock alerts</h2>{table(['Item','School','Available','Reorder level'],filtered.filter(i=>i.available<=i.reorder).map(i=>[i.name,name(i.school_id,masters.schools),i.available,i.reorder]))}</section></>}
 {page==='Overview'&&<RoleOverview role={role} items={scopeItems} requests={scopeRequests} ledger={ledger} loading={loading} api={api} school={school} department={department} teacher={teacher} navigate={navigate}/>}
 {page==='Inventory'&&<div className="flex flex-wrap items-center gap-3"><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={lowOnly} onChange={e=>setLowOnly(e.target.checked)}/> Low stock only</label><select className="field" aria-label="Filter category" value={category} onChange={e=>setCategory(e.target.value)}><option value="">All categories</option>{masters.categories.map((c:Row)=><option key={c.id} value={c.id}>{c.name}</option>)}</select>{scoped&&<input className="field" placeholder="Search inventory" value={search} onChange={e=>setSearch(e.target.value)}/>}</div>}
 {page==='Inventory'&&<section className="panel">
  <div className="mb-4 flex justify-between">
   <h2 className="text-xl font-semibold">Inventory items</h2>
   <div className="flex flex-wrap gap-2">
   {role==='Administrator'&&<>
    <button className="secondary" onClick={()=>open('movement',{kind:'IN'})}>Stock in</button>
    <button className="secondary" onClick={()=>open('movement',{kind:'OUT'})}>Stock out</button>
    <button className="secondary" onClick={()=>setPage('Stock ledger')}>Movement history</button>
   </>}
   {['Administrator','HOD'].includes(role)&&<button className="primary" onClick={()=>open('item',{lead_days:14,safety:5,reorder:10,minimum:1,school_id:assigned?.school_id||school||''})}>Add item</button>}
   </div>
  </div>
  {table(['Item','School','Category','Suppliers','On hand','Available','Reserved','Stock status','Actions'],filtered.map(i=>[
   i.name,name(i.school_id,masters.schools),name(i.category_id,masters.categories),
    (i.suppliers||[]).map((link:Row)=>`${name(link.supplier_id,masters.suppliers)} · ${link.unit_price}`).join(', ')||'—',
   i.on_hand,i.available,i.reserved,i.available<=i.reorder?badge('Low stock'):badge('In stock'),
   ['Administrator','HOD'].includes(role)?<div className="flex gap-2">
    <button className="secondary" onClick={()=>open('item',i)}>Edit</button>
    {role==='Administrator'&&<button className="secondary danger-button" disabled={saving} onClick={()=>{if(window.confirm('Delete this unused item?'))void action('/items/'+i.id,undefined,'DELETE')}}>Delete</button>}
   </div>:'—'
  ]))}
 {reconciliation&&<div className="mt-5"><h3 className="font-semibold">Inventory reconciliation</h3>{reconciliationTable()}</div>}
 </section>}
 {page==='Requests'&&<section className="panel"><div className="mb-4 flex flex-wrap items-center justify-between gap-3"><h2 className="text-xl font-semibold">{role==='HOD'?'Department requests':role==='Teacher'?'My request history':'Resource requests'}</h2>{role==='Teacher'&&<button className="primary" onClick={()=>open('request')}>Submit request</button>}</div>
 <div className="mb-4 flex flex-wrap items-end gap-3">
  <label className="grid gap-1 text-sm">Request status<select className="field" value={requestStatus} onChange={e=>setRequestStatus(e.target.value)}>
   <option value="">All statuses</option>{['Pending','Approved','Rejected','Issued'].map(s=><option key={s}>{s}</option>)}
  </select></label>
  <button className="secondary" disabled={loading} onClick={()=>void load()}>Refresh requests</button>
 </div>
 {loading?<p role="status">Loading requests…</p>:requestError?<p role="alert" className="text-red-700">Could not load requests. {requestError}</p>:<>
 {!scopeRequests.filter(r=>!requestStatus||r.status===requestStatus).length&&<p className="text-sm text-slate-600">
  {requestStatus?'No requests match this status.':role==='Teacher'?'You have not submitted any requests yet.':'No resource requests to display.'}
 </p>}
 {!!scopeRequests.filter(r=>!requestStatus||r.status===requestStatus).length&&table(
 ['Request','Requester','Item','Requested','Reserved','Issued','Reason','Status','Actions'],
 scopeRequests.filter(r=>!requestStatus||r.status===requestStatus).flatMap(r=>(r.items||[]).map((l:Row)=>[
  <div>#{r.id}{r.created&&<div className="text-xs text-slate-500">{new Date(r.created).toLocaleDateString()}</div>}</div>,
  users.find(u=>u.id===r.requested_by)?.username||'#'+r.requested_by,
  itemName(l.item_id),l.requested_quantity,
  r.status==='Approved'?Math.max(0,l.requested_quantity-l.issued_quantity):0,l.issued_quantity,
  r.reason,badge(r.status),<div className="flex flex-wrap gap-2">{role==='Teacher'&&r.status==='Pending'&&<>
   <button className="secondary" disabled={saving} aria-label={'Edit '+itemName(l.item_id)}
    onClick={()=>open('request-quantity',{request_id:r.id,item_id:l.item_id,quantity:l.requested_quantity})}>Edit item</button>
   <button className="secondary danger-button" disabled={saving} onClick={()=>{
    if(window.confirm('Delete the entire pending request, including all its items? This cannot be undone.'))void action('/requests/'+r.id,undefined,'DELETE');
   }}>Delete request</button></>}{(role==='HOD'&&r.status==='Pending'?['Approve','Reject']:role==='Administrator'&&r.status==='Approved'?['Issue']:[]).map(a=>
   <button className={'secondary '+(a==='Reject'?'danger-button':'')} key={a} disabled={saving} onClick={()=>open('decision',{request_id:r.id,action:a})}>{a} request</button>)}</div>
 ])))}</>}</section>}
 {page==='Procurement'&&<section className="panel"><div className="mb-4 flex justify-between"><h2 className="text-xl font-semibold">Purchase orders</h2>{role==='Administrator'&&<button className="primary" onClick={()=>open('order',{school_id:school||''})}>Create order</button>}</div>
 {table(['Order','Supplier','Expected','Status','Lines','Actions'],orders.map(o=>['PO-'+o.id,name(o.supplier_id,masters.suppliers),o.expected,badge(o.status),
  <div>{(o.lines||[]).map((l:Row)=><div className="py-1" key={l.id}>{itemName(l.item_id)} · Ordered {l.quantity} · Received {l.received} · Pending {l.pending??Math.max(0,l.quantity-l.received)}
   {['Confirmed','Partial'].includes(o.status)&&l.pending>0&&role==='Administrator'&&<button className="secondary" onClick={()=>open('receipt',{line_id:l.id,quantity:l.pending,max_quantity:l.pending})}>Receive</button>}</div>)}</div>,
  o.status==='Pending'&&['HOD','Administrator'].includes(role)?<button className="secondary" disabled={saving} onClick={()=>action('/orders/'+o.id+'/approve',{},'POST')}>Approve</button>:'—'
 ]))}
 <h3 className="mt-5 font-semibold">Recent receipt movements</h3>
 <p className="text-sm text-slate-600">Receipt entries from the loaded stock ledger.</p>
 {table(['Date','Receipt','Item','Quantity'],ledger.filter(l=>l.kind==='IN'&&l.reference_type==='receipt').map(l=>[
  l.timestamp?new Date(l.timestamp).toLocaleDateString():'—',l.reference_id?'#'+l.reference_id:'—',itemName(l.item_id),l.quantity
 ]))}
 {ledgerMore&&<button className="secondary mt-3" disabled={ledgerLoading} onClick={moreLedger}>Load earlier ledger entries</button>}
 </section>}
 {page==='Stock ledger'&&<section className="panel"><div className="mb-4 flex flex-wrap justify-between gap-2"><h2 className="text-xl font-semibold">Stock transactions</h2><div className="flex gap-2">{role==='Administrator'&&<>
 <button className="secondary" disabled={saving} onClick={reconcile}>Reconcile inventory</button>
 <button className="primary" onClick={()=>open('movement')}>Record movement</button></>}</div></div>
 {table(['Date','Item','Type','Quantity','Recorded by'],ledger.map(l=>[l.timestamp?new Date(l.timestamp).toLocaleDateString():'—',itemName(l.item_id),badge(l.kind),l.quantity,l.user_id?'#'+l.user_id:'—']))}
 {ledgerMore&&<button className="secondary mt-4" disabled={ledgerLoading} onClick={moreLedger}>Load earlier entries</button>}
 {reconciliation&&<div className="mt-4"><h3 className="font-semibold">Inventory reconciliation</h3>{reconciliationTable()}</div>}
 </section>}
 {page==='Notifications'&&<NotificationCenter {...notifications} navigate={navigate}/>}
 {page==='Reports'&&<ReportsDashboard user={user} items={scopeItems} schools={masters.schools}
  departments={masters.departments} suppliers={masters.suppliers} requests={requests} orders={orders}/>}
 {page==='Forecasting'&&<AnalyticsDashboard user={user} schools={masters.schools}
  departments={masters.departments} items={items.map(i=>({id:i.id,name:i.name,school_id:i.school_id,
   safety:i.safety,on_hand:i.on_hand,reserved:i.reserved,available:i.available}))}/>}
 {page==='Directory'&&<section className="panel"><div className="mb-4 flex justify-between"><h2 className="text-xl font-semibold">School directory</h2><button className="primary" onClick={()=>open('master',{kind:'schools'})}>Add record</button></div>{Object.entries(masters).map(([k,rs])=><div className="mb-5" key={k}><h3 className="capitalize font-semibold">{k}</h3>{table(['Name','ID','Actions'],(rs as Row[]).map(r=>[r.name,r.id,<div className="flex gap-2"><button className="secondary" onClick={()=>open('master',{...r,kind:k})}>Edit</button>{k!=='schools'&&<button className="secondary danger-button" disabled={saving} onClick={()=>{const label=k.replace(/ies$/,'y').replace(/s$/,'');if(window.confirm(`Delete this ${label}?`))void action(`/masters/${k}/${r.id}`,undefined,'DELETE')}}>Delete</button>}</div>]))}</div>)}</section>}
 {page==='Users'&&<section className="panel"><div className="mb-4 flex flex-wrap items-center justify-between gap-3"><div><h2 className="text-xl font-semibold">User accounts</h2><p className="mt-1 text-sm text-slate-500">Accounts are school-scoped; HOD and Teacher accounts need a department.</p></div><button className="primary" onClick={()=>open('user',{role:'Teacher',is_active:true,school_id:school||''})}>Add user</button></div>{table(['Name','Email','Role','Department','Access','Actions'],users.map(account=>[account.username,account.email,account.role,account.department_id?name(account.department_id,masters.departments):'—','Active',<button className="secondary" onClick={()=>open('user-edit',{...account})}>Manage</button>]))}</section>}
 {form&&<div className="dialog-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)setForm('')}}>
 <section id="record-dialog" className={'record-dialog'+(form==='request'?' request-dialog':'')} role="dialog" aria-modal="true" aria-labelledby="record-dialog-title">
 <div className="dialog-header"><div><p className="dialog-eyebrow">School inventory</p><h2 id="record-dialog-title" className="text-xl font-semibold capitalize">{form==='request-quantity'?'Edit item':form==='request'&&values.id?'Edit request':form==='master'?'Directory record':form==='decision'?'Review request':form}</h2></div><button className="secondary" aria-label="Close dialog" onClick={()=>setForm('')}>Close</button></div>
 <form onSubmit={submit} className={'record-form'+(['request','request-quantity'].includes(form)?' request-form':'')}>
 {form==='request-quantity'&&<>
  <div><span className="text-sm text-slate-600">Item</span><p className="font-semibold">{itemName(values.item_id)}</p></div>
  {field('quantity','Requested quantity','number')}
 </>}
 {form==='item'&&<>{field('name','Item name')}
 {select('school_id','School',masters.schools)}{select('category_id','Category',masters.categories.filter((c:Row)=>c.school_id===+values.school_id))}
 {field('unit','Unit')}{field('lead_days','Lead days','number')}{field('safety','Safety stock','number')}{field('reorder','Reorder level','number')}{field('minimum','Minimum order','number')}
 <label className="grid gap-1 text-sm font-medium">Supplier<select className="field" value={values.supplier_id||''} onChange={e=>change('supplier_id',e.target.value)}><option value="">Select supplier</option>{masters.suppliers.filter((r:Row)=>r.school_id===+values.school_id).map((r:Row)=><option key={r.id} value={r.id}>{r.name}</option>)}</select></label>
 {field('unit_price','Unit price','number',false)}
 <button type="button" className="secondary" onClick={()=>{
  const supplierId=Number(values.supplier_id),price=Number(values.unit_price);
  if(!Number.isInteger(supplierId)||supplierId<1||!Number.isFinite(price)||price<0){setFormError('Select a supplier and enter a non-negative unit price.');return}
  if((values.suppliers||[]).some((link:Row)=>link.supplier_id===supplierId)){setFormError('This supplier is already linked to the item.');return}
  setFormError('');setValues({...values,suppliers:[...(values.suppliers||[]),{supplier_id:supplierId,unit_price:price}],supplier_id:'',unit_price:''});
 }}>Link supplier</button>
 <div>{(values.suppliers||[]).map((link:Row,index:number)=><div className="flex items-center justify-between gap-2" key={link.supplier_id}>{name(link.supplier_id,masters.suppliers)} · {link.unit_price}<button type="button" className="secondary" onClick={()=>setValues({...values,suppliers:values.suppliers.filter((_:Row,i:number)=>i!==index)})}>Remove</button></div>)}</div>
 </>}
 {form==='request'&&<>
 <section className="request-items-editor">
  <h3>Requested items</h3>
  <p className="request-help">{values.id?'Edit the items already in this request.':'Choose items and quantities for this request.'}</p>
  {(values.lines||[]).map((line:Row,index:number)=><div className={'request-line'+(values.lines.length===1&&values.id?' request-line-single':'')} key={index}>
   <label>Item {index+1}<select className="field" value={line.item_id} required onChange={e=>
    change('lines',values.lines.map((l:Row,i:number)=>i===index?{...l,item_id:Number(e.target.value)}:l))}>
    {scopeItems.map(item=><option key={item.id} value={item.id}>{item.name} · {item.available} available</option>)}
   </select></label>
   <label>Quantity<input className="field" type="number" min="1" step="1" required value={line.quantity}
    onChange={e=>change('lines',values.lines.map((l:Row,i:number)=>i===index?{...l,quantity:Number(e.target.value)}:l))}/></label>
   {(!values.id||values.lines.length>1)&&<button type="button" className="secondary danger-button" onClick={()=>change('lines',values.lines.filter((_:Row,i:number)=>i!==index))}>Remove</button>}
  </div>)}
  {!values.id&&<div className="request-line request-draft">
   {select('item_id',(values.lines?.length||0)>0?'Add item':'Item',scopeItems.map(i=>({...i,name:`${i.name} · ${i.available} available`})),!values.lines?.length)}
   {field('quantity','Quantity','number',!values.lines?.length)}
   <button type="button" className="secondary" onClick={()=>{
    if(!values.item_id||!Number.isInteger(+values.quantity)||+values.quantity<=0){setFormError('Select an item and enter a positive whole quantity.');return}
    if(values.lines?.some((l:Row)=>l.item_id===+values.item_id)){setFormError('This item is already added.');return}
    setFormError('');setValues({...values,lines:[...(values.lines||[]),{item_id:+values.item_id,quantity:+values.quantity}],item_id:'',quantity:''});
   }}>Add item</button>
  </div>}
  {values.item_id&&Number(values.quantity)>Number(scopeItems.find(i=>i.id===+values.item_id)?.available)&&
   <p className="text-sm text-amber-800">Requested quantity exceeds current availability. Approval requires enough available stock.</p>}
 </section>
 <label className="request-reason">Reason<textarea className="field" required value={values.reason??''}
  placeholder="Explain why these resources are needed" onChange={e=>change('reason',e.target.value)}/></label>
 </>}
 {['movement','order'].includes(form)&&<>
 {form==='order'&&<>{select('school_id','School',masters.schools)}
 {select('supplier_id','Supplier',masters.suppliers.filter((r:Row)=>r.school_id===+values.school_id))}{field('expected','Expected date','date')}</>}
 {select('item_id','Item',form==='order'?items.filter(i=>i.school_id===+values.school_id):items,form==='movement'||!(values.lines?.length))}
 {field('quantity','Quantity','number',form==='movement'||!(values.lines?.length))}
 {form==='order'&&<>
 <button type="button" className="secondary" onClick={()=>{
  if(!values.item_id||!Number.isInteger(+values.quantity)||+values.quantity<=0){setFormError('Select an item and enter a positive whole quantity.');return}
  if(values.lines?.some((l:Row)=>l.item_id===+values.item_id)){setFormError('This item is already added.');return}
  setFormError('');setValues({...values,lines:[...(values.lines||[]),{item_id:+values.item_id,quantity:+values.quantity}],item_id:'',quantity:''});
 }}>Add another item</button>
 <div>{(values.lines||[]).map((l:Row,n:number)=><div key={n} className="flex flex-wrap items-center gap-2 py-1">
  <span>{itemName(l.item_id)}</span>
  <span>× {l.quantity}</span>
  <button type="button" className="secondary" onClick={()=>change('lines',values.lines.filter((_:Row,i:number)=>i!==n))}>Remove</button>
 </div>)}</div></>}
 </>}
 {form==='movement'&&<><label>Type<select className="field" value={values.kind||''} required onChange={e=>change('kind',e.target.value)}><option value="">Select type</option><option>IN</option><option>OUT</option></select></label>
 {select('department_id','Department',masters.departments.filter((d:Row)=>d.school_id===items.find(i=>i.id===+values.item_id)?.school_id),false)}{field('notes','Notes','text',false)}</>}
 {form==='receipt'&&<>{field('quantity','Received quantity','number')}{field('notes','Notes','text',false)}</>}
 {form==='user'&&<>{field('username','Full name')}{field('email','Email','email')}{field('password','Temporary password','password')}{select('school_id','School',masters.schools)}<RoleSelect value={values.role||'Teacher'} onChange={v=>change('role',v)}/>{select('department_id','Department',masters.departments.filter((d:Row)=>d.school_id===+values.school_id),false)}</>}
 {form==='user-edit'&&<><p className="text-sm text-slate-600">{values.username} · {values.email}</p><RoleSelect value={values.role} onChange={v=>change('role',v)}/>{select('department_id','Department',masters.departments.filter((d:Row)=>d.school_id===values.school_id),false)}</>}
 {form==='master'&&<><label>Record type<select disabled={!!values.id} className="field" value={values.kind} onChange={e=>change('kind',e.target.value)}>{Object.keys(masters).map(k=><option key={k}>{k}</option>)}</select></label>{field('name','Name')}{values.kind!=='schools'&&select('school_id','School',masters.schools)}</>}
 {form==='decision'&&<div className="grid gap-2">
  <p>Confirm {values.action.toLowerCase()} for request #{values.request_id}.</p>
  {(requests.find(r=>r.id===values.request_id)?.items||[]).map((line:Row)=>{
   const item=items.find(i=>i.id===line.item_id);
   return <div key={line.id} className="text-sm">{item?.name||'#'+line.item_id} · {line.requested_quantity} requested · {item?.available??'Unknown'} available</div>;
  })}
  {values.action==='Approve'&&<p className="text-sm text-slate-600">Approval reserves stock if sufficient quantities are still available.</p>}
 </div>}
 {formError&&<p role="alert" className="text-red-700">{formError}</p>}
 <button className="primary self-end" type="submit" disabled={saving}>{saving?'Saving…':form==='request-quantity'||(form==='request'&&values.id)?'Save changes':'Save record'}</button></form></section></div>}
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
  const expectedPath=workspacePathForRole(user.role);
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
  navigate(workspacePathForRole(account.role));
 }
 async function register(input:RegistrationInput){
  await api('/auth/register',input);
 }
 async function signOut(){
  await api('/auth/logout',{},'POST');
  setUser(null);
  setRestoreError('');
  navigate('/');
 }
 if(checkingSession)return <main className="session-loading" aria-live="polite">Restoring your secure session…</main>;
 if(!user&&path==='/')return <LandingPage navigate={navigate}/>;
 if(!user)return <><Login key={path==='/signup'?'signup':'login'} initialRegistering={path==='/signup'} onLogin={signIn} onRegister={register}/>{restoreError&&<div className="session-error" role="alert">{restoreError}</div>}</>;
 return <><WorkspaceApp user={user} onLogout={async()=>{try{await signOut()}catch(error){setRestoreError(error instanceof Error?error.message:'Sign out failed. Please retry.')}}}/>{restoreError&&<div className="session-error" role="alert">{restoreError}</div>}</>;
}
createRoot(document.getElementById('root')!).render(<App/>);


