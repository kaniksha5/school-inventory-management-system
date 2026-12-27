export type HistoryPoint = {month:string; actual:number|null; source?:'monthly_consumption'|'stock_ledger'|null};
export type Metric = {mae:number|null; wape:number|null};
export type Forecast = {
 item_id:number; department_id:number|null; model:string; metrics:Record<string,Metric>;
 monthly_demand:number|null; lead_demand:number|null; available:number; incoming:number;
 lead_incoming:number; shortage:number|null; quantity:number|null; period_days:number;
 underutilised:boolean; underutilisation_reason:string|null; forecast_error_mae:number|null;
 history:HistoryPoint[]; history_status:'sufficient'|'insufficient'; observed_months:number;
 required_months:number; missing_months:string[]; test_predictions:number[]; model_predictions:Record<string,number[]>;
 limitation:string; explanation:string; peak_month:string|null;
};
export type DepartmentForecast = {
 school_id:number; department_id:number; item_id:number; model:string;
 monthly_demand:number|null; metrics:Record<string,Metric>; history:HistoryPoint[];
 history_status:'sufficient'|'insufficient'; observed_months:number; required_months:number;
 missing_months:string[]; limitation:string;
};

export type ForecastMovement={month:string;item_id:number;kind:string;quantity:number};

function record(value:unknown):value is Record<string,unknown>{
 return typeof value==='object'&&value!==null&&!Array.isArray(value);
}

export function forecastResponses(
 [items,departments,consumption]:[PromiseSettledResult<unknown>,PromiseSettledResult<unknown>,PromiseSettledResult<unknown>]
){
 const result={forecasts:[] as Forecast[],departments:[] as DepartmentForecast[],
  movements:[] as ForecastMovement[],error:'',departmentError:'',movementError:''};
 if(items.status==='rejected')result.error=String(items.reason);
 else if(!Array.isArray(items.value)||!items.value.every(f=>record(f)&&
  typeof f.item_id==='number'&&Array.isArray(f.history)&&Array.isArray(f.test_predictions)&&
  record(f.metrics)&&record(f.model_predictions)&&Array.isArray(f.missing_months)))
  result.error='The forecast service returned an unexpected response.';
 else result.forecasts=items.value as Forecast[];
 if(departments.status==='rejected')result.departmentError=String(departments.reason);
 else if(!Array.isArray(departments.value)||!departments.value.every(d=>record(d)&&
  typeof d.department_id==='number'&&Array.isArray(d.history)))
  result.departmentError='The department forecast service returned an unexpected response.';
 else result.departments=departments.value as DepartmentForecast[];
 if(consumption.status==='rejected')result.movementError=String(consumption.reason);
 else if(!record(consumption.value)||!Array.isArray(consumption.value.movements)||
  !consumption.value.movements.every(m=>record(m)&&typeof m.item_id==='number'&&typeof m.month==='string'))
  result.movementError='The stock movement service returned an unexpected response.';
 else result.movements=consumption.value.movements as ForecastMovement[];
 return result;
}

export function hasEvidence(f:Forecast):boolean {
 return f.history_status==='sufficient'&&f.metrics[f.model]?.mae!=null;
}

export function accuracySummary(rows:Forecast[]){
 const eligible=rows.filter(f=>hasEvidence(f)&&f.metrics[f.model]?.mae!=null);
 if(!eligible.length)return {count:0,mae:null,wape:null};
 const error=eligible.reduce((sum,f)=>sum+(f.metrics[f.model].mae??0)*2,0);
 const actual=eligible.reduce((sum,f)=>sum+f.history.slice(10,12).reduce((n,p)=>n+Math.abs(p.actual??0),0),0);
 return {count:eligible.length,mae:error/(eligible.length*2),wape:actual?error/actual:null};
}

export function utilization(f:Forecast,stock:number){
 const recent=f.history.slice(-3);
 const consumption=recent.every(point=>point.actual!=null)
  ?recent.reduce((total,point)=>total+(point.actual??0),0):null;
 return {consumption,percent:stock>0&&consumption!=null?100*consumption/stock:null};
}

export type TrendPoint={month:string;actual:number|null|undefined;movingAverage:number|undefined;
 statsmodels:number|undefined;selectedForecast:number|null|undefined};

export type TrendForecast=Pick<Forecast,'history'|'model_predictions'|'test_predictions'|'monthly_demand'|'peak_month'>;

export function trendPoints(f:TrendForecast,months:number):TrendPoint[]{
 const rows:TrendPoint[]=f.history.map((p,i)=>({...p,
  movingAverage:i>=10?f.model_predictions['Moving average']?.[i-10]:undefined,
  statsmodels:i>=10?f.model_predictions['Exponential smoothing']?.[i-10]:undefined,
  selectedForecast:i>=10?f.test_predictions[i-10]:undefined
 }));
 if(!rows.length)return rows;
 const date=new Date(rows[rows.length-1].month+'-01T12:00:00Z');
 date.setUTCMonth(date.getUTCMonth()+1);
 return [...rows,{month:date.toISOString().slice(0,7),actual:undefined,
  movingAverage:undefined,statsmodels:undefined,selectedForecast:f.monthly_demand}].slice(-(months+1));
}

export function departmentPoints(rows:DepartmentForecast[],name:(id:number)=>string,months:number){
 const grouped=new Map<string,Record<string,string|number|undefined>>();
 for(const row of rows){
  for(const point of row.history.slice(-months)){
   const entry=grouped.get(point.month)??{month:point.month};
   const key=name(row.department_id);
   if(point.actual==null){
    if(!(key in entry))entry[key]=undefined;
   }else{
    entry[key]=Number(entry[key]||0)+point.actual;
   }
   grouped.set(point.month,entry);
  }
 }
 return [...grouped.values()].sort((a,b)=>String(a.month).localeCompare(String(b.month)));
}
