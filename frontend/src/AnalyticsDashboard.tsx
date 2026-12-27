import {useEffect,useMemo,useState} from 'react';
import {
 Area,Bar,BarChart,CartesianGrid,ComposedChart,Legend,Line,ResponsiveContainer,
 Tooltip,XAxis,YAxis,RadialBarChart,RadialBar,PolarAngleAxis,ScatterChart,Scatter
} from 'recharts';
import {api} from './api';
import type {AuthUser} from './auth';
import ForecastJob from './ForecastJob';
import {
 accuracySummary,departmentPoints,forecastResponses,hasEvidence,trendPoints,utilization,
 type DepartmentForecast,type Forecast,type ForecastMovement,type TrendForecast
} from './forecastAnalytics';

type School={id:number;name:string};
type Department=School & {school_id:number};
type Item={id:number;name:string;school_id:number;safety:number;on_hand:number;reserved:number;available:number};
type Props={user:AuthUser;schools:School[];departments:Department[];items:Item[]};
type Filters={school:string;department:string;item:string;start:string;end:string};

const number=(n:number|null|undefined)=>n==null||!Number.isFinite(n)?'N/A':n.toLocaleString(undefined,{maximumFractionDigits:2});
const percent=(n:number|null|undefined)=>n==null||!Number.isFinite(n)?'N/A':(n*100).toFixed(1)+'%';
const isDemoForecastItem=(name:string)=>{
 const normalized=name.trim().toLowerCase();
 return normalized.startsWith('demo only')||normalized.includes('synthetic forecast item');
};
const chartColors=['#0b57d0','#b06000','#188038','#c5221f','#6750a4','#007b83'];

function ChartFrame({children,height}:{children:React.ReactNode;height?:number}){
 return <div className="h-72 min-w-0" style={height?{height}:undefined}><ResponsiveContainer width="100%" height="100%">{children as React.ReactElement}</ResponsiveContainer></div>;
}

function InventoryItemTick({x=0,y=0,payload}:{x?:number;y?:number;payload?:{value?:string}}){
 const words=String(payload?.value||'').split(/\s+/).filter(Boolean);
 const lines:string[]=[];let line='';
 for(const word of words){
  if(line&&`${line} ${word}`.length>8){lines.push(line);line=word;}else line=line?`${line} ${word}`:word;
 }
 if(line)lines.push(line);
 return <g transform={`translate(${x},${y})`}><text textAnchor="middle" fill="#596579" fontSize={11}>
  {lines.map((part,index)=><tspan key={`${index}-${part}`} x="0" dy={index===0?13:14}>{part}</tspan>)}
 </text></g>;
}

function MetricDotChart({data,metric,color}:{data:{model:string;mae:number|null;wape:number|null}[];
 metric:'mae'|'wape';color:string}){
 const points=data.flatMap(row=>row[metric]==null?[]:[{model:row.model,value:row[metric]}]);
 const format=(value:number)=>metric==='wape'?percent(value):number(value);
 if(!points.length)return <p className="text-sm text-slate-600">Metric unavailable.</p>;
 return <ChartFrame height={200}><ScatterChart margin={{top:16,right:28,bottom:12,left:0}}>
  <CartesianGrid strokeDasharray="3 3"/>
  <XAxis type="number" dataKey="value" name={metric.toUpperCase()} domain={[0,'auto']} tickFormatter={format}/>
  <YAxis type="category" dataKey="model" width={135} tick={{fontSize:11}}/>
  <Tooltip cursor={false} formatter={value=>format(Number(value))}/>
  <Scatter data={points} name={metric.toUpperCase()} fill={color}/>
 </ScatterChart></ChartFrame>;
}

function TrendChart({forecast,months,synthetic=false}:{forecast:TrendForecast;months:number;synthetic?:boolean}){
 const points=trendPoints(forecast,months);
 return <ChartFrame><ComposedChart data={points}>
  <CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="month" tick={{fontSize:11}}/><YAxis/><Tooltip/><Legend/>
  <Area dataKey="actual" name={synthetic?'Synthetic consumption':'Historical consumption'} stroke={chartColors[0]} fill="var(--brand-tint)"/>
  <Line dataKey="movingAverage" name="Moving average · holdout" stroke={chartColors[1]} strokeWidth={2}/>
  <Line dataKey="statsmodels" name="Exponential smoothing · holdout" stroke={chartColors[2]} strokeWidth={2}/>
  <Line dataKey="selectedForecast" name="Selected model · holdout and next period" stroke={chartColors[0]} strokeWidth={3}/>
 </ComposedChart></ChartFrame>;
}

function DataGrid({headers,children}:{headers:string[];children:React.ReactNode}){
 return <div className="overflow-x-auto"><table className="w-full text-sm">
  <thead><tr>{headers.map(h=><th key={h} scope="col" className="text-left whitespace-nowrap p-2">{h}</th>)}</tr></thead>
  <tbody>{children}</tbody>
 </table></div>;
}

export default function AnalyticsDashboard({user,schools,departments,items}:Props){
 const administrator=user.role==='Administrator';
 const initial:Filters={school:administrator?'':String(user.school_id||''),
  department:administrator?'':String(user.department_id||''),item:'',start:'',end:''};
 const [draft,setDraft]=useState<Filters>(initial),[filters,setFilters]=useState<Filters>(initial);
 const [months,setMonths]=useState(12),[selected,setSelected]=useState('');
 const [forecasts,setForecasts]=useState<Forecast[]>([]),[departmentData,setDepartmentData]=useState<DepartmentForecast[]>([]);
 const [movementRows,setMovementRows]=useState<ForecastMovement[]>([]);
 const [loading,setLoading]=useState(true),[error,setError]=useState(''),[departmentError,setDepartmentError]=useState(''),[movementError,setMovementError]=useState('');
 const [reload,setReload]=useState(0);
 const itemMap=useMemo(()=>new Map(items.map(i=>[i.id,i])),[items]);
 const departmentName=(id:number)=>departments.find(d=>d.id===id)?.name||'#'+id;
 const itemName=(id:number)=>itemMap.get(id)?.name||'#'+id;
 const isSyntheticDemoServer=import.meta.env.DEV&&window.location.port==='5181';
 const availableItems=items.filter(i=>(!draft.school||i.school_id===+draft.school)&&
  (isSyntheticDemoServer||!isDemoForecastItem(i.name)));
 const availableDepartments=departments.filter(d=>!draft.school||d.school_id===+draft.school);

 useEffect(()=>{
  if(!administrator&&(!filters.school||!filters.department)){
   setLoading(false);setError('Your workspace needs a school and department assignment.');return;
  }
  let active=true;
  const query=new URLSearchParams();
  if(filters.school)query.set('school_id',filters.school);
  if(filters.department)query.set('department_id',filters.department);
  if(filters.item)query.set('item_id',filters.item);
  const suffix=query.size?'?'+query.toString():'';
  const consumptionQuery=new URLSearchParams(query);
  if(filters.start)consumptionQuery.set('start',filters.start);
  if(filters.end)consumptionQuery.set('end',filters.end);
  const consumptionSuffix=consumptionQuery.size?'?'+consumptionQuery.toString():'';
  setLoading(true);setError('');setDepartmentError('');setMovementError('');
  setForecasts([]);setDepartmentData([]);setMovementRows([]);
  void Promise.allSettled([
   api('/analytics'+suffix,{}),
   api('/analytics/departments'+suffix),
   api('/consumption'+consumptionSuffix)
  ]).then(responses=>{
   if(!active)return;
   const result=forecastResponses(responses);
   setForecasts(result.forecasts);setDepartmentData(result.departments);setMovementRows(result.movements);
   setError(result.error);setDepartmentError(result.departmentError);setMovementError(result.movementError);
   setLoading(false);
  });
  return ()=>{active=false};
 },[filters,reload,administrator]);

 const visible=forecasts.filter(f=>{
  const item=itemMap.get(f.item_id);
  return !!item&&(isSyntheticDemoServer||!isDemoForecastItem(item.name))&&
   (!filters.school||item.school_id===+filters.school)&&(!filters.item||f.item_id===+filters.item);
 });
 const current=visible.find(f=>String(f.item_id)===selected)||visible[0];
 const accuracy=accuracySummary(visible);
 const shortages=visible.filter(f=>f.shortage!=null&&f.shortage>0);
 const reorder=visible.filter(f=>f.quantity!=null&&f.quantity>0);
 const underused=visible.filter(f=>f.underutilised);
 const insufficient=visible.filter(f=>f.history_status==='insufficient');
 const movementHistory=useMemo(()=>{
  const totals=new Map<string,{month:string;IN:number;OUT:number}>();
  if(current){
   for(const row of movementRows.filter(entry=>entry.item_id===current.item_id)){
    const point=totals.get(row.month)||{month:row.month,IN:0,OUT:0};
    if(row.kind==='IN'||row.kind==='OUT')point[row.kind]+=Number(row.quantity||0);
    totals.set(row.month,point);
   }
  }
  return [...totals.values()].sort((a,b)=>a.month.localeCompare(b.month)).slice(-months);
 },[movementRows,current,months]);
 const deptRows=departmentData.filter(d=>(!filters.school||d.school_id===+filters.school)&&
  (!filters.department||d.department_id===+filters.department)&&(!filters.item||d.item_id===+filters.item));
 const inDateRange=(month:string)=>
  (!filters.start||month>=filters.start.slice(0,7))&&(!filters.end||month<=filters.end.slice(0,7));
 const departmentChart=departmentPoints(deptRows,id=>departmentName(id)+' (#'+id+')',months)
  .filter(point=>inDateRange(String(point.month)));
 const departmentKeys=Array.from(new Set(deptRows.map(d=>departmentName(d.department_id)+' (#'+d.department_id+')')));
 const departmentTotals=Array.from(deptRows.reduce((totals,row)=>{
  const total=totals.get(row.department_id)||{name:departmentName(row.department_id),quantity:0};
  for(const point of row.history){if(point.actual!=null&&inDateRange(point.month))total.quantity+=point.actual}
  totals.set(row.department_id,total);return totals;
 },new Map<number,{name:string;quantity:number}>()).values()).sort((a,b)=>b.quantity-a.quantity);
 const inventoryStatus=items.filter(item=>(!filters.school||item.school_id===+filters.school)&&
  (!filters.item||item.id===+filters.item)).map(item=>({name:item.name,
   onHand:item.on_hand,reserved:item.reserved,available:item.available})).sort((a,b)=>b.onHand-a.onHand);
 const shortageChart=visible.filter(f=>(f.shortage||0)>0||(f.quantity||0)>0).map(f=>({
  name:itemName(f.item_id),available:f.available,safety:itemMap.get(f.item_id)?.safety??0,
  reorder:f.quantity??0,shortage:f.shortage??0,
 })).sort((a,b)=>b.shortage-a.shortage||b.reorder-a.reorder).slice(0,12);
 const utilizationChart=underused.map(f=>({name:itemName(f.item_id),
  percent:utilization(f,itemMap.get(f.item_id)?.on_hand??0).percent??0,
  consumption:utilization(f,itemMap.get(f.item_id)?.on_hand??0).consumption??0,
  onHand:itemMap.get(f.item_id)?.on_hand??0})).sort((a,b)=>a.percent-b.percent).slice(0,12);
 const modelMetrics=current?Object.entries(current.metrics).map(([model,metric])=>({model,mae:metric.mae,wape:metric.wape})):[];
 const reliable=current?hasEvidence(current):false;
 const comparison=current?current.history.slice(10,12).map((p,i)=>({
  month:p.month,actual:p.actual,movingAverage:current.model_predictions['Moving average']?.[i],
  statsmodels:current.model_predictions['Exponential smoothing']?.[i]
 })):[];
 const cards=[['Items analysed',visible.length],['Predicted shortages',shortages.length],
  ['Reorder needed',reorder.length],['Underutilised',underused.length],
  ['Insufficient history',insufficient.length],['Holdout WAPE',percent(accuracy.wape)]];

 return <div className="grid gap-6">
  <section className="panel">
   <h2 className="text-xl font-semibold">Analytics and Predictive Planning</h2>
   {import.meta.env.DEV&&['localhost','127.0.0.1'].includes(window.location.hostname)&&
    (window.location.port==='5181'?
     <p className="mt-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
      <strong>Synthetic demo.</strong> Forecasts on this server use the separate test database.
     </p>:<p className="mt-2 text-sm text-slate-600">
      Need sample forecasts? <a className="underline" href="http://localhost:5181/" target="_blank" rel="noreferrer">Open the separate synthetic demo</a>.
     </p>)}
   <p className="mt-1 text-sm text-slate-600">Explore demand, model performance and stock recommendations from the existing forecasting service.</p>
   <form className="mt-4 flex flex-wrap items-end gap-3" onSubmit={e=>{e.preventDefault();setSelected('');setFilters({...draft});setReload(n=>n+1)}}>
    <label className="grid gap-1 text-sm">School
    <select className="field" value={draft.school} disabled={!administrator} onChange={e=>setDraft({...draft,school:e.target.value,department:'',item:''})}>
      <option value="">All schools</option>{schools.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}
     </select></label>
    <label className="grid gap-1 text-sm">Department
     <select className="field" value={draft.department} disabled={!administrator} onChange={e=>{
      const d=departments.find(x=>x.id===+e.target.value);
      setDraft({...draft,school:d?String(d.school_id):draft.school,department:e.target.value,item:''});
     }}>
      <option value="">All departments</option>{availableDepartments.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}
     </select></label>
    <label className="grid gap-1 text-sm">Item
     <select className="field" value={draft.item} onChange={e=>setDraft({...draft,item:e.target.value})}>
      <option value="">All items</option>{availableItems.map(i=><option key={i.id} value={i.id}>{i.name} · #{i.id}</option>)}
     </select></label>
    <label className="grid gap-1 text-sm">Chart history
     <select className="field" value={months} onChange={e=>setMonths(+e.target.value)}>
      <option value={12}>12 months</option><option value={6}>6 months</option><option value={3}>3 months</option>
     </select></label>
    <label className="grid gap-1 text-sm">From<input className="field" type="date" value={draft.start} onChange={e=>setDraft({...draft,start:e.target.value})}/></label>
    <label className="grid gap-1 text-sm">Through<input className="field" type="date" value={draft.end} onChange={e=>setDraft({...draft,end:e.target.value})}/></label>
    <button className="primary" disabled={loading||!!(draft.start&&draft.end&&draft.start>draft.end)} type="submit">{loading?'Calculating…':'Apply filters'}</button>
   </form>
   {draft.start&&draft.end&&draft.start>draft.end&&<p role="alert" className="mt-2 text-sm text-red-700">The end date must be on or after the start date.</p>}
   {administrator&&<div className="mt-4"><ForecastJob api={api}/></div>}
  </section>
  {loading&&<p role="status" className="panel">Calculating forecasts…</p>}
  {error&&<p role="alert" className="panel text-red-800">{error} <button className="secondary" onClick={()=>setReload(n=>n+1)}>Retry</button></p>}
  {!loading&&!error&&<>
   <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
    {cards.map(([label,value])=><div className="panel metric-card" key={label}><p className="text-sm text-slate-600">{label}</p>
     <p className={'mt-2 text-2xl font-bold '+(label==='Predicted shortages'&&shortages.length?'text-red-700':'brand-text')}>{value}</p></div>)}
   </div>
   {!visible.length&&<p className="panel">No forecasts match these filters.</p>}
   {!!visible.length&&<section className="panel">
    <h3 className="text-xl font-semibold">Forecast evaluation by item</h3>
    <p className="mb-3 text-sm text-slate-600">One row per item. Compare both models on the final two holdout months.</p>
    <DataGrid headers={['Item','Moving average MAE','Moving average WAPE','Exponential smoothing MAE','Exponential smoothing WAPE','Next monthly demand','History']}>
     {visible.map(f=>{
      const moving=f.metrics['Moving average'];
      const exponential=f.metrics['Exponential smoothing'];
      return <tr key={f.item_id}>
       <td className="p-2">{itemName(f.item_id)}</td>
       <td>{moving?number(moving.mae):'Unavailable'}</td><td>{moving?percent(moving.wape):'Unavailable'}</td>
       <td>{exponential?number(exponential.mae):'Unavailable'}</td><td>{exponential?percent(exponential.wape):'Unavailable'}</td>
       <td>{number(f.monthly_demand)}</td><td>{f.observed_months}/{f.required_months} months</td>
      </tr>;
     })}
    </DataGrid>
   </section>}
   {current&&<><section className="panel">
    <h3 className="text-xl font-semibold">Item demand trends</h3>
    <label className="mt-3 grid max-w-md gap-1 text-sm">Chart item
     <select className="field" value={current.item_id} onChange={e=>setSelected(e.target.value)}>
      {visible.map(f=><option key={f.item_id} value={f.item_id}>{itemName(f.item_id)}</option>)}
     </select></label>
    <p className="mb-2 text-sm text-slate-600">School-recorded consumption and forecasts for the selected item.</p>
    {current.observed_months>0?<TrendChart forecast={current} months={months}/>:
     <p role="status" className="rounded-lg border border-dashed p-4 text-sm">No recorded consumption for this item in the available period.</p>}
   </section>
   <section className="panel">
    <h3 className="text-xl font-semibold">Live forecast evaluation · {itemName(current.item_id)}</h3>
    <p className="text-sm text-slate-600">Observed peak {current.peak_month||'unavailable'}. A single year does not establish repeatable seasonality.</p>
    <p className="mt-2 text-sm">{current.limitation}</p>
    {current.history_status==='insufficient'&&<p role="alert" className="mt-2 text-sm text-amber-800">Only {current.observed_months} of {current.required_months} months have recorded consumption or stock-out evidence. Missing months: {current.missing_months.join(', ')||'none'}. No forecast or reorder recommendation is generated until history is complete.</p>}
    <h4 className="mt-5 font-semibold">Model comparison</h4>
    <p className="mb-3 text-sm text-slate-600">Holdout MAE measures error in units. WAPE measures absolute error as a percentage of actual demand. Lower is better for both.</p>
    <DataGrid headers={['Model','MAE (units)','WAPE (%)']}>
     {Object.entries(current.metrics).length?Object.entries(current.metrics).map(([model,m])=><tr key={model}>
      <td className="p-2">{model}</td><td>{number(m.mae)}</td><td>{percent(m.wape)}</td>
     </tr>):['Moving average','Exponential smoothing'].map(model=><tr key={model}>
      <td className="p-2">{model}</td><td>Unavailable</td><td>Unavailable</td>
     </tr>)}
    </DataGrid>
    {reliable&&<p className="text-sm text-slate-600">Selected model · {current.model}. Training {current.history[0]?.month} to {current.history[9]?.month}. Testing {current.history[10]?.month} to {current.history[11]?.month}.</p>}
    {current.history_status==='insufficient'&&<p className="text-sm text-slate-600">The chronological 10-month training and 2-month testing split is withheld until all 12 months are observed.</p>}
    {reliable?<><ChartFrame><BarChart data={comparison}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="month" label={{value:'Month',position:'insideBottom',offset:-5}}/><YAxis label={{value:'Units consumed',angle:-90,position:'insideLeft'}}/><Tooltip/><Legend/>
     <Bar dataKey="actual" name="Actual" fill={chartColors[0]}/><Bar dataKey="movingAverage" name="Moving average" fill={chartColors[1]}/>
     <Bar dataKey="statsmodels" name="Exponential smoothing" fill={chartColors[2]}/></BarChart></ChartFrame>
     <div className="mt-4 grid gap-4 lg:grid-cols-2">
      <section><h4 className="mb-2 font-semibold">Holdout MAE by model</h4><p className="text-xs text-slate-600">Mean absolute error in units · lower is better</p><MetricDotChart data={modelMetrics} metric="mae" color={chartColors[1]}/></section>
      <section><h4 className="mb-2 font-semibold">Holdout WAPE by model</h4><p className="text-xs text-slate-600">Weighted absolute percentage error · lower is better</p><MetricDotChart data={modelMetrics} metric="wape" color={chartColors[4]}/></section>
     </div>
     </>
     :<p className="text-sm text-amber-800">Model accuracy is not reported for this item because the history is insufficient.</p>}
   </section></>}
   <section className="panel"><h3 className="text-xl font-semibold">Historical stock-in and stock-out</h3>
    <p className="mb-3 text-sm text-slate-600">Ledger movement totals for {current?itemName(current.item_id):'the selected item'}, grouped by month. Demand history uses monthly consumption records, with ledger issues as fallback when a monthly record is absent.</p>
    {movementError?<p role="alert">{movementError} <button className="secondary" onClick={()=>setReload(n=>n+1)}>Retry</button></p>:movementHistory.length?<ChartFrame><BarChart data={movementHistory}>
     <CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="month" tick={{fontSize:11}} label={{value:'Month',position:'insideBottom',offset:-5}}/><YAxis label={{value:'Units moved',angle:-90,position:'insideLeft'}}/><Tooltip/><Legend/>
     <Bar dataKey="IN" name="Stock in" fill={chartColors[2]}/><Bar dataKey="OUT" name="Stock out" fill={chartColors[3]}/>
    </BarChart></ChartFrame>:<p className="text-sm text-slate-600">No stock movements are recorded for this item.</p>}
   </section>
   <section className="panel"><h3 className="text-xl font-semibold">Department consumption patterns</h3>
    {departmentError?<p role="alert">{departmentError} <button className="secondary" onClick={()=>setReload(n=>n+1)}>Retry</button></p>:departmentChart.length?<ChartFrame><ComposedChart data={departmentChart} margin={{top:12,right:16,bottom:22,left:12}}>
     <CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="month" tick={{fontSize:11}}/><YAxis label={{value:'Units consumed',angle:-90,position:'insideLeft'}}/><Tooltip/><Legend verticalAlign="bottom" height={36}/>
     {departmentKeys.map((key,i)=>departmentKeys.length===1
      ?<Bar key={key} dataKey={key} fill={chartColors[i%chartColors.length]} maxBarSize={36} radius={[4,4,0,0]}/>
      :<Line key={key} dataKey={key} stroke={chartColors[i%chartColors.length]} dot={false}/>)}
    </ComposedChart></ChartFrame>:<p className="text-sm text-slate-600">No department consumption history for these filters.</p>}
    {departmentError?null:departmentTotals.length>1?<><h4 className="mt-5 mb-2 font-semibold">Total by department for returned history</h4><ChartFrame height={Math.max(260,departmentTotals.length*48+72)}><BarChart data={departmentTotals} layout="vertical" margin={{left:8,right:20,top:8,bottom:12}}><CartesianGrid strokeDasharray="3 3"/><XAxis type="number" height={44} label={{value:'Units consumed',position:'insideBottom',offset:0}}/><YAxis type="category" dataKey="name" width={130} tick={{fontSize:12}}/><Tooltip/><Bar dataKey="quantity" name="Consumption" fill={chartColors[0]} maxBarSize={32}/></BarChart></ChartFrame></>:null}
   </section>
   <section className="panel"><h3 className="text-xl font-semibold">Inventory stock status</h3>
    <p className="mt-1 text-sm text-slate-600">On-hand, reserved and available units for the six items with the most stock.</p>
    {loading?<p role="status">Loading inventory balances…</p>:inventoryStatus.length?<ChartFrame height={390}><BarChart data={inventoryStatus.slice(0,6)} margin={{top:10,right:18,bottom:8}} barCategoryGap="20%">
     <CartesianGrid strokeDasharray="3 3" vertical={false}/>
     <XAxis dataKey="name" interval={0} height={66} tick={<InventoryItemTick/>} tickLine={false} axisLine={{stroke:'#cbd5e1'}}/>
     <YAxis tick={{fontSize:12}} width={48} allowDecimals={false} label={{value:'Units',angle:-90,position:'insideLeft',offset:4}}/>
     <Tooltip formatter={value=>[number(Number(value)),'Units']}/>
     <Legend verticalAlign="bottom" height={38} iconType="circle" wrapperStyle={{paddingTop:8}}/>
     <Bar dataKey="onHand" name="On hand" fill={chartColors[0]} maxBarSize={30} radius={[4,4,0,0]}/>
     <Bar dataKey="reserved" name="Reserved" fill={chartColors[3]} maxBarSize={30} radius={[4,4,0,0]}/>
     <Bar dataKey="available" name="Available" fill={chartColors[2]} maxBarSize={30} radius={[4,4,0,0]}/>
    </BarChart></ChartFrame>:<p className="text-sm text-slate-600">No inventory items match these filters.</p>}
   </section>
   <section className="panel"><h3 className="text-xl font-semibold">Shortages and reorder recommendations</h3>
    <p className="text-sm text-slate-600">Recommendations use lead-time demand plus safety stock, less available stock and confirmed incoming deliveries within lead time. Minimum order sizes apply.</p>
    {shortageChart.length?<div className="mt-4"><h4 className="mb-2 font-semibold">Items requiring attention</h4><ChartFrame><BarChart data={shortageChart} margin={{bottom:35}}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="name" angle={-20} textAnchor="end" interval={0} height={60}/><YAxis label={{value:'Units',angle:-90,position:'insideLeft'}}/><Tooltip/><Legend/><Bar dataKey="available" name="Available stock" fill={chartColors[2]}/><Bar dataKey="safety" name="Safety stock" fill={chartColors[1]}/><Bar dataKey="reorder" name="Recommended reorder" fill={chartColors[3]}/></BarChart></ChartFrame></div>:<p className="mt-3 text-sm text-slate-600">No items currently have a shortage or reorder recommendation.</p>}
    {visible.length?<DataGrid headers={['Item','Available','Lead demand','Safety stock','Incoming','Shortage','Reorder','Holdout MAE']}>
     {visible.map(f=><tr key={f.item_id} className={f.shortage!=null&&f.shortage>0?'bg-red-50 text-red-900':''}>
      <td className="p-2">{itemName(f.item_id)}{f.shortage!=null&&f.shortage>0&&<span className="ml-2 status-badge status-danger">Attention</span>}</td>
      <td>{number(f.available)}</td><td>{number(f.lead_demand)}</td><td>{number(itemMap.get(f.item_id)?.safety)}</td>
      <td>{number(f.lead_incoming)}</td><td>{number(f.shortage)}</td><td>{number(f.quantity)}</td>
      <td>{hasEvidence(f)?number(f.forecast_error_mae):'Insufficient history'}</td></tr>)}
    </DataGrid>:<p>No recommendations available.</p>}
   </section>
   <section className="panel"><h3 className="text-xl font-semibold">Underutilised inventory</h3>
    <p className="text-sm text-slate-600">Items flagged by the service when consumption in the last three historical months is below 20% of on-hand stock.</p>
    {utilizationChart.length?<div className="mt-4">
     <h4 className="mb-2 font-semibold">Three-month stock utilisation</h4>
     <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {utilizationChart.map((entry,index)=><div key={index} className="rounded-xl border border-slate-200 p-3 text-center">
       <h5 className="font-semibold">{entry.name}</h5>
       <div className="relative mx-auto h-40 max-w-48" role="img" aria-label={entry.name+' utilisation '+entry.percent.toFixed(1)+' percent'}>
        <ResponsiveContainer width="100%" height="100%">
         <RadialBarChart data={[entry]} startAngle={90} endAngle={-270} innerRadius="65%" outerRadius="90%">
          <PolarAngleAxis type="number" domain={[0,100]} tick={false} axisLine={false}/>
          <RadialBar dataKey="percent" fill={chartColors[3]} background={{fill:'#e2e8f0'}} cornerRadius={6}/>
         </RadialBarChart>
        </ResponsiveContainer>
        <span className="pointer-events-none absolute inset-0 flex items-center justify-center text-xl font-bold text-red-700">{entry.percent.toFixed(1)}%</span>
       </div>
       <p className="text-sm text-slate-600">{entry.consumption} units used · 20% threshold</p>
      </div>)}
     </div>
    </div>:null}
    {underused.length?<DataGrid headers={['Item','On hand','3-month consumption','Utilisation','Reason']}>
     {underused.map(f=>{const stock=itemMap.get(f.item_id)?.on_hand??0;const usage=utilization(f,stock);
      return <tr key={f.item_id}><td className="p-2">{itemName(f.item_id)}</td><td>{number(stock)}</td>
       <td>{number(usage.consumption)}</td><td>{usage.percent==null?'N/A':usage.percent.toFixed(1)+'%'}</td>
       <td>{f.underutilisation_reason||'Below 20% of stock held'}</td></tr>})}
    </DataGrid>:<p className="text-sm text-slate-600">No items flagged for these filters.</p>}
   </section>
  </>}
 </div>;
}
