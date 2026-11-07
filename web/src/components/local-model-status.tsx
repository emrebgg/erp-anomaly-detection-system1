import {RefreshCw} from 'lucide-react'
import {Link} from 'react-router-dom'
import {Button} from '@/components/ui/button'
import {useApi} from '@/hooks/use-api'

type ModelStatus={version:'procurement_local_model_status_v1';provider:'ollama';model:string;state:'available'|'service_unavailable'|'model_missing'|'not_verified';calls_llm:false;verification_scope:'installed_model_metadata';checked_at:string;model_digest:string|null}
const messages={available:'Yerel model bulundu; yazılı açıklama üretmeyi deneyebilirsiniz. Bu kontrol model çıktısının doğruluğunu değerlendirmez.',
  service_unavailable:'Model hizmetine erişilemiyor. Ollama uygulamasını açın, ardından durumu yenileyin.',
  model_missing:'Gerekli model kurulu değil. Ollama içinde aşağıdaki modeli ekleyin, ardından durumu yenileyin.',
  not_verified:'Model kurulumu doğrulanamadı. Ollama hizmetini ve gerekli modelin adını kontrol edin.'}
function valid(value:unknown):value is ModelStatus{
  if(!value||typeof value!=='object')return false
  const v=value as Partial<ModelStatus>
  return v.version==='procurement_local_model_status_v1'&&v.provider==='ollama'&&v.model==='gemma4:12b-it-q4_K_M'
    &&typeof v.state==='string'&&Object.hasOwn(messages,v.state)&&v.calls_llm===false&&v.verification_scope==='installed_model_metadata'
    &&typeof v.checked_at==='string'&&(v.state==='available'?typeof v.model_digest==='string'&&/^[a-f0-9]{64}$/.test(v.model_digest):v.model_digest===null)
}
export function LocalModelStatus(){
  const state=useApi<unknown>('/api/operator/model-status'),data=valid(state.data)?state.data:undefined
  return <section className="space-y-3 rounded-xl border bg-card p-4" aria-label="Yerel model durumu" data-testid="local-model-status"><div className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-sm font-semibold">Yazılı açıklama için yerel model</h2><Button variant="ghost" size="sm" disabled={state.loading} onClick={state.reload}><RefreshCw className={state.loading?'animate-spin':undefined} aria-hidden/>Model durumunu yenile</Button></div><p className="text-sm leading-7" role="status">{state.loading?'Model bağlantısı kontrol ediliyor…':state.error||!data?'Model durumu okunamadı. Durumu yenileyin veya yardım bölümünü açın.':messages[data.state]}</p>{data&&data.state!=='available'&&<p className="break-words text-xs text-muted-foreground">Gerekli model: {data.model}</p>}<p className="text-xs leading-6 text-muted-foreground">Kayıt ve süreç hesapları model olmadan çalışır. Bu kontrol açıklama üretmez. <Link to="/yardim#yerel-model" className="underline">Model kurulum yardımı</Link></p></section>
}
