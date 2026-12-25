type DraftLine = {item_id:number;quantity:number};
type StockItem = {id:number;available:number;name?:string};

export function requestLines(
 saved:DraftLine[], itemValue:unknown, quantityValue:unknown, items:StockItem[]
):{lines:DraftLine[];error?:string}{
 const hasItem=itemValue!==''&&itemValue!=null;
 const hasQuantity=quantityValue!==''&&quantityValue!=null;
 const lines=[...saved];
 if(hasItem||hasQuantity){
  if(!hasItem||!hasQuantity)return {lines,error:'Complete the current item and quantity, or clear both fields.'};
  lines.push({item_id:Number(itemValue),quantity:Number(quantityValue)});
 }
 if(!lines.length)return {lines,error:'Add at least one item to the request.'};
 const seen=new Set<number>();
 for(const line of lines){
  if(!Number.isInteger(line.item_id)||!Number.isInteger(line.quantity)||line.quantity<1)
   return {lines,error:'Select an item and enter a positive whole quantity.'};
  if(seen.has(line.item_id))return {lines,error:'Each item may appear only once.'};
  seen.add(line.item_id);
  const item=items.find(i=>i.id===line.item_id);
  if(!item)return {lines,error:'An item is no longer available in this workspace. Remove it and try again.'};
 }
 return {lines};
}
