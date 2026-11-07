import type {ReviewResult} from '@/lib/procurement-legal'

export function findingRecordIds(result:ReviewResult,findingId:string){
  const finding=result.findings.find(f=>f.id===findingId)
  if(!finding)return []
  const evidence=new Set(result.facts.filter(f=>finding.fact_ids.includes(f.id)).flatMap(f=>f.evidence_ids))
  return [...new Set(result.evidence.filter(e=>evidence.has(e.id)).map(e=>String(e.record.id)))]
}

export function findingChoiceLabel(result:ReviewResult,findingId:string){
  const finding=result.findings.find(f=>f.id===findingId)
  if(!finding)return ''
  const ids=findingRecordIds(result,findingId)
  return finding.title+' · '+(ids.length?ids.slice(0,2).join(', ')+(ids.length>2?` · +${ids.length-2} kayıt`:''):finding.id)
}
