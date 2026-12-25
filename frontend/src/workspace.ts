export type WorkspaceRole = 'Administrator'|'HOD'|'Teacher';

type Row = Record<string,any>;

export function workspaceItems(items:Row[], role:WorkspaceRole, school:string):Row[]{
  return role==='Administrator' || !school ? items : items.filter(i=>i.school_id===+school);
}

export function workspaceRequests(requests:Row[], role:WorkspaceRole, department:string):Row[]{
  // The API already returns requests belonging to the signed-in account.
  return role==='HOD' && department ? requests.filter(r=>r.department_id===+department) : requests;
}
