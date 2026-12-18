// Prozorro DASU v1 analysis. Runs in the browser page that holds `R` (monitoring id -> compact row, see protocol).
// Returns aggregate results only. Protocol: docs/benchmarks/prozorro_dasu_v1/protocol.md (+ Amendment 1).
(async () => {
  const NONCOMP = new Set(['reporting', 'negotiation', 'negotiation.quick']);
  const REASONS = ['indicator', 'authorities', 'media', 'fiscal', 'public'];
  const STAGES = ['planning', 'awarding', 'contracting'];
  const rows0 = Object.values(R).sort((a, b) => a.id < b.id ? -1 : 1);
  const raw = rows0.map(r => JSON.stringify(r)).join('\n') + '\n';
  const sha = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(raw))))
    .map(x => x.toString(16).padStart(2, '0')).join('');
  const drop = {no_conclusion: 0, no_tender: 0};
  const rows = [];
  for (const r of rows0) {
    if (r.vo === null || r.vo === undefined) { drop.no_conclusion++; continue; }
    if (!r.t || r.t.err || !r.t.pmt) { drop.no_tender++; continue; }
    const c = r.created.slice(0, 10);
    const split = c < '2023-01-01' ? 'train' : c < '2024-01-01' ? 'val' : 'test';
    const amt = (r.t.cur === 'UAH' && r.t.amt > 0) ? r.t.amt : null;
    const td = (r.t.date || r.t.created || '').slice(0, 7);
    const f = {
      pmt: r.t.pmt, cat: r.t.cat || 'NA', vat: String(r.t.vat), cpv: r.t.cpv ? r.t.cpv.slice(0, 2) : 'NA',
      nitems: String(Math.min(r.t.nitems, 10)), kind: r.t.kind || 'NA', ty: td.slice(0, 4) || 'NA', tm: td.slice(5, 7) || 'NA',
      amtbin: amt ? String(Math.floor(Math.log10(amt) * 2) / 2) : 'NA',
    };
    REASONS.forEach(x => f['r_' + x] = String((r.reasons || []).includes(x)));
    STAGES.forEach(x => f['s_' + x] = String((r.stages || []).includes(x)));
    rows.push({split, f, amt, pmt: r.t.pmt, y1: (r.vt || []).includes('corruptionProcurementMethodType') ? 1 : 0,
               y2: r.vo ? 1 : 0});
  }
  const part = s => rows.filter(r => r.split === s);
  const tr = part('train'), va = part('val'), te = part('test');
  // metrics
  function conf(ys, ps) { let tp = 0, fp = 0, fn = 0, tn = 0; ys.forEach((y, i) => { if (ps[i]) y ? tp++ : fp++; else y ? fn++ : tn++; }); return {tp, fp, fn, tn}; }
  function prf(c) { const p = c.tp + c.fp ? c.tp / (c.tp + c.fp) : 0, r = c.tp + c.fn ? c.tp / (c.tp + c.fn) : 0; return {precision: p, recall: r, f1: p + r ? 2 * p * r / (p + r) : 0}; }
  function ap(ys, s) { const o = s.map((v, i) => [v, ys[i]]).sort((a, b) => b[0] - a[0]); const P = ys.reduce((a, b) => a + b, 0); let tp = 0, sum = 0; o.forEach(([, y], k) => { if (y) { tp++; sum += tp / (k + 1); } }); return P ? sum / P : 0; }
  function bestCut(ys, s) { const cand = Array.from(new Set(s)).sort((a, b) => a - b); let best = {f1: -1, cut: Infinity};
    const step = Math.max(1, Math.floor(cand.length / 2000));
    for (let k = 0; k < cand.length; k += step) { const c = cand[k]; const m = prf(conf(ys, s.map(v => v >= c))); if (m.f1 > best.f1) best = {f1: m.f1, cut: c}; } return best; }
  // seeded RNG (mulberry32)
  function rng(seed) { return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function boot(ys, ps, s, seed = 961, B = 1000) { const g = rng(seed), n = ys.length, out = {precision: [], recall: [], f1: [], ap: []};
    for (let b = 0; b < B; b++) { const yy = [], pp = [], ss = []; for (let i = 0; i < n; i++) { const j = Math.floor(g() * n); yy.push(ys[j]); pp.push(ps[j]); ss.push(s[j]); }
      const m = prf(conf(yy, pp)); out.precision.push(m.precision); out.recall.push(m.recall); out.f1.push(m.f1); out.ap.push(ap(yy, ss)); }
    const q = (a, x) => { a.sort((u, v) => u - v); return a[Math.floor(x * (a.length - 1))]; };
    const ci = {}; for (const k in out) ci[k] = [q(out[k], 0.025), q(out[k], 0.975)]; return ci; }
  function report(ys, s, cut, byType) {
    const ps = s.map(v => v >= cut), c = conf(ys, ps);
    const res = {n: ys.length, positives: ys.reduce((a, b) => a + b, 0), ...c, ...prf(c), ap: ap(ys, s), ci95: boot(ys, ps, s)};
    if (byType) { res.by_method = {}; const types = Array.from(new Set(byType));
      types.forEach(t => { const idx = byType.map((x, i) => x === t ? i : -1).filter(i => i >= 0);
        const cc = conf(idx.map(i => ys[i]), idx.map(i => ps[i])); res.by_method[t] = {n: idx.length, ...cc, ...prf(cc)}; }); }
    return res;
  }
  // R1 rule
  const r1 = r => NONCOMP.has(r.pmt) && r.amt ? r.amt : 0;
  // logistic regression
  const keys = Object.keys(tr[0].f), vocab = {}; let dim = 0;
  tr.forEach(r => keys.forEach(k => { const t = k + '=' + r.f[k]; if (!(t in vocab)) vocab[t] = dim++; }));
  const enc = r => keys.map(k => vocab[k + '=' + r.f[k]]).filter(i => i !== undefined);
  function fit(data, yk) { const X = data.map(enc), Y = data.map(r => r[yk]); const w = new Float64Array(dim + 1), m = new Float64Array(dim + 1), v = new Float64Array(dim + 1);
    const lr = 0.05, l2 = 1e-3, b1 = 0.9, b2 = 0.999;
    for (let ep = 1; ep <= 400; ep++) { const g = new Float64Array(dim + 1);
      for (let i = 0; i < X.length; i++) { let z = w[dim]; for (const j of X[i]) z += w[j]; const p = 1 / (1 + Math.exp(-z)), e = p - Y[i]; g[dim] += e; for (const j of X[i]) g[j] += e; }
      for (let j = 0; j <= dim; j++) { const gj = g[j] / X.length + (j < dim ? l2 * w[j] : 0); m[j] = b1 * m[j] + (1 - b1) * gj; v[j] = b2 * v[j] + (1 - b2) * gj * gj;
        w[j] -= lr * (m[j] / (1 - b1 ** ep)) / (Math.sqrt(v[j] / (1 - b2 ** ep)) + 1e-8); } }
    return r => { let z = w[dim]; for (const j of enc(r)) z += w[j]; return 1 / (1 + Math.exp(-z)); }; }
  const out = {protocol: 'docs/benchmarks/prozorro_dasu_v1/protocol.md (+Amendment 1)', rows_sha256: sha, rows_downloaded: rows0.length,
               dropped: drop, used: rows.length, split_sizes: {train: tr.length, val: va.length, test: te.length},
               split_positive_rate: {}, results: {}};
  for (const yk of ['y1', 'y2']) {
    out.split_positive_rate[yk] = Object.fromEntries([['train', tr], ['val', va], ['test', te]].map(([n, d]) => [n, d.reduce((a, r) => a + r[yk], 0) / d.length]));
    const res = {};
    if (yk === 'y1') { const tv = tr.concat(va); const bc = bestCut(tv.map(r => r.y1), tv.map(r1)); res.R1_rule = {cut_uah: bc.cut, trainval_f1: bc.f1, test: report(te.map(r => r.y1), te.map(r1), bc.cut, te.map(r => r.pmt))}; }
    const model = fit(tr, yk); const bc = bestCut(va.map(r => r[yk]), va.map(model));
    res.logreg = {threshold: bc.cut, val_f1: bc.f1, val_ap: ap(va.map(r => r[yk]), va.map(model)), test: report(te.map(r => r[yk]), te.map(model), bc.cut, te.map(r => r.pmt))};
    const ys = te.map(r => r[yk]); res.flag_all = {test: {...prf(conf(ys, ys.map(() => true))), positive_rate: ys.reduce((a, b) => a + b, 0) / ys.length}};
    out.results[yk] = res;
  }
  window.OUT = out;
  return JSON.stringify(out);
})()
