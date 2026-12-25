import {describe,expect,it} from 'vitest';
import {requestLines} from '../src/requestDraft';

const items=[{id:1,name:'Paper',available:8},{id:2,name:'Markers',available:3}];

describe('request draft',()=>{
 it('includes both saved lines and a completed current line',()=>{
  expect(requestLines([{item_id:1,quantity:2}],'2','3',items)).toEqual({
   lines:[{item_id:1,quantity:2},{item_id:2,quantity:3}]
  });
 });
 it('does not silently discard an unfinished line',()=>{
  expect(requestLines([{item_id:1,quantity:2}],'2','',items).error).toBeTruthy();
  expect(requestLines([],'','3',items).error).toBeTruthy();
 });
 it('rejects empty, duplicate, invalid and unavailable items',()=>{
  expect(requestLines([],'','',items).error).toBeTruthy();
  expect(requestLines([{item_id:1,quantity:1}],'1','2',items).error).toBeTruthy();
  expect(requestLines([],'1','1.5',items).error).toBeTruthy();
  expect(requestLines([],'1','0',items).error).toBeTruthy();
  expect(requestLines([],'9','1',items).error).toBeTruthy();
 });
 it('allows a request above current stock for later approval',()=>{
  expect(requestLines([],'1','9',items).error).toBeUndefined();
 });
});
