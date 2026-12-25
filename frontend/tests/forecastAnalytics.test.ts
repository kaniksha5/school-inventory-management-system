import {describe,it,expect} from 'vitest';
import {accuracySummary,forecastResponses,hasEvidence,trendPoints,utilization,departmentPoints,type Forecast,type DepartmentForecast} from '../src/forecastAnalytics';

const forecast:Forecast={
 item_id:1,department_id:null,model:'Moving average',
 metrics:{'Moving average':{mae:2,wape:.2}},monthly_demand:5,lead_demand:2,
 available:10,incoming:0,lead_incoming:0,shortage:0,quantity:0,period_days:14,
 underutilised:false,underutilisation_reason:null,forecast_error_mae:2,
 history:Array.from({length:12},(_,i)=>({month:'2025-'+String(i+1).padStart(2,'0'),actual:5})),
 history_status:'sufficient',observed_months:12,required_months:12,missing_months:[],
 test_predictions:[4,4],model_predictions:{'Moving average':[4,4]},limitation:'',
 explanation:'',peak_month:'2025-01'
};
describe('forecast display calculations',()=>{
 it('accepts valid responses and preserves independent service failures',()=>{
  const result=forecastResponses([
   {status:'fulfilled',value:[forecast]},
   {status:'rejected',reason:new Error('Department service unavailable')},
   {status:'fulfilled',value:{movements:[]}}
  ]);
  expect(result.forecasts).toEqual([forecast]);
  expect(result.error).toBe('');
  expect(result.departmentError).toContain('Department service unavailable');
  expect(result.movementError).toBe('');
 });
 it('reports invalid payloads and rejected forecast requests',()=>{
  const invalid=forecastResponses([
   {status:'fulfilled',value:{items:[]}},
   {status:'fulfilled',value:null},
   {status:'fulfilled',value:{}}
  ]);
  expect(invalid.error).toContain('unexpected response');
  expect(invalid.departmentError).toContain('unexpected response');
  expect(invalid.movementError).toContain('unexpected response');
  const failed=forecastResponses([
   {status:'rejected',reason:'Unavailable'},
   {status:'fulfilled',value:[]},
   {status:'fulfilled',value:{movements:[]}}
  ]);
  expect(failed.error).toBe('Unavailable');
 });
 it('calculates holdout errors only for complete histories',()=>{
  expect(hasEvidence(forecast)).toBe(true);
  expect(accuracySummary([forecast])).toEqual({count:1,mae:2,wape:.4});
  const incomplete={...forecast,history_status:'insufficient' as const,
   missing_months:['2025-06'],observed_months:11,
   history:forecast.history.map((point,index)=>index===5?{...point,actual:null,source:null}:point)};
  expect(hasEvidence(incomplete)).toBe(false);
  expect(accuracySummary([incomplete]).count).toBe(0);
  expect(utilization(incomplete,100)).toEqual({consumption:15,percent:15});
 });
 it('labels next period and calculates stock utilisation without dividing by zero',()=>{
  expect(trendPoints(forecast,3).at(-1)).toMatchObject({month:'2026-01',selectedForecast:5});
  expect(utilization(forecast,100)).toEqual({consumption:15,percent:15});
  expect(utilization(forecast,0).percent).toBeNull();
 });
 it('aggregates department histories',()=>{
  const row:DepartmentForecast={school_id:1,department_id:2,item_id:1,model:'Moving average',
   monthly_demand:5,metrics:{},history:forecast.history,history_status:'sufficient',
   observed_months:12,required_months:12,missing_months:[],limitation:''};
  expect(departmentPoints([row,row],()=> 'Science',3)).toHaveLength(3);
  expect(departmentPoints([row,row],()=> 'Science',3)[0]).toMatchObject({Science:10});
  const withGap={...row,history:row.history.map((point,index)=>index===11?{...point,actual:null}:point)};
  expect(departmentPoints([withGap],()=> 'Science',1)[0]).toMatchObject({Science:undefined});
 });
});
