import {describe,it,expect} from 'vitest';
import {workspacePathForRole} from '../src/auth';

describe('authentication dashboard paths',()=>{
 it('routes each role to its own dashboard',()=>{
  expect(workspacePathForRole('Teacher')).toBe('/workspace/teacher');
  expect(workspacePathForRole('HOD')).toBe('/workspace/hod');
  expect(workspacePathForRole('Administrator')).toBe('/workspace/administrator');
 });
});
