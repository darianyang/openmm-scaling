import matplotlib.pyplot as plt
import json

plt.style.use('~/github/wedap/styles/default.mplstyle')

def load_json(filename):
    with open(filename, 'r') as f:
        data = json.load(f)
    return data['benchmarks'][0]['ns_per_day']

def load_benchmarks(dir=".", system='pme', num_sims=[1, 2, 4, 6, 8]):
    all_results = {}
    for sims in num_sims:
        filename = f'benchmark_{system}_{sims}sims.json'
        results = load_json(f'{dir}/{filename}')
        all_results[sims] = results
    return all_results

def plot_benchmark(results, ref_results=None, title=None, savefig=None, ylim=None):
    threads = list(results.keys())
    ns_per_day = list(results.values())
    # agg results by multiplying ns/day by number of threads
    agg_ns_per_day = [n * t for n, t in zip(ns_per_day, threads)]

    plt.figure(figsize=(6, 4))
    plt.plot(threads, agg_ns_per_day, marker='o', label='With MPS')
    if ref_results:
        ref_threads = list(ref_results.keys())
        ref_ns_per_day = list(ref_results.values())
        ref_agg_ns_per_day = [n * t for n, t in zip(ref_ns_per_day, ref_threads)]
        plt.plot(ref_threads, ref_agg_ns_per_day, marker='o', label='Without MPS', color='k')
        
    plt.title(title)
    plt.xlabel('MPS Processes')
    plt.ylabel('Aggregate Throughput (ns/day)')
    #plt.xticks(threads)
    #plt.ylim(0, 1600)
    if ylim:
        plt.ylim(ylim)
    plt.grid(True)
    # add linear scale line for ideal scaling
    ideal_scaling = [agg_ns_per_day[0] * t for t in threads]
    plt.plot(threads, ideal_scaling, linestyle='--', color='gray', label='Linear Scaling')
    #plt.yscale('log')  # Use logarithmic scale for better visualization
    
    plt.legend(frameon=False, loc='lower right')
    plt.tight_layout()
    if savefig:
        plt.savefig(savefig)
    plt.show()

if __name__ == "__main__":
    #plot_benchmark(results)
    # TODO: plot with ref
    results = load_benchmarks(dir="n02_mps", system='pme', num_sims=[1, 2, 4, 6, 8])
    ref_results = load_benchmarks(dir="n05_nmps", system='pme', num_sims=[1, 2, 4])
    plot_benchmark(results, ref_results=ref_results, title='DHFR (23,558 atoms)', savefig='dhfr_benchmark_line.pdf', ylim=(1000, 6000))

    results = load_benchmarks(dir="n02_mps", system='apoa1pme', num_sims=[1, 2, 4, 6, 8])
    ref_results = load_benchmarks(dir="n05_nmps", system='apoa1pme', num_sims=[1, 2, 4])
    plot_benchmark(results, ref_results=ref_results, title='ApoA1 (92,236 atoms)', savefig='apoA1_benchmark_line.pdf', ylim=(600, 1200))