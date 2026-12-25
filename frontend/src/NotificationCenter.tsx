import {useEffect,useMemo,useState} from 'react';
import {api} from './api';
import type {AuthUser} from './auth';
import type {Forecast} from './forecastAnalytics';
import {buildNotices,type Notice,type NoticeCategory,type ReportRow} from './reporting';

type Data={items:ReportRow[];requests:ReportRow[];orders:ReportRow[];ledger:ReportRow[]};
export function useNotifications(user:AuthUser,{items,requests,orders,ledger}:Data){
 const storageKey='school-inventory:read:'+user.school_id+':'+user.id;
 const [read,setRead]=useState<Set<string>>(()=>{
  try{return new Set(JSON.parse(localStorage.getItem(storageKey)||'[]') as string[])}catch{return new Set()}
 });
 const [forecasts,setForecasts]=useState<Forecast[]>([]),[forecastError,setForecastError]=useState('');
 const [checkedAt,setCheckedAt]=useState(()=>new Date().toISOString());
 useEffect(()=>{
  setCheckedAt(new Date().toISOString());
  if(!['Administrator','HOD'].includes(user.role)||!user.school_id||!items.length)return;
  let active=true;
  const q=new URLSearchParams({school_id:String(user.school_id)});
  if(user.role==='HOD'&&user.department_id)q.set('department_id',String(user.department_id));
  api('/analytics?'+q.toString(),{}).then((data:Forecast[])=>{
   if(active){setForecasts(data);setForecastError('')}
  }).catch(e=>{if(active){setForecasts([]);setForecastError(String(e))}});
  return ()=>{active=false};
 },[user.role,user.school_id,user.department_id,items]);
 useEffect(()=>{
  try{localStorage.setItem(storageKey,JSON.stringify([...read]))}catch{/* Browser storage may be unavailable. */}
 },[read,storageKey]);
 const notices=useMemo(()=>buildNotices(user,items,requests,orders,ledger,forecasts,checkedAt),
  [user,items,requests,orders,ledger,forecasts,checkedAt]);
 function markRead(ids:string[]){setRead(old=>new Set([...old,...ids]))}
 function markUnread(id:string){setRead(old=>{const next=new Set(old);next.delete(id);return next})}
 return {notices,read,markRead,markUnread,forecastError,unread:notices.filter(n=>!read.has(n.id)).length};
}

export function NotificationBell({count,onClick}:{count:number;onClick:()=>void}){
 return <button className="secondary flex items-center gap-2" onClick={onClick} aria-label={`Notifications, ${count} unread`}>
  <svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
   <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 20h4"/>
  </svg><span>Notifications</span><span className="status-badge status-danger">{count}</span>
 </button>;
}

type CenterProps={notices:Notice[];read:Set<string>;markRead:(ids:string[])=>void;
 markUnread:(id:string)=>void;forecastError:string;navigate:(page:string)=>void};
export function NotificationCenter({notices,read,markRead,markUnread,forecastError,navigate}:CenterProps){
 const [category,setCategory]=useState(''),[unreadOnly,setUnreadOnly]=useState(false);
 const categories:NoticeCategory[]=['Stock','Forecast','Request','Procurement'];
 const visible=notices.filter(n=>(!category||n.category===category)&&(!unreadOnly||!read.has(n.id)));
 return <section className="panel">
  <div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="text-xl font-semibold">Notification centre</h2>
   <p className="text-sm text-slate-600">Alerts from your available workspace data. Read status is saved in this browser.</p></div>
   <button className="secondary" disabled={!visible.some(n=>!read.has(n.id))} onClick={()=>markRead(visible.map(n=>n.id))}>Mark visible as read</button>
  </div>
  <div className="my-4 flex flex-wrap items-end gap-3">
   <label className="grid gap-1 text-sm">Category<select className="field" value={category} onChange={e=>setCategory(e.target.value)}>
    <option value="">All categories</option>{categories.map(c=><option key={c}>{c}</option>)}</select></label>
   <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={unreadOnly} onChange={e=>setUnreadOnly(e.target.checked)}/> Unread only</label>
  </div>
  {forecastError&&<p role="alert" className="text-sm text-red-800">Forecast alerts could not be refreshed. {forecastError}</p>}
  {!visible.length?<p className="text-slate-600">No notifications match these filters.</p>:
   <ul className="grid gap-3">{visible.map(n=><li key={n.id} className={'rounded-lg border border-slate-200 p-3 '+(!read.has(n.id)?'bg-purple-50':'')}>
    <div className="flex flex-wrap items-center gap-2"><span className="status-badge">{n.category}</span>
     <strong>{n.title}</strong><span className="text-xs text-slate-600">{read.has(n.id)?'Read':'Unread'}</span></div>
    <p className="mt-1 text-sm">{n.description}</p>
    <p className="mt-1 text-xs text-slate-600">{n.related} · {n.timeLabel} · {n.timestamp?new Date(n.timestamp).toLocaleString():'Time unavailable'}</p>
    <div className="mt-2 flex flex-wrap gap-2"><button className="secondary" onClick={()=>read.has(n.id)?markUnread(n.id):markRead([n.id])}>{read.has(n.id)?'Mark unread':'Mark read'}</button>
     <button className="secondary" onClick={()=>{markRead([n.id]);navigate(n.page)}}>Open related page</button></div>
   </li>)}</ul>}
 </section>;
}
