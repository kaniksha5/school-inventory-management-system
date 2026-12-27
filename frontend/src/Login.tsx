import SchoolSuppliesIllustration from "./SchoolSuppliesIllustration";
import BrandMark from './BrandMark';
import {useEffect,useRef,useState,type FormEvent} from 'react';
import {api} from './api';
import type {RegistrationInput,RegistrationRole} from './auth';
import {clearEmailValidationMessage,setEmailValidationMessage} from './validation';

type Props = {
 initialRegistering?:boolean;
 onLogin:(identity:string,password:string,rememberMe:boolean)=>Promise<void>;
 onRegister:(input:RegistrationInput)=>Promise<void>;
};

type SchoolOption={id:number;name:string};
type DepartmentOption={id:number;name:string};

function registrationRole(value:string):RegistrationRole|''{
 return value==='TEACHER'||value==='HOD'||value==='ADMIN'?value:'';
}

export default function Login({onLogin,onRegister,initialRegistering=false}:Props){
 const formRenderTimestamp=useRef(Date.now());
 const [showPassword,setShowPassword]=useState(false);
 const [message,setMessage]=useState('');
 const [registering,setRegistering]=useState(initialRegistering);
 const [busy,setBusy]=useState(false);
 const [schools,setSchools]=useState<SchoolOption[]>([]);
 const [departments,setDepartments]=useState<DepartmentOption[]>([]);
 const [selectedSchool,setSelectedSchool]=useState('');
 const [selectedDepartment,setSelectedDepartment]=useState('');
 const [selectedRole,setSelectedRole]=useState<RegistrationRole|''>('');

 useEffect(()=>{
  formRenderTimestamp.current=Date.now();
 },[registering]);

 useEffect(()=>{
  if(!registering)return;
  let active=true;
  api('/auth/schools').then((items:SchoolOption[])=>{
   if(active)setSchools(items);
  }).catch(error=>{
   if(active)setMessage(error instanceof Error?error.message:'Unable to load schools.');
  });
  return ()=>{active=false};
 },[registering]);

 useEffect(()=>{
  setSelectedDepartment('');
  setDepartments([]);
  if(!registering||!selectedSchool)return;
  let active=true;
  api(`/auth/schools/${selectedSchool}/departments`).then((items:DepartmentOption[])=>{
   if(active)setDepartments(items);
  }).catch(error=>{
   if(active)setMessage(error instanceof Error?error.message:'Unable to load departments.');
  });
  return ()=>{active=false};
 },[registering,selectedSchool]);

 async function submit(event:FormEvent<HTMLFormElement>){
  event.preventDefault();
  if(busy) return;
  setBusy(true);
  setMessage('');
  const form=new FormData(event.currentTarget);
  try{
   if(String(form.get('security_val')||'').trim()){
    setMessage('Unable to submit the form. Please try again.');
    return;
   }
   if(Date.now()-formRenderTimestamp.current<1200){
    setMessage('Please wait a moment, then try again.');
    return;
   }
   if(registering){
    const schoolId=Number(form.get('school_id'));
    const role=form.get('role');
    const departmentValue=String(form.get('department_id')||'');
    const departmentId=departmentValue?Number(departmentValue):null;
    if(!Number.isInteger(schoolId)||schoolId<1){
     setMessage('Select a school to register.');
     return;
    }
    if(role!=='TEACHER'&&role!=='HOD'&&role!=='ADMIN'){
     setMessage('Select a role to register.');
     return;
    }
    if(role!=='ADMIN'&&(!departmentId||!Number.isInteger(departmentId))){
     setMessage('Select a department for this role.');
     return;
    }
    await onRegister(
     {
      username:String(form.get('username')||''),
      email:String(form.get('email')||''),
      password:String(form.get('password')||''),
      school_id:schoolId,
      department_id:departmentId,
      role,
     },
    );
    setMessage('Account created. You can now sign in.');
    setRegistering(false);
   }else{
    await onLogin(String(form.get('identity')||''),String(form.get('password')||''),form.get('remember')==='on');
   }
  }catch(error){
   setMessage(error instanceof Error?error.message:'Unable to complete the request.');
  }finally{
   setBusy(false);
  }
 }

 return <main className="login-page">
  <section className="login-story" aria-label="School Inventory">
   <a className="login-brand" href="/" aria-label="School Inventory home">
    <span className="login-brand-mark"><BrandMark/></span>
    <span><strong>School Inventory</strong><small>Predictive Resource Planning</small></span>
   </a>
   <div className="login-story-content">
    <p className="login-eyebrow">SCHOOL OPERATIONS, IN ONE PLACE</p>
    <h1>Make every resource go further.</h1>
    <p className="login-story-copy">A clearer view of inventory, requests, procurement, and resource planning for your school.</p>
    <div className="login-illustration" aria-hidden="true">
     <SchoolSuppliesIllustration/>
    </div>
    <div className="login-feature-list">
     <span>Inventory</span><span>Procurement</span><span>Forecasting</span>
    </div>
   </div>
   <p className="login-story-footer">Thoughtful planning for better-resourced classrooms.</p>
  </section>

  <section className="login-panel">
   <div className="login-form-wrap">
    <div className="login-mobile-brand">
     <span className="login-brand-mark"><BrandMark/></span>
     <span><strong>School Inventory</strong><small>Predictive Resource Planning</small></span>
    </div>
    <p className="login-eyebrow">YOUR SCHOOL WORKSPACE</p>
    <h2>{registering?'Create your account':'Welcome back'}</h2>
    <p className="login-intro">{registering?'Choose your school, department, and account role.':'Sign in to continue to your school operations workspace.'}</p>

    <form className="login-form" onSubmit={submit}>
     <div aria-hidden="true" style={{position:'absolute',left:'-10000px',width:1,height:1,overflow:'hidden',pointerEvents:'none'}}>
      <input type="text" name="security_val" tabIndex={-1} autoComplete="off"/>
     </div>
     {registering?<>
      <label htmlFor="register-username">Full name</label>
      <input id="register-username" className="field" name="username" type="text" autoComplete="name" maxLength={150} required/>
      <label htmlFor="register-email">Email</label>
      <input id="register-email" className="field" name="email" type="email" autoComplete="email" maxLength={150} placeholder="you@school.edu" required onInvalid={event=>setEmailValidationMessage(event.currentTarget)} onInput={event=>clearEmailValidationMessage(event.currentTarget)}/>
      <label htmlFor="register-school">School</label>
      <select id="register-school" className="field" name="school_id" required disabled={!schools.length} value={selectedSchool} onChange={event=>setSelectedSchool(event.target.value)}>
       <option value="">Select your school</option>
       {schools.map(school=><option key={school.id} value={school.id}>{school.name}</option>)}
      </select>
      <label htmlFor="register-role">Role</label>
      <select id="register-role" className="field" name="role" required value={selectedRole} onChange={event=>setSelectedRole(registrationRole(event.target.value))}>
       <option value="">Select your role</option>
       <option value="TEACHER">Teacher</option>
       <option value="HOD">HOD</option>
       <option value="ADMIN">Administrator</option>
      </select>
       <label htmlFor="register-department">Department{selectedRole==='ADMIN'?' (optional)':''}</label>
       <select id="register-department" className="field" name="department_id" required={selectedRole!=='ADMIN'} disabled={!selectedSchool||!departments.length} value={selectedDepartment} onChange={event=>setSelectedDepartment(event.target.value)}>
       <option value="">Select your department</option>
       {departments.map(department=><option key={department.id} value={department.id}>{department.name}</option>)}
      </select>
     </>:<>
      <label htmlFor="login-identity">Email</label>
      <input id="login-identity" className="field" name="identity" type="email" autoComplete="email" maxLength={150} placeholder="you@school.edu" required onInvalid={event=>setEmailValidationMessage(event.currentTarget)} onInput={event=>clearEmailValidationMessage(event.currentTarget)}/>
     </>}

     <div className="login-password-label">
      <label htmlFor="login-password">Password</label>
      {!registering&&<a className="login-forgot" href="/login" onClick={event=>{event.preventDefault();setMessage('Password reset is not available yet. Please contact your school administrator.')}}>Forgot password?</a>}
     </div>
     <div className="login-password-input">
      <input id="login-password" className="field" name="password" type={showPassword?'text':'password'} autoComplete={registering?'new-password':'current-password'} minLength={registering?12:undefined} maxLength={128} placeholder={registering?'Use at least 12 characters':'Enter your password'} required/>
      <button type="button" className="login-toggle-password" aria-label={showPassword?'Hide password':'Show password'} aria-pressed={showPassword} onClick={()=>setShowPassword(value=>!value)}>
       {showPassword?'Hide':'Show'}
      </button>
     </div>

     {!registering&&<label className="login-remember"><input type="checkbox" name="remember"/> <span>Remember me</span></label>}
     <button className="primary login-submit" type="submit" disabled={busy}>{busy?(registering?'Creating account…':'Signing in…'):registering?'Create account':'Log in'}</button>
     <p className="login-feedback" role="status" aria-live="polite">{message}</p>
    </form>

    <div className="login-preview">
     <span>{registering?'Already have access?':'Need an account?'}</span>
     <a href="/login" onClick={event=>{event.preventDefault();setRegistering(value=>!value);setMessage('')}}>{registering?'Back to sign in':'Create an account'} <span aria-hidden="true">→</span></a>
    </div>
    <p className="login-disclaimer">Choose a role and the school and department where your account will operate.</p>
   </div>
  </section>
 </main>;
}
