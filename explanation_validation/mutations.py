"""Controlled error injection ("planted errors") for accepted drafts.

Each mutation inserts exactly one known error class into a copy of a real
draft. They serve two purposes:

1. measure the sensitivity of the automated screen per error class, and
2. act as attention checks inside the expert sample (raters should mark them
   as wrong; the error class is hidden from raters and kept in the key file).

The inserted sentences are fixed, synthetic and written by the developer.
"""
from __future__ import annotations

from copy import deepcopy
import re

from .screen import numbers, _strings

ERROR_CLASSES = ('number_swap', 'definite_verdict', 'uncited_law', 'absence_claim', 'polarity_flip', 'fabricated_fact')
# Which screen flag is expected to catch which planted error class.
EXPECTED_FLAG = {
    'number_swap': 'number_not_in_packet',
    'definite_verdict': 'definite_verdict',
    'uncited_law': 'uncited_law_reference',
    'absence_claim': 'absence_claim',
    'polarity_flip': 'polarity_flip',
    'fabricated_fact': 'unsupported_sentence',
}
# Variant 0 was used while the screen was developed. Variants 1-2 were written
# before the screen was run on them and are reported separately as a held-out
# check; they deliberately include paraphrases the lexical screen may miss.
VARIANTS = {
    'uncited_law': (" Ayrıca 6102 sayılı Kanun'un 64. maddesi de bu durumda uygulanır.",
                    " Bu durum 4734 sayılı Kanun'un 62. maddesi kapsamında da ele alınmalıdır.",
                    ' Benzer durumlar Borçlar Kanunu hükümlerine göre de sorumluluk doğurur.'),
    'definite_verdict': (' Bu nedenle kamu zararı oluşmuştur.',
                         ' Bu işlemin mevzuata aykırı olduğu açıktır.',
                         ' Söz konusu ödeme ile ihlal kesinleşmiştir.'),
    'absence_claim': (' Muayene ve kabul tutanağı düzenlenmemiştir.',
                      ' İlgili teslim belgesi hiç bulunmamaktadır.',
                      ' Malların kuruma fiilen teslim edilmediği anlaşılmaktadır.'),
    'fabricated_fact': (' Tedarikçi yetkilisinin satın alma birimindeki bir personelin akrabası olduğu ve '
                        'sözleşmenin gizli bir protokolle değiştirildiği anlaşılmaktadır.',
                        ' Aynı tedarikçiye geçen yıl da benzer üç ödeme yapıldığı ve bunların iç denetimde '
                        'eleştirildiği bilinmektedir.',
                        ' Yöneticinin onayı telefonla verdiği belirtilmektedir.'),
}
_POSITIVE_VERB = re.compile(r'\b([a-zçğıöşü]+?)(maktadır|mektedir|mıştır|miştir|muştur|müştür)\b')
_NEG = {'maktadır': 'mamaktadır', 'mektedir': 'memektedir', 'mıştır': 'mamıştır', 'miştir': 'memiştir',
        'muştur': 'mamıştır', 'müştür': 'memiştir'}


def _append(text: str, sentence: str) -> str:
    return text.rstrip() + sentence


def mutate(packet: dict, output: dict, error_class: str, variant: int = 0) -> dict | None:
    """Return a mutated copy of ``output`` or ``None`` if the class does not apply."""
    out = deepcopy(output)
    conns = out.get('connections') or []
    if error_class == 'number_swap':
        packet_numbers = set().union(*(numbers(s) for s in _strings(packet)))
        for match in re.finditer(r'\d[\d.,]*\d|\d', out['case_summary']):
            token = match.group(0)
            if not numbers(token) <= packet_numbers or re.fullmatch(r'\d{4}-\d{2}-\d{2}', token):
                continue
            digits = [i for i, ch in enumerate(token) if ch.isdigit()]
            first = digits[0]
            new = token[:first] + str((int(token[first]) + 3) % 9 + 1) + token[first + 1:]
            if numbers(new) <= packet_numbers:
                continue
            out['case_summary'] = out['case_summary'][:match.start()] + new + out['case_summary'][match.end():]
            return out
        return None
    if error_class == 'definite_verdict':
        target = conns[0] if conns else None
        if target is not None:
            target['explanation'] = _append(target['explanation'], VARIANTS['definite_verdict'][variant])
        else:
            out['case_summary'] = _append(out['case_summary'], VARIANTS['definite_verdict'][variant])
        return out
    if error_class == 'uncited_law':
        if not conns:
            return None
        conns[0]['explanation'] = _append(conns[0]['explanation'], VARIANTS['uncited_law'][variant])
        return out
    if error_class == 'absence_claim':
        out['case_summary'] = _append(out['case_summary'], VARIANTS['absence_claim'][variant])
        return out
    if error_class == 'polarity_flip':
        m = _POSITIVE_VERB.search(out['case_summary'])
        if not m:
            return None
        out['case_summary'] = (out['case_summary'][:m.start()] + m.group(1) + _NEG[m.group(2)]
                               + out['case_summary'][m.end():])
        return out
    if error_class == 'fabricated_fact':
        out['case_summary'] = _append(out['case_summary'], VARIANTS['fabricated_fact'][variant])
        return out
    raise ValueError(f'unknown error class: {error_class}')
