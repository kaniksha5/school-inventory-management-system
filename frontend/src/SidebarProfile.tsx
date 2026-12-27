import {useEffect,useRef,useState} from 'react';
import type {AuthUser} from './auth';

export default function SidebarProfile({user,onLogout}:{user:AuthUser;onLogout:()=>void}){
 const [open,setOpen]=useState(false);
 const container=useRef<HTMLDivElement>(null);
 const trigger=useRef<HTMLButtonElement>(null);
 const initials=user.username.trim().split(/[\s._-]+/).filter(Boolean).slice(0,2).map(part=>part[0].toUpperCase()).join('')||'U';

 useEffect(()=>{
  if(!open)return;
  function outside(event:PointerEvent){
   if(!container.current?.contains(event.target as Node))setOpen(false);
  }
  function escape(event:KeyboardEvent){
   if(event.key==='Escape'){setOpen(false);trigger.current?.focus()}
  }
  document.addEventListener('pointerdown',outside);
  document.addEventListener('keydown',escape);
  return ()=>{document.removeEventListener('pointerdown',outside);document.removeEventListener('keydown',escape)};
 },[open]);

 return <div className="sidebar-profile" ref={container}>
  {open&&<div className="profile-popover" id="profile-options">
   <div className="profile-details">
    <div className="profile-identity"><span className="profile-avatar" aria-hidden="true">{initials}</span>
     <div><strong>{user.username}</strong><span>{user.email}</span></div>
    </div>
    <dl className="profile-info">
     <div><dt>Role</dt><dd>{user.role}</dd></div>
     <div><dt>School</dt><dd>{user.school_id}</dd></div>
     {user.department_id!=null&&<div><dt>Department</dt><dd>{user.department_id}</dd></div>}
    </dl>
   </div>
   <button className="profile-logout" onClick={()=>{setOpen(false);onLogout()}}>
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M10 17v3H4V4h6v3m4 1 4 4-4 4m4-4H8"/></svg>
    Log out
   </button>
  </div>}
  <button className="profile-trigger" ref={trigger} aria-expanded={open} aria-controls={open?'profile-options':undefined} onClick={()=>setOpen(v=>!v)}>
   <span className="profile-avatar" aria-hidden="true">{initials}</span>
   <span className="profile-name"><strong>Profile</strong><small>{user.role}</small></span>
   <svg className={'profile-chevron '+(open?'is-open':'')} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m6 15 6-6 6 6"/></svg>
  </button>
 </div>;
}
