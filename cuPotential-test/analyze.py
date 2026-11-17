"""Aggregate + plot the cuPotential x MPS sweep in results/{mps,nomps}/.

Each concurrent sim wrote its own json, so aggregate throughput = sum over sims.
Outputs: results/summary.csv, results/summary.md, cupotential_mps_benchmark.{pdf,png}
"""
import glob, json, os, re
from collections import defaultdict
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, 'results')
TESTS = {'pme': 'DHFR (23,558 atoms)', 'apoa1pme': 'ApoA1 (92,224 atoms)'}
ENGINES = {'stock': 'Stock OpenMM', 'cupotential': 'cuPotential'}
MODES = {'nomps': 'no MPS', 'mps': 'MPS'}
COLOR = {'stock': '#2a78d6', 'cupotential': '#eb6834'}   # categorical slots 1, 2
STYLE = {'nomps': dict(ls='--', marker='s', mfc='white'), 'mps': dict(ls='-', marker='o')}

# data[(mode, engine, test)][N] = list of per-sim ns/day
data = defaultdict(dict)
pat = re.compile(r'(stock|cupotential)_(\w+?)_(\d+)sims_r(\d+)\.json$')
for mode in MODES:
    for f in glob.glob(os.path.join(RES, mode, '*.json')):
        m = pat.search(os.path.basename(f))
        if not m:
            continue
        eng, test, n, _ = m.groups()
        b = json.load(open(f))['benchmarks']
        if b:
            data[(mode, eng, test)].setdefault(int(n), []).append(b[0]['ns_per_day'])

rows = []
for (mode, eng, test), byN in sorted(data.items()):
    for n, vals in sorted(byN.items()):
        complete = len(vals) == n
        rows.append(dict(test=test, engine=eng, mode=mode, nsims=n, n_ok=len(vals),
                         agg=sum(vals), per_sim=sum(vals) / len(vals), complete=complete))

ref = {(r['test']): r['agg'] for r in rows if r['engine'] == 'stock' and r['mode'] == 'nomps' and r['nsims'] == 1}
for r in rows:
    r['vs_stock_1sim'] = r['agg'] / ref[r['test']] if r['test'] in ref else float('nan')

with open(os.path.join(RES, 'summary.csv'), 'w') as fh:
    fh.write('test,engine,mode,nsims,n_ok,aggregate_ns_day,per_sim_ns_day,x_vs_stock_1sim_noMPS\n')
    for r in rows:
        fh.write(f"{r['test']},{r['engine']},{r['mode']},{r['nsims']},{r['n_ok']},{r['agg']:.1f},{r['per_sim']:.1f},{r['vs_stock_1sim']:.2f}\n")

# markdown pivot: rows = N, cols = engine x mode (aggregate ns/day)
md = []
for test, title in TESTS.items():
    ns = sorted({r['nsims'] for r in rows if r['test'] == test})
    if not ns:
        continue
    md.append(f'### {title} — aggregate ns/day (× vs stock, 1 sim, no MPS)\n')
    cols = [(e, m) for e in ENGINES for m in MODES]
    md.append('| sims | ' + ' | '.join(f'{ENGINES[e]} {MODES[m]}' for e, m in cols) + ' |')
    md.append('|---:|' + '---:|' * len(cols))
    for n in ns:
        cells = []
        for e, m in cols:
            r = next((r for r in rows if (r['test'], r['engine'], r['mode'], r['nsims']) == (test, e, m, n)), None)
            cells.append('—' if r is None else f"{r['agg']:.0f} ({r['vs_stock_1sim']:.2f}×){'' if r['complete'] else ' *'}")
        md.append(f'| {n} | ' + ' | '.join(cells) + ' |')
    md.append('')
open(os.path.join(RES, 'summary.md'), 'w').write('\n'.join(md))
print('\n'.join(md))

# plot
fig, axes = plt.subplots(1, len(TESTS), figsize=(11, 4.2))
for ax, (test, title) in zip(axes, TESTS.items()):
    for eng in ENGINES:
        for mode in MODES:
            byN = data.get((mode, eng, test))
            if not byN:
                continue
            ns = sorted(byN)
            ok = [n for n in ns if len(byN[n]) == n]          # every process finished
            bad = [n for n in ns if len(byN[n]) != n]         # >=1 process crashed
            # NaN at crashed N breaks the line, so no trend is drawn across missing data
            ax.plot(ns, [sum(byN[n]) if n in ok else float('nan') for n in ns], color=COLOR[eng], lw=2, ms=8,
                    mec=COLOR[eng], mew=1.5, label=f'{ENGINES[eng]}, {MODES[mode]}', **STYLE[mode])
            if bad:
                ax.plot(bad, [sum(byN[n]) for n in bad], ls='none', marker='X', ms=10,
                        color=COLOR[eng], mec='white', mew=1,
                        label='crashed run (sum of survivors only)')
    ax.set_title(title, fontsize=12)
    ax.set_xlabel('Concurrent simulations on one L40S')
    ax.set_ylabel('Aggregate throughput (ns/day)')
    ax.set_xticks([1, 2, 4, 6, 8])
    ax.set_ylim(0, ax.get_ylim()[1] * 1.05)
    ax.grid(True, color='#e4e3df', lw=0.8)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
h, l = axes[0].get_legend_handles_labels()
uniq = dict(zip(l, h))
crash_key = 'crashed run (sum of survivors only)'
if crash_key in uniq:
    uniq[crash_key] = uniq.pop(crash_key)  # move to end of legend
fig.legend(uniq.values(), uniq.keys(), frameon=False, loc='lower center', ncol=5, fontsize=9)
fig.suptitle('cuPotential × MPS on one L40S — OpenMM 8.4, NPT, PME 1.0 nm, HMR 4 fs, single precision', fontsize=11)
fig.tight_layout(rect=(0, 0.07, 1, 1))
for ext in ('pdf', 'png'):
    fig.savefig(os.path.join(HERE, f'cupotential_mps_benchmark.{ext}'), dpi=150)
print('wrote cupotential_mps_benchmark.{pdf,png}, results/summary.{csv,md}')
