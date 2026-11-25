"""Standard-library launcher; reuse or stop only this installation's local server."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser

from . import VERSION, build_id, installation_id
from .instance_lock import single_instance

ROOT = Path(__file__).resolve().parents[1]
# The portable runtime can add a junction path through python314._pth.
# Resolve first-party imports consistently before computing source identities.
sys.path.insert(0, str(ROOT))


def request(url, data=None):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None,
                                 headers={'Content-Type':'application/json'})
    with opener.open(req, timeout=2) as response:
        return json.load(response)


def probe(base):
    try: return request(base+'/api/client-profile')
    except (OSError, ValueError, urllib.error.URLError): return None


def same_installation(profile, folder):
    return isinstance(profile, dict) and profile.get('app_id')=='satinalma-local' \
        and profile.get('installation_id')==installation_id(ROOT) \
        and profile.get('storage_id')==installation_id(folder)


def preflight(folder):
    from .app import create_app
    from procurement_legal.corpus import Corpus
    from procurement_legal.examples import examples
    from procurement_legal.schemas import ReviewRequest
    from procurement_legal.engine import analyze
    from procurement_grounding.runtime import explain
    from procurement_reasoning.runtime import reason
    from procurement_tender.sources import verify as verify_tender_source
    from procurement_contract.sources import verify as verify_contract_source
    from procurement_contract.core import assemble as assemble_contract
    from procurement_contract.examples import example as contract_example
    if not (ROOT/'web/dist/index.html').is_file(): raise ValueError('Uygulama ekran dosyaları eksik. ZIP paketini yeniden çıkarın.')
    folder.mkdir(parents=True, exist_ok=True)
    # Validate the source and bounded explanation path, without creating a review file.
    corpus=Corpus()
    from procurement_rag.retrieval_v2 import normalization_identity
    from procurement_rag.service import NORMALIZER_SHA256
    if normalization_identity()!=NORMALIZER_SHA256:
        raise ValueError('Türkçe arama bileşeni doğrulanamadı. Güncel uygulama paketini kullanın.')
    verify_tender_source(corpus)
    contract_source=verify_contract_source()
    assert assemble_contract(contract_example(),'0'*64,contract_source)['legal_validation'] is False
    from procurement_payment.core import assemble as assemble_payment
    from procurement_payment.examples import example as payment_example
    assert assemble_payment(payment_example(),'0'*64,corpus)['source_promotion_allowed'] is False
    from procurement_budget.sources import verify as verify_budget_source
    from procurement_budget.core import assemble as assemble_budget
    from procurement_budget.examples import example as budget_example
    budget_source=verify_budget_source()
    assert assemble_budget(budget_example(),'0'*64,budget_source)['legal_validation'] is False
    value=analyze(ReviewRequest.model_validate(examples()['items'][0]['payload']))
    assert explain(value,'template')['legal_validation'] is False
    assert reason(value,'template')['legal_validation'] is False
    app=create_app(folder=folder)
    return {'version':VERSION,'sources':len(corpus.documents),'saved_cases':app.state.store.list(limit=1)['total'],
            'data_folder':str(folder),'build_id':build_id(ROOT)}


def main(argv=None):
    parser=argparse.ArgumentParser(description='Satın alma incelemesi · Yerel kullanım')
    parser.add_argument('--port',type=int,default=8780)
    parser.add_argument('--data-dir',type=Path)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--stop',action='store_true')
    parser.add_argument('--serve',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    if not 1024<=args.port<=65535: parser.error('Geçersiz bağlantı numarası.')
    from .app import data_folder
    folder=(args.data_dir or data_folder()).resolve()
    base=f'http://127.0.0.1:{args.port}'
    if args.serve:
        import uvicorn
        from .app import create_app
        server=uvicorn.Server(uvicorn.Config('unused',host='127.0.0.1',port=args.port,workers=1,access_log=False))
        with single_instance(folder):
            server.config.app=create_app(folder=folder,stop_callback=lambda: setattr(server,'should_exit',True))
            server.run()
        return 0
    running=probe(base)
    if args.stop:
        if not same_installation(running,folder):
            print('Bu klasöre ait çalışan uygulama bulunamadı.'); return 0 if running is None else 1
        request(base+'/api/operator/stop',{'preview_id':running['instance_id']})
        for _ in range(40):
            if probe(base) is None: print('Uygulama kapatıldı. Kayıtlarınız korundu.'); return 0
            time.sleep(.15)
        raise ValueError('Kapanış tamamlanmadı. Devam eden incelemenin bitmesini bekleyin.')
    if args.check:
        with single_instance(folder):
            print(json.dumps(preflight(folder),ensure_ascii=False))
        return 0
    if running is not None:
        if not same_installation(running,folder): raise ValueError('Bu bağlantıda başka bir uygulama veya farklı kurulum açık. Önce o kurulumdaki Durdur dosyasını kullanın.')
        if running.get('build_id')!=build_id(ROOT): raise ValueError('Önceki sürüm açık. Durdur dosyasını kullanıp yeniden başlatın.')
    else:
        with socket.socket() as sock:
            if sock.connect_ex(('127.0.0.1',args.port))==0: raise ValueError('Bağlantı başka bir program tarafından kullanılıyor. O programı kontrol edin.')
        with single_instance(folder):
            preflight(folder)
        logs=folder/'logs'; logs.mkdir(exist_ok=True)
        log_path=logs/f'uygulama-{datetime.now():%Y%m%d-%H%M%S}.log'
        with log_path.open('ab') as log:
            flags=(subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS) if os.name=='nt' else 0
            child=subprocess.Popen([sys.executable,'-m','procurement_desktop.launcher','--serve','--port',str(args.port),'--data-dir',str(folder)],
                                   cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=flags)
        for _ in range(80):
            running=probe(base)
            if same_installation(running,folder): break
            if child.poll() is not None: raise ValueError(f'Uygulama açılamadı. Kayıt: {log_path}')
            time.sleep(.2)
        else: raise ValueError(f'Açılış tamamlanmadı. Kayıt: {log_path}')
    print(f'Uygulama hazır: {base}\nKapatmak için Durdur.cmd dosyasını kullanın.')
    if not args.no_browser: webbrowser.open(base)
    return 0


if __name__=='__main__':
    try: sys.exit(main())
    except (OSError,ValueError,RuntimeError,ImportError) as exc:
        print(f'Uygulama açılamadı: {exc}',file=sys.stderr); sys.exit(1)
