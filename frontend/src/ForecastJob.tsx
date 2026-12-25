
import {useEffect,useState} from 'react';

type Api = (path:string, data?:Record<string,any>, method?:string)=>Promise<any>;
export default function ForecastJob({api}:{api:Api}){
 const [job,setJob]=useState<{job_id:string,status:string,result?:unknown[],error?:string}|null>(null);
 const [error,setError]=useState('');
 const id=job?.job_id;
 const state=job?.status;
 useEffect(()=>{
  if(!id) return;
  let stopped=false;
  let timer=0;
  const poll=async()=>{
   try{
    const next=await api('/jobs/'+id);
    if(stopped) return;
    setJob(next);setError('');
    if(!['SUCCESS','FAILURE','REVOKED'].includes(next.status)) timer=window.setTimeout(poll,1500);
   }catch(e){if(!stopped){setError(String(e));timer=window.setTimeout(poll,5000)}}
  };
  timer=window.setTimeout(poll,1500);
  return ()=>{stopped=true;window.clearTimeout(timer)};
 },[id,api]);
 async function queue(){
  try{setError('');setJob(await api('/jobs/forecasts',{}))}
  catch(e){setError(String(e))}
 }
 return <div className="grid gap-2">
  <div><button className="secondary" onClick={queue} disabled={!!state&&!['SUCCESS','FAILURE','REVOKED','UNKNOWN'].includes(state)}>Queue background forecast</button></div>
  {job&&<p role="status" className="text-sm text-slate-600">Job {job.job_id} · {job.status}{job.result?' · '+job.result.length+' items processed':''}</p>}
  {(error||job?.error)&&<p role="alert" className="text-sm text-red-800">{error||job?.error}</p>}
 </div>;
}

