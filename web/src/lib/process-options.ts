import {isCaseInput} from '@/lib/procurement-legal'
import type {ProcessOptions} from '@/lib/process-review'

const object=(v:unknown):v is Record<string,unknown>=>!!v&&typeof v==='object'&&!Array.isArray(v)
export function isProcessOptions(value:unknown):value is ProcessOptions{
  if(!object(value)||Object.keys(value).length!==5||!['order_before_invoice','acceptance_before_settlement','invoice_before_settlement'].every(k=>typeof value[k]==='boolean'))return false
  if(value.reference===null)return value.calibration_start===null
  if(!object(value.reference)||value.reference.provider!=='template'||value.reference.model_case!=null
    ||!isCaseInput({...value.reference,model_case:undefined}))return false
  const date=value.calibration_start
  return typeof date==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(date)&&Number.isFinite(Date.parse(date))&&new Date(date).toISOString().slice(0,10)===date
}
