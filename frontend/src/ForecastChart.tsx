import {ResponsiveContainer,ComposedChart,Area,Line,CartesianGrid,XAxis,YAxis,Tooltip,Legend} from 'recharts';
export default function ForecastChart({forecast:f}:{forecast:Record<string,any>}){
 const data=f.history.map((h:Record<string,any>,i:number)=>({...h,predicted:i>=10?f.test_predictions[i-10]:undefined}));
 const next=new Date(data[data.length-1].month+'-01T12:00:00Z');
 next.setUTCMonth(next.getUTCMonth()+1);
 data.push({month:next.toISOString().slice(0,7),predicted:f.monthly_demand});
 return <ResponsiveContainer width="100%" height={280}><ComposedChart data={data}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="month"/><YAxis/><Tooltip/><Legend/><Area dataKey="actual" stroke="var(--brand-primary)" fill="var(--brand-tint)"/><Line dataKey="predicted" stroke="#c17832" strokeWidth={2} connectNulls/></ComposedChart></ResponsiveContainer>;
}

