import {hasEvidence,type Forecast} from './forecastAnalytics';
import type {ExportTable,ReportRow} from './reporting';
import {inDateRange} from './reporting';

export type ReportKind='stock'|'low'|'movements'|'consumption'|'trends'|'requests'|'issued'|
 'orders'|'suppliers'|'deliveries'|'forecast'|'reorder'|'shortage'|'underused';
export const reportLabels:Record<ReportKind,string>={
 stock:'Current stock',low:'Low-stock items',movements:'Stock movements',
 consumption:'Department consumption',trends:'Consumption trends',requests:'Resource requests',issued:'Issued quantities',
 orders:'Purchase orders',suppliers:'Supplier-wise purchases',deliveries:'Pending deliveries',
 forecast:'Demand and accuracy',reorder:'Reorder recommendations',shortage:'Predicted shortages',underused:'Underutilised inventory'
};
export const reportGroups:Record<string,ReportKind[]>={
 Inventory:['stock','low','movements'],Department:['consumption','trends','requests','issued'],
 Procurement:['orders','suppliers','deliveries'],AI:['forecast','reorder','shortage','underused']
};
export type ReportData={items:ReportRow[];departments:ReportRow[];suppliers:ReportRow[];
 requests:ReportRow[];orders:ReportRow[];ledger:ReportRow[];forecasts:Forecast[];
 consumption:{monthly:ReportRow[];departments:ReportRow[]};school:string;department:string;start:string;end:string};
export function makeReport(kind:ReportKind,d:ReportData):ExportTable{
 const item=(id:number)=>d.items.find(x=>x.id===id)?.name||'#'+id;
 const dept=(id:number)=>d.departments.find(x=>x.id===id)?.name||'#'+id;
 const supplier=(id:number)=>d.suppliers.find(x=>x.id===id)?.name||'#'+id;
 const itemMap=new Map(d.items.map(x=>[x.id,x]));
 const schoolMatches=(x:ReportRow)=>!d.school||x.school_id===+d.school;
 const departmentMatches=(x:ReportRow)=>!d.department||x.department_id===+d.department;
 const items=d.items.filter(schoolMatches);
 const requests=d.requests.filter(r=>schoolMatches(r)&&departmentMatches(r)&&inDateRange(r.created,d.start,d.end));
 const orders=d.orders.filter(r=>schoolMatches(r)&&inDateRange(r.order_date||r.created_at,d.start,d.end));
 const table=(headers:string[],rows:ExportTable['rows']):ExportTable=>({title:reportLabels[kind],headers,rows});
 switch(kind){
  case 'stock':case 'low':return table(['Item','School ID','On hand','Reserved','Available','Reorder level'],
   items.filter(i=>kind==='stock'||i.available<=i.reorder).map(i=>[i.name,i.school_id,i.on_hand,i.reserved,i.available,i.reorder]));
  case 'movements':return table(['Date','Item','Department','Type','Quantity','Reference'],
   d.ledger.filter(l=>schoolMatches(l)&&departmentMatches(l)&&inDateRange(l.timestamp,d.start,d.end))
    .map(l=>[l.timestamp,item(l.item_id),l.department_id?dept(l.department_id):'',l.kind,l.quantity,l.reference_type||'']));
  case 'consumption':return table(['Department','Issued units'],
   d.consumption.departments.map(r=>[dept(r.department_id),r.quantity]));
  case 'trends':return table(['Month','Movement type','Quantity'],
   d.consumption.monthly.map(r=>[r.month,r.kind,r.quantity]));
  case 'requests':return table(['Request','Department','Status','Requested date','Reason','Item','Requested','Issued'],
   requests.flatMap(r=>(r.items||[]).map((l:ReportRow)=>[r.id,dept(r.department_id),r.status,r.created||'',r.reason||'',item(l.item_id),l.requested_quantity,l.issued_quantity])));
  case 'issued':return table(['Request','Department','Item','Issued','Request date'],
   requests.flatMap(r=>(r.items||[]).filter((l:ReportRow)=>l.issued_quantity>0)
    .map((l:ReportRow)=>[r.id,dept(r.department_id),item(l.item_id),l.issued_quantity,r.created||''])));
  case 'orders':case 'deliveries':return table(['Order','Supplier','Status','Expected','Item','Ordered','Received','Pending'],
   orders.filter(o=>kind!=='deliveries'||['Confirmed','Partial'].includes(o.status))
    .flatMap(o=>(o.lines||[]).filter((l:ReportRow)=>kind==='orders'||l.quantity>l.received)
    .map((l:ReportRow)=>[o.id,supplier(o.supplier_id),o.status,o.expected||'',item(l.item_id),l.quantity,l.received,Math.max(0,l.quantity-l.received)])));
  case 'suppliers':{
   const groups=new Map<number,{orders:number;ordered:number;received:number}>();
   for(const o of orders.filter(o=>['Confirmed','Partial','Completed'].includes(o.status))){
    const g=groups.get(o.supplier_id)||{orders:0,ordered:0,received:0};
    g.orders++;
    for(const l of o.lines||[]){g.ordered+=Number(l.quantity);g.received+=Number(l.received)}
    groups.set(o.supplier_id,g);
   }
   return table(['Supplier','Orders','Ordered units','Received units'],[...groups].map(([id,g])=>[supplier(id),g.orders,g.ordered,g.received]));
  }
  default:{
   const forecasts=d.forecasts.filter(f=>{const i=itemMap.get(f.item_id);return i&&schoolMatches(i)});
   if(kind==='forecast')return table(['Item','Model','Monthly demand','MAE','WAPE','Limitations'],
    forecasts.map(f=>[item(f.item_id),f.model,f.monthly_demand,hasEvidence(f)?f.metrics[f.model]?.mae??null:null,hasEvidence(f)?f.metrics[f.model]?.wape??null:null,f.limitation]));
   if(kind==='underused')return table(['Item','On hand','Three-month consumption','Utilisation %','Reason'],
    forecasts.filter(f=>f.underutilised).map(f=>{
     const stock=Number(itemMap.get(f.item_id)?.on_hand||0),recent=f.history.slice(-3);
     const usage=recent.every(point=>point.actual!=null)
      ?recent.reduce((total,point)=>total+(point.actual??0),0):null;
     return [item(f.item_id),stock,usage,stock&&usage!=null?Math.round(10000*usage/stock)/100:null,f.underutilisation_reason];
    }));
   return table(['Item','Available','Lead demand','Safety stock','Incoming','Shortage','Reorder','MAE','Explanation'],
    forecasts.filter(f=>kind==='reorder'?f.quantity!=null&&f.quantity>0:f.shortage!=null&&f.shortage>0)
     .map(f=>[item(f.item_id),f.available,f.lead_demand,itemMap.get(f.item_id)?.safety??null,
      f.lead_incoming,f.shortage,f.quantity,hasEvidence(f)?f.forecast_error_mae:null,f.explanation]));
  }
 }
}
