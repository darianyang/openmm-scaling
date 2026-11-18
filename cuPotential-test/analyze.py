"""Aggregate + plot the cuPotential x MPS sweep in <dir>/results/{mps,nomps}/.

Each concurrent sim wrote its own json, so aggregate throughput = sum over sims.
Outputs: <dir>/results/summary.{csv,md}, <dir>/cupotential_mps_benchmark.{pdf,png}

  python analyze.py                                   # 1.0 nm sweep in this dir
  python analyze.py --dir cutoff_9A --cutoff 0.9 --ref-dir . --ref-cutoff 1.0
  python analyze.py --dir cutoff_9A_mixed --cutoff 0.9 --precision mixed --ref-dir cutoff_9A --ref-cutoff 0.9
"""
import argparse, glob, json, os, re
from collections import defaultdict
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ap = argparse.ArgumentParser()
ap.add_argument('--dir', default=os.path.dirname(os.path.abspath(__file__)), help='sweep dir holding results/')
ap.add_argument('--cutoff', default='1.0', help='PME cutoff (nm) of this sweep, for labels')
ap.add_argument('--ref-dir', default=None, help='optional second sweep dir: its MPS curves are overlaid dotted')
ap.add_argument('--ref-cutoff', default='1.0', help='PME cutoff (nm) of the --ref-dir sweep, for labels')
ap.add_argument('--precision', default='single', help='precision of this sweep, for labels')
ap.add_argument('--ref-precision', default='single', help='precision of the --ref-dir sweep, for labels')
args = ap.parse_args()
# legend tag for each sweep: cutoff, plus precision when the two sweeps differ in it
TAG = f'{args.cutoff} nm' + (f', {args.precision}' if args.precision != args.ref_precision else '')
REF_TAG = f'{args.ref_cutoff} nm' + (f', {args.ref_precision}' if args.precision != args.ref_precision else '')
HERE = os.path.abspath(args.dir)
RES = os.path.join(HERE, 'results')
TESTS = {'pme': 'DHFR (23,558 atoms)', 'apoa1pme': 'ApoA1 (92,224 atoms)'}
ENGINES = {'stock': 'Stock OpenMM', 'cupotential': 'cuPotential'}
MODES = {'nomps': 'no MPS', 'mps': 'MPS'}
COLOR = {'stock': '#2a78d6', 'cupotential': '#eb6834'}   # categorical slots 1, 2
STYLE = {'nomps': dict(ls='--', marker='s', mfc='white'), 'mps': dict(ls='-', marker='o')}

pat = re.compile(r'(stock|cupotential)_(\w+?)_(\d+)sims_r(\d+)\.json$')


def load(res_dir):
    """data[(mode, engine, test)][N] = list of per-sim ns/day"""
    data = defaultdict(dict)
    for mode in MODES:
        for f in glob.glob(os.path.join(res_dir, mode, '*.json')):
            m = pat.search(os.path.basename(f))
            if not m:
                continue
            eng, test, n, _ = m.groups()
            b = json.load(open(f))['benchmarks']
            if b:
                data[(mode, eng, test)].setdefault(int(n), []).append(b[0]['ns_per_day'])
    return data


data = load(RES)
refdata = load(os.path.join(os.path.abspath(args.ref_dir), 'results')) if args.ref_dir else {}

rows = []
for (mode, eng, test), byN in sorted(data.items()):
    for n, vals in sorted(byN.items()):
        complete = len(vals) == n
        rows.append(dict(test=test, engine=eng, mode=mode, nsims=n, n_ok=len(vals),
                         agg=sum(vals), per_sim=sum(vals) / len(vals), complete=complete))

# baseline = stock, 1 sim (no-MPS run if present, else the MPS 1-sim run: identical within ~2%)
ref = {}
for mode in ('mps', 'nomps'):
    ref.update({r['test']: r['agg'] for r in rows if r['engine'] == 'stock' and r['mode'] == mode and r['nsims'] == 1})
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
    md.append(f'### {title}, {args.cutoff} nm cutoff, {args.precision} precision — aggregate ns/day (× vs stock, 1 sim)\n')
    cols = [(e, m) for e in ENGINES for m in MODES if (m, e, test) in data]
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
    if refdata:  # overlay the reference sweep's MPS curves, dotted and lighter
        for eng in ENGINES:
            byN = refdata.get(('mps', eng, test))
            if byN:
                ns = sorted(byN)
                ax.plot(ns, [sum(byN[n]) if len(byN[n]) == n else float('nan') for n in ns],
                        color=COLOR[eng], lw=1.5, ls=':', marker='o', ms=5, alpha=0.55,
                        label=f'{ENGINES[eng]}, MPS, {REF_TAG}')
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
if refdata:  # label this sweep's lines with its cutoff too
    uniq = {(k if 'crashed' in k or ' nm' in k else f'{k}, {TAG}'): v for k, v in uniq.items()}
fig.legend(uniq.values(), uniq.keys(), frameon=False, loc='lower center', ncol=min(len(uniq), 5), fontsize=9)
fig.suptitle(f'cuPotential × MPS on one L40S — OpenMM 8.4, NPT, PME {args.cutoff} nm, HMR 4 fs, {args.precision} precision', fontsize=11)
fig.tight_layout(rect=(0, 0.07, 1, 1))
for ext in ('pdf', 'png'):
    fig.savefig(os.path.join(HERE, f'cupotential_mps_benchmark.{ext}'), dpi=150)
print(f'wrote {HERE}/cupotential_mps_benchmark.{{pdf,png}}, {RES}/summary.{{csv,md}}')
