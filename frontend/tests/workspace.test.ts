import {describe,it,expect} from 'vitest';
import {workspaceItems,workspaceRequests} from '../src/workspace';

describe('workspace views',()=>{
  const items=[{id:1,school_id:1,department_id:2},{id:2,school_id:2,department_id:3}];
  const requests=[{id:1,department_id:2,teacher:'Alex'},{id:2,department_id:2,teacher:'Sam'},{id:3,department_id:3,teacher:'Alex'}];
  it('shows the chosen department inventory in HOD and teacher views',()=>{
    expect(workspaceItems(items,'HOD','1','2')).toEqual([items[0]]);
    expect(workspaceItems(items,'Teacher','','')).toEqual([]);
    expect(workspaceItems(items,'Administrator','','')).toEqual(items);
  });
  it('scopes teacher history and HOD review views',()=>{
    expect(workspaceRequests(requests,'Teacher','2',' alex ')).toEqual([requests[0]]);
    expect(workspaceRequests(requests,'HOD','2','')).toEqual(requests.slice(0,2));
    expect(workspaceRequests(requests,'Teacher','2','')).toEqual([]);
    expect(workspaceRequests(requests,'Staff','','')).toEqual(requests);
  });
});
