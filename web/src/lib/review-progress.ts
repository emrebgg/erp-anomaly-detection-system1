import type {ReviewResult} from '@/lib/procurement-legal'
import {getProcessReview,commonFindings} from '@/lib/process-review'
import {latestRag} from '@/lib/rag-rationales'
import {getProcessRag,latestProcessRag} from '@/lib/process-rag'

export function reviewProgress(result:ReviewResult){
  const review=getProcessReview(result),processRag=getProcessRag(result)
  const total=commonFindings(result).length
  const rows=[...(result.rag_rationales?latestRag(result.rag_rationales):[]),...(processRag?latestProcessRag(processRag):[])]
  const drafted=new Set(rows.filter(r=>r.status==='llm_draft').map(r=>r.finding_id))
  const priorDrafts=new Set<string>()
  for(const row of result.model_rationales?.attempts??[])if(row.section==='main'&&row.mode==='llm_draft'&&!drafted.has(row.finding_id))priorDrafts.add(row.finding_id)
  for(const id of priorDrafts)drafted.add(id)
  const sourceGrounded=rows.filter(r=>r.status==='llm_draft'&&r.packet.sources?.length).length+priorDrafts.size
  const factualOnly=rows.filter(r=>r.status==='llm_draft'&&r.packet.reasoning_mode==='evidence_only').length
  const unsuccessful=rows.filter(r=>r.status!=='llm_draft').length
  const notExplained=Math.max(0,total-drafted.size)
  const fitted=review?.learning.models.filter(m=>m.state==='fitted').length??0
  return {total,drafted:drafted.size,sourceGrounded,factualOnly,unsuccessful,notExplained,
    processRan:!!review,processCount:review?.processes.length??0,unlinked:review?.unlinked_record_ids.length??0,modelScores:review?.learning.scores.length??0,fitted,
    mlState:!review?'process_not_run':review.learning.status==='not_requested'?'history_not_supplied':
      review.learning.status==='model_library_unavailable'?'library_unavailable':fitted?(review.learning.scores.length?'scored':'no_eligible_current'):'insufficient_reference',
    incompleteControls:result.controls.filter(c=>c.excluded>0||c.status==='insufficient_evidence').length}
}
