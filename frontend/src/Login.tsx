import {useEffect,useState,type FormEvent} from 'react';
import {api} from './api';
import type {RegistrationInput,RegistrationRole} from './auth';
import {clearEmailValidationMessage,setEmailValidationMessage} from './validation';

type Props = {
 onLogin:(identity:string,password:string,rememberMe:boolean)=>Promise<void>;
 onRegister:(input:RegistrationInput)=>Promise<void>;
};

type SchoolOption={id:number;name:string};
type DepartmentOption={id:number;name:string};

function registrationRole(value:string):RegistrationRole|''{
 return value==='TEACHER'||value==='HOD'||value==='ADMIN'?value:'';
}

export default function Login({onLogin,onRegister}:Props){
 const [showPassword,setShowPassword]=useState(false);
 const [message,setMessage]=useState('');
 const [registering,setRegistering]=useState(false);
 const [busy,setBusy]=useState(false);
 const [schools,setSchools]=useState<SchoolOption[]>([]);
 const [departments,setDepartments]=useState<DepartmentOption[]>([]);
 const [selectedSchool,setSelectedSchool]=useState('');
 const [selectedDepartment,setSelectedDepartment]=useState('');
 const [selectedRole,setSelectedRole]=useState<RegistrationRole|''>('');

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
    <span className="login-brand-mark">SI</span>
    <span><strong>School Inventory</strong><small>Predictive Resource Planning</small></span>
   </a>
   <div className="login-story-content">
    <p className="login-eyebrow">SCHOOL OPERATIONS, IN ONE PLACE</p>
    <h1>Make every resource go further.</h1>
    <p className="login-story-copy">A clearer view of inventory, requests, procurement, and resource planning for your school.</p>
    <div className="login-illustration" aria-hidden="true">
     <svg className="resource-scene" viewBox="0 0 480 270" focusable="false">
      <defs>
       <linearGradient id="book-top" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#eadffa"/><stop offset="1" stopColor="#c6a9e5"/></linearGradient>
       <linearGradient id="book-front" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#9b75c6"/><stop offset="1" stopColor="#67468f"/></linearGradient>
       <linearGradient id="book-side" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#765398"/><stop offset="1" stopColor="#4a3268"/></linearGradient>
       <linearGradient id="book-pink" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#e9b9d8"/><stop offset="1" stopColor="#bc77ae"/></linearGradient>
       <linearGradient id="cup-front" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#d5c1ef"/><stop offset="1" stopColor="#a484ce"/></linearGradient>
       <linearGradient id="cup-side" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#9470bd"/><stop offset="1" stopColor="#68498f"/></linearGradient>
       <filter id="scene-shadow" x="-30%" y="-30%" width="160%" height="180%"><feGaussianBlur in="SourceAlpha" stdDeviation="7"/><feOffset dy="7"/><feComponentTransfer><feFuncA type="linear" slope=".28"/></feComponentTransfer><feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge></filter>
      </defs>
      <circle cx="238" cy="128" r="112" fill="#c6a9e5" opacity=".07"/>
      <circle cx="238" cy="128" r="88" fill="none" stroke="#eadffa" strokeOpacity=".18" strokeDasharray="2 8"/>
      <path d="M58 91h28M72 77v28M387 72h22M398 61v22" stroke="#d9c9ee" strokeOpacity=".65" strokeWidth="2" strokeLinecap="round"/>
      <circle cx="105" cy="70" r="3" fill="#f1d29a"/><circle cx="377" cy="146" r="3" fill="#f1d29a"/>
      <ellipse cx="237" cy="221" rx="170" ry="27" fill="#1d1329" opacity=".42"/>
      <g className="scene-stack" filter="url(#scene-shadow)">
       <path d="m101 174 129-65 139 69-130 66z" fill="url(#book-top)"/>
       <path d="m101 174 138 70v16l-138-70z" fill="url(#book-front)"/>
       <path d="m239 244 130-66v16l-130 66z" fill="url(#book-side)"/>
       <path d="m119 145 111-56 119 59-111 57z" fill="url(#book-pink)"/>
       <path d="m119 145 119 60v17l-119-60z" fill="#a45f9c"/>
       <path d="m238 205 111-57v17l-111 57z" fill="#754878"/>
       <path d="m143 112 87-44 94 46-87 45z" fill="url(#book-top)"/>
       <path d="m143 112 94 47v14l-94-47z" fill="#9370b9"/>
       <path d="m237 159 87-45v14l-87 45z" fill="#664986"/>
       <path d="m116 177 119 60M133 169l119 60M153 160l119 60" fill="none" stroke="#f8f2ff" strokeOpacity=".64" strokeWidth="2"/>
       <path d="m139 145 93 47M159 135l93 47" fill="none" stroke="#f5eafa" strokeOpacity=".68" strokeWidth="2"/>
       <path d="m169 111 60 30M182 104l60 30" fill="none" stroke="#fff6fc" strokeOpacity=".7" strokeWidth="2"/>
       <path d="m103 174 129-65 137 69" fill="none" stroke="#f4ecfc" strokeOpacity=".7" strokeWidth="2"/>
      </g>
      <g className="scene-supplies" filter="url(#scene-shadow)">
       <path d="m345 162 25-13 27 13-26 14z" fill="#e0d1f1"/>
       <path d="M351 159 343 116l5-8 12 48z" fill="#c6a9e5"/>
       <path d="m361 156 7-49 7-7 1 58z" fill="#f1d29a"/>
       <path d="m375 157 19-40 8-4-12 49z" fill="#bc8dcc"/>
       <path d="m343 162 27 14v36l-27-14z" fill="url(#cup-front)"/>
       <path d="m370 176 27-14v36l-27 14z" fill="url(#cup-side)"/>
       <path d="M343 162c0-7 12-13 27-13s27 6 27 13-12 14-27 14-27-7-27-14Z" fill="#dfd0f0"/>
       <path d="M351 162c0-4 9-8 19-8s19 4 19 8-9 9-19 9-19-5-19-9Z" fill="#61427f"/>
      </g>
      <g transform="translate(65 112) rotate(-28)">
       <g className="scene-book">
        <rect x="0" y="0" width="50" height="34" rx="4" fill="url(#book-pink)"/>
        <path d="M8 7h34M8 13h27M8 19h31" stroke="#fff2fb" strokeWidth="2" strokeLinecap="round"/>
        <path d="M0 30h50" stroke="#80527e" strokeWidth="4"/>
       </g>
      </g>
     </svg>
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
     <span className="login-brand-mark">SI</span>
     <span><strong>School Inventory</strong><small>Predictive Resource Planning</small></span>
    </div>
    <p className="login-eyebrow">YOUR SCHOOL WORKSPACE</p>
    <h2>{registering?'Create your account':'Welcome back'}</h2>
    <p className="login-intro">{registering?'Choose your school, department, and account role.':'Sign in to continue to your school operations workspace.'}</p>

    <form className="login-form" onSubmit={submit}>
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
