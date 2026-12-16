"""Focus benchmark: high-precision anomaly detection on a real labelled
payment dataset, with evidence packs and verified local-LLM justifications.

Dataset: ULB/Worldline European card transactions (OpenML 1597, 284,807
transactions, 492 confirmed frauds). Layout:

- ``data``      loading, integrity check, chronological order, past-only features
- ``model``     forward-chaining validation, ensemble, two review thresholds
- ``evidence``  exact additive TreeSHAP, peer percentiles, nearest known cases
- ``justify``   local Ollama draft bound to evidence identifiers
- ``verify``    claim-by-claim check of a draft against its evidence pack
"""

VERSION = 'anomaly_focus_v1'
