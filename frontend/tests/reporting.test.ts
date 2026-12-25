import {describe,it,expect} from 'vitest';
import {buildNotices,csvText,inDateRange} from '../src/reporting';
import {makeReport,type ReportData} from '../src/reportTables';
import type {AuthUser} from '../src/auth';

const user:AuthUser={id:7,school_id:1,department_id:2,username:'teacher',email:'teacher@example.test',
 role:'Teacher',is_active:true};
const data:ReportData={
 items:[{id:3,name:'Paper',school_id:1,on_hand:10,reserved:4,available:6,reorder:6,safety:2}],
 departments:[{id:2,name:'Science',school_id:1}],suppliers:[{id:4,name:'Supplier'}],
 requests:[{id:9,school_id:1,department_id:2,requested_by:7,status:'Approved',
  created:'2025-01-02T12:00:00',items:[{item_id:3,requested_quantity:4,issued_quantity:0}]}],
 orders:[{id:8,school_id:1,supplier_id:4,status:'Partial',order_date:'2025-01-01',
  lines:[{item_id:3,quantity:10,received:4}]}],
 ledger:[],forecasts:[],consumption:{monthly:[],departments:[]},school:'1',department:'',start:'',end:''
};
describe('report calculations',()=>{
 it('includes threshold stock and outstanding order quantities',()=>{
  expect(makeReport('low',data).rows[0]).toEqual(['Paper',1,10,4,6,6]);
  expect(makeReport('deliveries',data).rows[0]).toEqual([8,'Supplier','Partial','', 'Paper',10,4,6]);
  expect(makeReport('suppliers',data).rows[0]).toEqual(['Supplier',1,10,4]);
 });
 it('formats CSV and filters dated records',()=>{
  expect(csvText({title:'Test',headers:['Name'],rows:[['A,"B"']]})).toBe('"Name"\r\n"A,""B"""');
  expect(csvText({title:'Unsafe',headers:['Value'],rows:[['=HYPERLINK("https://example.test")'],[' \t@SUM(1,1)']]}))
   .toBe('"Value"\r\n"\'=HYPERLINK(""https://example.test"")"\r\n"\' \t@SUM(1,1)"');
  expect(inDateRange('2025-01-02T12:00:00','2025-01-01','2025-01-02')).toBe(true);
  expect(inDateRange('2025-01-02','2025-02-01','')).toBe(false);
 });
 it('derives request updates from actual status and timestamps',()=>{
  const notices=buildNotices(user,data.items,data.requests,data.orders,[],[],'2025-01-03T12:00:00Z');
  expect(notices.find(n=>n.category==='Request')).toMatchObject({title:'Request approved',related:'Request #9'});
  expect(notices.find(n=>n.category==='Stock')).toMatchObject({timeLabel:'Checked'});
 });
});
