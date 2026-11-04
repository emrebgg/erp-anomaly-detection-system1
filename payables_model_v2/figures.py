"""Standalone scientific figures from the frozen report, not a new experiment."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from . import core,pipeline


def generate(root):
    root=Path(root).resolve();report=pipeline.verify(root)
    destination=root/'docs/figures'/core.VERSION;destination.mkdir(parents=True,exist_ok=True)
    selected=report['selected_profile']
    labels={'synb2b':'SynB2B · sentetik işlemler','finrca':'FinRCA · başlangıç kaydı verilmiş vakalar'}
    colors=['#a8afb9','#156078','#7c5974','#b2772b']
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,
        'axes.grid':True,'axes.axisbelow':True,'grid.alpha':.18,'svg.fonttype':'none'})
    profiles=['v1_context_catboost',selected,'v1_context_hgb']
    names=['Sabit V1 CatBoost','Geliştirmede seçilen V2','Sabit V1 HGB · güçlü kontrol']
    if selected!='specialist_hgb':profiles.append('specialist_hgb');names.append('Kaynak HGB kontrolü')
    fig,axes=plt.subplots(1,2,figsize=(11.5,5.4),sharey=True)
    for ax,kind in zip(axes,core.KINDS):
        for j,(profile,name) in enumerate(zip(profiles,names)):
            means=[];low=[];high=[]
            for metric in ['target_precision','target_recall']:
                values=[np.mean([w['methods'][f'{profile}_{s}'][metric] for s in core.SEEDS]) for w in report['worlds'] if w['kind']==kind]
                mean=float(np.mean(values));means.append(100*mean);low.append(100*(mean-min(values)));high.append(100*(max(values)-mean))
            width=.19;positions=np.arange(2)+(j-(len(profiles)-1)/2)*width
            bars=ax.bar(positions,means,width,label=name,color=colors[j],zorder=3,
                yerr=[low,high],capsize=3,error_kw={'elinewidth':1,'ecolor':'#263240'})
            for bar,value in zip(bars,means):ax.text(bar.get_x()+bar.get_width()/2,value+2.2,f'{value:.1f}',ha='center',fontsize=9)
        ax.set_title(labels[kind],fontweight='bold',loc='left');ax.set_xticks([0,1],['Hedef precision','Hedef recall']);ax.set_ylim(0,110)
    axes[0].set_ylabel('Yüzde')
    handles,legend_labels=axes[1].get_legend_handles_labels()
    fig.legend(handles,legend_labels,loc='upper left',bbox_to_anchor=(.065,.90),ncol=2,frameon=False,fontsize=9)
    fig.suptitle('System 1 · aynı yeni test kayıtlarında karşılaştırma',x=.07,ha='left',fontweight='bold',fontsize=14)
    fig.text(.07,.02,'Çubuklar: 5 test ağı × 3 eğitim tohumu ortalaması. Hata çizgileri: 5 ağ ortalamasının gözlenen aralığı; güven aralığı değildir.\nİki kaynak ayrı görevlerdir. Kapsam dışı hedef alarmları precision paydasındadır. Gerçek şirket doğrulaması yapılmadı.',fontsize=8,color='#455260')
    fig.tight_layout(rect=[0,.13,1,.80])
    for suffix in ['png','svg']:fig.savefig(destination/f'detection_comparison.{suffix}',dpi=220)
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(11.5,5.4),gridspec_kw={'width_ratios':[1,1.45]},sharey=True)
    family_labels=['Fatura\ntekrarı','Ödeme\ngeçerliliği','Fatura–ödeme\nbakiyesi','Hesap / banka\neşleşmesi']
    for ax,kind in zip(axes,core.KINDS):
        indices=[0,3] if kind=='synb2b' else [0,1,2,3]
        for j,profile in enumerate(['v1_context_catboost',selected,'v1_context_hgb']):
            values=[100*report['profiles'][profile][kind]['families'][i]['typed_recall'] for i in indices]
            pos=np.arange(len(indices))+(j-1)*.24
            bars=ax.bar(pos,values,.24,color=colors[j],label=['Sabit V1 CatBoost','Seçilen V2','Sabit V1 HGB · güçlü kontrol'][j],zorder=3)
            for bar,value in zip(bars,values):ax.text(bar.get_x()+bar.get_width()/2,value+2,f'{value:.1f}'.rstrip('0').rstrip('.'),ha='center',fontsize=8)
        ax.set_title(labels[kind],fontweight='bold',loc='left');ax.set_xticks(np.arange(len(indices)),[family_labels[i] for i in indices]);ax.set_ylim(0,110)
    axes[0].set_ylabel('Doğru aileyle yakalama · yüzde')
    handles,legend_labels=axes[1].get_legend_handles_labels()
    fig.legend(handles,legend_labels,loc='upper left',bbox_to_anchor=(.065,.90),ncol=3,frameon=False,fontsize=9)
    d=report['paired_deltas_vs_v1']['synb2b']['repeat_typed_recall']
    fig.suptitle('System 1 · hata ailesini doğru tahmin etme',x=.07,ha='left',fontweight='bold',fontsize=14)
    fig.text(.07,.02,f"SynB2B fatura tekrarı farkı: {d['mean']*100:+.2f} puan. Eşleşmiş ağ bootstrap %95 aralığı: [{d['low']*100:+.2f}, {d['high']*100:+.2f}].\nYalnız 5 yeni sentetik ağa koşullu aralık; gerçek şirket genellemesi veya hukuki doğrulama değildir. SynB2B'de ödeme aileleri ölçülmez.",fontsize=8,color='#455260')
    fig.tight_layout(rect=[0,.14,1,.80])
    for suffix in ['png','svg']:fig.savefig(destination/f'family_recall.{suffix}',dpi=220)
    plt.close(fig)
    print(destination)


if __name__=='__main__':generate(Path.cwd())
