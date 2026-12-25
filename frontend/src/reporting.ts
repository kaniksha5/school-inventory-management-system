import type {AuthUser} from './auth';
import type {Forecast} from './forecastAnalytics';

export type ReportRow=Record<string,any>;
export type NoticeCategory='Stock'|'Forecast'|'Request'|'Procurement';
export type Notice={id:string;title:string;description:string;category:NoticeCategory;
 timestamp:string;timeLabel:string;related:string;page:string};

export function buildNotices(user:AuthUser,items:ReportRow[],requests:ReportRow[],orders:ReportRow[],
 ledger:ReportRow[],forecasts:Forecast[],checkedAt:string):Notice[]{
 const result:Notice[]=[];
 const school=Number(user.school_id);
 if(!school)return result;
 const schoolItems=items.filter(i=>i.school_id===school);
 const names=new Map(schoolItems.map(i=>[i.id,String(i.name)]));
 const schoolRequests=requests.filter(r=>r.school_id===school);
 const relevant=new Set(schoolRequests.filter(r=>r.requested_by===user.id)
  .flatMap(r=>(r.items||[]).map((l:ReportRow)=>l.item_id)));
 const add=(n:Notice)=>result.push(n);
 for(const i of schoolItems){
  if(user.role==='Teacher'&&!relevant.has(i.id))continue;
  if(Number(i.available)<=Number(i.reorder))add({
   id:'stock:'+i.id+':'+i.available+':'+i.reorder,title:'Low stock · '+i.name,
   description:`${i.available} available against a reorder threshold of ${i.reorder}.`,
   category:'Stock',timestamp:checkedAt,timeLabel:'Checked',related:'Item #'+i.id,page:'Inventory'
  });
 }
 for(const f of forecasts){
  if(!names.has(f.item_id))continue;
  if(f.shortage!=null&&f.shortage>0)add({id:'shortage:'+f.item_id+':'+f.shortage,title:'Predicted shortage · '+names.get(f.item_id),
   description:`${f.shortage} units may be short within ${f.period_days} days. Review the forecast before ordering.`,
   category:'Forecast',timestamp:checkedAt,timeLabel:'Calculated',related:'Item #'+f.item_id,page:'Forecasting'});
  if(user.role==='Administrator'&&f.underutilised)add({id:'underused:'+f.item_id+':'+f.underutilisation_reason,
   title:'Underutilised · '+names.get(f.item_id),description:f.underutilisation_reason||'Review recent consumption.',
   category:'Forecast',timestamp:checkedAt,timeLabel:'Calculated',related:'Item #'+f.item_id,page:'Forecasting'});
 }
 for(const r of schoolRequests){
  if(user.role==='HOD'&&r.department_id===user.department_id&&r.status==='Pending'){
   add({id:'request:'+r.id+':pending',title:'Request awaiting approval',description:r.reason||'A resource request is pending.',
    category:'Request',timestamp:r.created,timeLabel:'Requested',related:'Request #'+r.id,page:'Requests'});
  }
  if(user.role==='Teacher'&&r.requested_by===user.id&&['Approved','Rejected','Issued'].includes(r.status)){
   add({id:'request:'+r.id+':'+r.status,title:'Request '+String(r.status).toLowerCase(),
    description:r.reason||'Your resource request status changed.',category:'Request',
    timestamp:r.approved_at||r.created,timeLabel:r.approved_at?'Decision recorded':'Requested',
    related:'Request #'+r.id,page:'Requests'});
  }
 }
 if(user.role==='Administrator'||user.role==='HOD'){
  for(const o of orders.filter(o=>o.school_id===school&&['Confirmed','Partial','Completed'].includes(o.status))){
   add({id:'order:'+o.id+':'+o.status,title:'Purchase order · '+o.status,
    description:'Order #'+o.id+' is '+String(o.status).toLowerCase()+'.',category:'Procurement',
    timestamp:o.created_at||o.order_date,timeLabel:'Order created',related:'PO #'+o.id,page:'Procurement'});
  }
 }
 if(user.role==='Administrator'){
  for(const l of ledger.filter(l=>l.school_id===school&&l.kind==='IN'&&l.reference_type==='receipt')){
   add({id:'receipt:'+l.id,title:'Delivery received',description:`${l.quantity} units received for ${names.get(l.item_id)||'item #'+l.item_id}.`,
    category:'Procurement',timestamp:l.timestamp,timeLabel:'Received',related:l.reference_id?'Receipt #'+l.reference_id:'Ledger #'+l.id,page:'Procurement'});
  }
 }
 return result.sort((a,b)=>(Date.parse(b.timestamp)||0)-(Date.parse(a.timestamp)||0));
}

export function inDateRange(value:unknown,start:string,end:string):boolean{
 if(!start&&!end)return true;
 if(typeof value!=='string'||!/^\d{4}-\d{2}-\d{2}/.test(value))return false;
 const date=value.slice(0,10);
 return (!start||date>=start)&&(!end||date<=end);
}

export type ExportTable={title:string;headers:string[];rows:(string|number|null)[][]};
export function csvText(table:ExportTable):string{
 const escape=(v:string|number|null)=>{
  const value=String(v??'');
  const safe=typeof v==='string'&&/^\s*[=+\-@]/.test(value)?"'"+value:value;
  return '"'+safe.replace(/"/g,'""')+'"';
 };
 return [table.headers,...table.rows].map(row=>row.map(escape).join(',')).join('\r\n');
}

export function downloadCsv(table:ExportTable){
 const url=URL.createObjectURL(new Blob(['\uFEFF',csvText(table)],{type:'text/csv;charset=utf-8'}));
 const link=document.createElement('a');
 link.href=url;link.download=table.title.toLowerCase().replace(/[^a-z0-9]+/g,'-')+'.csv';
 link.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);
}
