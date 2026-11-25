"""Label-free group cross-fitting of operational entity references."""
from hashlib import sha256

from .features import OperationalFeatures, partition_key


def fold(case,entry,count=5):
    return int(sha256(('reference-v3:'+partition_key(case,entry)).encode()).hexdigest()[:16],16)%count


class GroupReference(OperationalFeatures):
    def row(self,case):
        row=super().row(case)
        for field in self.counts:
            row['reference_fraction:'+field]=row.pop('reference_count:'+field)/max(1,self.reference_count)
        return row


def training_rows(cases,entry,indices,checkpoint=lambda:None):
    rows=[None]*len(indices)
    assigned={i:fold(cases[i],entry) for i in indices}
    for bucket in range(5):
        checkpoint()
        held=[(p,i) for p,i in enumerate(indices) if assigned[i]==bucket]
        if not held:continue
        reference=[cases[i] for i in indices if assigned[i]!=bucket]
        if not reference:raise ValueError('Independent training reference unavailable')
        encoder=GroupReference(entry).fit(reference)
        for p,i in held:
            if p%500==0:checkpoint()
            rows[p]=encoder.row(cases[i])
    return rows
