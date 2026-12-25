export class ApiError extends Error {
 constructor(message:string,readonly status:number){
  super(message);
  this.name='ApiError';
 }
}

const apiBase='/api';

function csrfToken():string{
 const cookie=document.cookie.split('; ').find(value=>value.startsWith('school_inventory_csrf='));
 return cookie?decodeURIComponent(cookie.slice('school_inventory_csrf='.length)):'';
}

export async function api(path:string,data?:Record<string,any>,method?:string):Promise<any>{
 const requestMethod=method||(data?'POST':'GET');
 const headers:Record<string,string>={'Content-Type':'application/json'};
 if(['POST','PUT','PATCH','DELETE'].includes(requestMethod)){
  const csrf=csrfToken();
  if(csrf) headers['X-CSRF-Token']=csrf;
 }
 let response:Response;
 try{
  const endpoint=path.replace(/^\/+/, '').replace(/^api(?:\/|$)/, '');
  const url=endpoint?`${apiBase}/${endpoint}`:apiBase;
  response=await fetch(url,{
   method:requestMethod,
   headers,
   credentials:'include',
   body:data?JSON.stringify(data):undefined,
  });
 }catch(error){
  if(error instanceof TypeError){
   throw new ApiError('Unable to reach the API. Check that the backend is running and allows this frontend origin.',0);
  }
  throw error;
 }
 let result:any={};
 try{
  result=await response.json();
 }catch{
  if(!response.ok) throw new ApiError('The server could not complete the request.',response.status);
 }
 if(!response.ok){
  if(response.status===401&&!path.startsWith('/auth/')){
   window.dispatchEvent(new Event('auth:expired'));
  }
  throw new ApiError(typeof result.detail==='string'?result.detail:'Please check the entered values',response.status);
 }
 return result;
}
