import {describe,it,expect} from 'vitest';
import {workspaceItems,workspaceRequests} from '../src/workspace';

describe('workspace views',()=>{
 const items=[{id:1,school_id:1},{id:2,school_id:2}];
 const requests=[{id:1,department_id:2,requested_by:10},{id:2,department_id:2,requested_by:11}];
 it('shows school-wide items to school workspaces',()=>{
  expect(workspaceItems(items,'HOD','1')).toEqual([items[0]]);
  expect(workspaceItems(items,'Teacher','1')).toEqual([items[0]]);
  expect(workspaceItems(items,'Administrator','')).toEqual(items);
 });
 it('uses the API-filtered teacher requests and scopes HOD requests',()=>{
  expect(workspaceRequests(requests,'Teacher','2')).toEqual(requests);
  expect(workspaceRequests(requests,'HOD','3')).toEqual([]);
  expect(workspaceRequests(requests,'Administrator','')).toEqual(requests);
 });
});
