"""Physical sanity check: stock OpenMM vs cuPotential on the benchmark systems.

1. Single-point potential energy at the input coordinates (mixed precision).
2. Short NPT run (same settings as benchmark.py) -> mean PE, density, final volume.

The plugin uses a different Coulomb splitting (C2 prolate) and no dispersion
correction, so energies are expected to differ at the ~1e-4 relative level, not
bit-for-bit. What we want to see: comparable energies and stable, matching density.
"""
import sys, time
import numpy as np
import openmm as mm, openmm.app as app, openmm.unit as unit
import nv_openmm_plugin as nv

T = 300 * unit.kelvin
NSTEPS = int(sys.argv[1]) if len(sys.argv) > 1 else 25000  # 100 ps @ 4 fs
CUTOFF = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0  # nm


def build(test):
    if test == 'pme':
        ff = app.ForceField('amber99sb.xml', 'tip3p.xml'); pdb = app.PDBFile('5dfr_solv-cube_equil.pdb')
    else:
        ff = app.ForceField('amber14/protein.ff14SB.xml', 'amber14/lipid17.xml', 'amber14/tip3p.xml'); pdb = app.PDBFile('apoa1.pdb')
    system = ff.createSystem(pdb.topology, nonbondedMethod=app.PME, nonbondedCutoff=CUTOFF,
                             constraints=app.HBonds, hydrogenMass=1.5 * unit.amu)
    return system, pdb


def make(system, engine, npt):
    s = mm.XmlSerializer.deserialize(mm.XmlSerializer.serialize(system))
    if engine == 'cupotential':
        for i, f in reversed(list(enumerate(s.getForces()))):
            if isinstance(f, mm.NonbondedForce):
                s.addForce(nv.NonbondedForce(f)); s.removeForce(i)
            elif isinstance(f, mm.CMMotionRemover):
                s.removeForce(i)
        integ = nv.LangevinMiddleIntegrator(T, 1 / unit.picosecond, 0.004 * unit.picoseconds)
        if npt: s.addForce(nv.MonteCarloBarostat(1 * unit.bar, T, frequency=100))
    else:
        integ = mm.LangevinMiddleIntegrator(T, 1 / unit.picosecond, 0.004 * unit.picoseconds)
        if npt: s.addForce(mm.MonteCarloBarostat(1 * unit.bar, T, 100))
    integ.setConstraintTolerance(1e-5)
    return s, integ


for test in ('pme', 'apoa1pme'):
    system, pdb = build(test)
    mass = sum(system.getParticleMass(i).value_in_unit(unit.dalton) for i in range(system.getNumParticles()))
    print(f'\n=== {test}: {system.getNumParticles()} atoms, cutoff {CUTOFF} nm ===')
    for engine in ('stock', 'cupotential'):
        # single point
        s, integ = make(system, engine, npt=False)
        ctx = mm.Context(s, integ, mm.Platform.getPlatformByName('CUDA'), {'Precision': 'mixed'})
        ctx.setPositions(pdb.positions)
        e0 = ctx.getState(getEnergy=True).getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole)
        del ctx, integ
        # short NPT
        s, integ = make(system, engine, npt=True)
        ctx = mm.Context(s, integ, mm.Platform.getPlatformByName('CUDA'), {'Precision': 'single'})
        ctx.setPositions(pdb.positions); ctx.setVelocitiesToTemperature(T, 2026)
        pes, dens = [], []
        t0 = time.time()
        nblk = 50
        for _ in range(nblk):
            integ.step(NSTEPS // nblk)
            st = ctx.getState(getEnergy=True)
            v = st.getPeriodicBoxVolume().value_in_unit(unit.nanometer ** 3)
            pes.append(st.getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole))
            dens.append(mass * 1.66054e-3 / v)  # amu/nm^3 -> g/cm^3
        half = nblk // 2
        print(f'{engine:12s} E0={e0:14.1f} kJ/mol | NPT {NSTEPS*0.004:.0f} ps: '
              f'<PE>={np.mean(pes[half:]):14.1f}  <rho>={np.mean(dens[half:]):.4f} g/cc  '
              f'finite={np.all(np.isfinite(pes))}  ({time.time()-t0:.0f}s)')
        del ctx, integ
