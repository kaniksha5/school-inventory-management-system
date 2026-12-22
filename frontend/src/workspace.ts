export type WorkspaceRole = 'Administrator'|'HOD'|'Teacher'|'Staff';
type Row = Record<string,any>;

export function workspaceItems(items:Row[], role:WorkspaceRole, school:string, department:string):Row[]{
  if(role!=='HOD' && role!=='Teacher') return items;
  return items.filter(i=>!!school && !!department && i.school_id===+school && i.department_id===+department);
}

export function workspaceRequests(requests:Row[], role:WorkspaceRole, department:string, teacher:string):Row[]{
  const scoped=role==='HOD'||role==='Teacher';
  return requests.filter(r=>(!scoped||(!!department&&r.department_id===+department)) &&
    (role!=='Teacher'||(!!teacher.trim()&&r.teacher.trim().toLowerCase()===teacher.trim().toLowerCase())));
}
