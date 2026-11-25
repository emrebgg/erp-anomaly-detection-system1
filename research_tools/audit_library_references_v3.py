"""Measure reference self-inclusion using training groups only; no labels read."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path

from procurement_desktop.dataset_library import analysis, registry
from procurement_desktop.dataset_library.features import OperationalFeatures, partition_key


def fold(case, entry, count=5):
    key='reference-v3:'+partition_key(case,entry)
    return int(sha256(key.encode()).hexdigest()[:16],16)%count


class GroupReference(OperationalFeatures):
    """Same operational inputs, frequencies normalized by reference size."""
    def row(self,case):
        row=super().row(case)
        for field in self.counts:
            row['reference_fraction:'+field]=row.pop('reference_count:'+field)/max(1,self.reference_count)
        return row


def training_rows(cases,entry,indices):
    rows=[None]*len(indices)
    buckets={n:[(p,i) for p,i in enumerate(indices) if fold(cases[i],entry)==n] for n in range(5)}
    for n,held in buckets.items():
        if not held:continue
        reference=[cases[i] for i in indices if fold(cases[i],entry)!=n]
        if not reference:raise ValueError('Independent training reference unavailable')
        encoder=GroupReference(entry).fit(reference)
        for p,i in held:rows[p]=encoder.row(cases[i])
    return rows


def audit(identity):
    entry=registry.spec(identity);cases=registry.load(entry)['cases'];splits=analysis.group_split(cases,entry)
    train=[cases[i] for i in splits['train']]
    encoder=OperationalFeatures(entry).fit(train)
    ordinary=encoder.transform(train);held=training_rows(cases,entry,splits['train'])
    fields={}
    for field in encoder.counts:
        known=sum(row['reference_count:'+field]>0 for row in ordinary)
        unseen=sum(row['reference_fraction:'+field]==0 for row in held)
        a=[row['relative_amount:'+field] for row in ordinary];b=[row['relative_amount:'+field] for row in held]
        fields[field]={'in_sample_reference_known_fraction':known/len(train),
            'held_group_reference_known_fraction':1-unseen/len(train),
            'in_sample_relative_amount_available':sum(math.isfinite(v) for v in a)/len(train),
            'held_group_relative_amount_available':sum(math.isfinite(v) for v in b)/len(train)}
    return {'dataset':identity,'input_sha256':entry['input_sha256'],'labels_loaded':False,
        'evaluation_rows_or_targets_used':False,'train_cases':len(train),
        'train_groups':len({partition_key(c,entry) for c in train}),'training_fold_counts':dict(Counter(fold(c,entry) for c in train)),
        'reference_fields':fields}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    results=[]
    for identity in ('synb2b','eu_cartels'):
        result=audit(identity);results.append(result);print(json.dumps(result),flush=True)
    args.output.parent.mkdir(exist_ok=True,parents=True)
    args.output.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
