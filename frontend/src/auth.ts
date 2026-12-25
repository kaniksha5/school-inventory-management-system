export type AuthUser = {
 id:number;
 username:string;
 email:string;
 role:'Administrator'|'HOD'|'Teacher';
 school_id:number;
 department_id:number|null;
 is_active:boolean;
};

export type RegistrationRole='TEACHER'|'HOD'|'ADMIN';

export type RegistrationInput={
 username:string;
 email:string;
 password:string;
 school_id:number;
 department_id:number|null;
 role:RegistrationRole;
};

const workspacePaths:Record<AuthUser['role'],string>={
 Administrator:'/workspace/administrator',
 HOD:'/workspace/hod',
 Teacher:'/workspace/teacher',
};

export function workspacePathForRole(role:AuthUser['role']):string{
 return workspacePaths[role];
}

export {api,ApiError} from "./api";
