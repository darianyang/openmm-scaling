
from sys import stdout

from openmm import *
from openmm.app import *
from openmm.unit import *

from copy import deepcopy

# Function to add backbone position restraints
def add_backbone_posres(system, positions, atoms, restraint_force):
  force = CustomExternalForce("k*periodicdistance(x, y, z, x0, y0, z0)^2")
  force_amount = restraint_force * kilocalories_per_mole/angstroms**2
  force.addGlobalParameter("k", force_amount)
  force.addPerParticleParameter("x0")
  force.addPerParticleParameter("y0")
  force.addPerParticleParameter("z0")
  for i, (atom_crd, atom) in enumerate(zip(positions, atoms)):
    if atom.name in  ('CA', 'C', 'N'):
      force.addParticle(i, atom_crd.value_in_unit(nanometers))
  posres_sys = deepcopy(system)
  posres_sys.addForce(force)
  return posres_sys

# Set up 
#pdb = PDBFile(fixed_pdb_file)
#forcefield = ForceField('amber99sb.xml', 'tip3p.xml')
#modeller = Modeller(pdb.topology, pdb.positions)
#modeller.addSolvent(forcefield, padding=1.0*nanometers)
#system = forcefield.createSystem(modeller.topology, nonbondedMethod=app.PME,
#    nonbondedCutoff=1.0*nanometers, constraints=app.HBonds, rigidWater=True,
#    ewaldErrorTolerance=0.0005)
# Load coordinates from the PDB file
pdb = PDBFile('t4l-bnz_solv.pdb')
# Load the system, define the integrator, and create the simulation
with open('system.xml') as input:
    system = XmlSerializer.deserialize(input.read())

#System preperation 
posres_sys = add_backbone_posres(system, pdb.positions, pdb.topology.atoms(), 100)
integrator = LangevinIntegrator(300*kelvin, 1/picosecond, 0.002*picoseconds)
integrator.setConstraintTolerance(0.00001)
simulation = Simulation(pdb.topology, posres_sys, integrator)
simulation.reporters.append(
    StateDataReporter(
        stdout,
        10000,
        step=True,
        potentialEnergy=True,
        temperature=True,
        volume=True,
        density=True,
        speed=True,
    )
)

print("Platform used:", simulation.context.getPlatform().getName())

#Minimize
print('Minimizing...')
simulation.context.setPositions(pdb.positions)
simulation.minimizeEnergy()
simulation.step(3500)

#WarmUp with a NVT run.  Slowly warm up temperature - every 1000 steps raise the temperature by 5 K, ending at 300 K
simulation.context.setVelocitiesToTemperature(5*kelvin)
print('Warming up the system...')
T = 5
mdsteps = 50000
for i in range(60):
  simulation.step(int(mdsteps/60) )
  temperature = (T+(i*T))*kelvin 
  integrator.setTemperature(temperature)


#NPT equilibration, reducing backbone constraints
mdsteps = 500000
#mdsteps = 50000
#barostat = system.addForce(MonteCarloBarostat(1*atmosphere, 300*kelvin))
barostat = posres_sys.addForce(MonteCarloBarostat(1*atmosphere, 300*kelvin))
simulation.context.reinitialize(True)
print('Running NPT equilibration...')
for i in range(100):
  simulation.step(int(mdsteps/100))
  simulation.context.setParameter('k', (float(99.02-(i*0.98))*kilocalories_per_mole/angstroms**2))
# reduce force all the way to zero
simulation.context.setParameter('k', 0)

# save the equilibration results to file : state is platform independent but less precise, checkpoint file
simulation.saveState(('eq.state'))
simulation.saveCheckpoint(('eq.chk'))

# Load checkpoint
# reset step and time counters
simulation.loadCheckpoint(('eq.chk'))
eq_state = simulation.context.getState(getVelocities=True, getPositions=True)
positions = eq_state.getPositions()
velocities = eq_state.getVelocities()
integrator = LangevinIntegrator(300*kelvin, 1/picosecond, 0.002*picoseconds)
integrator.setConstraintTolerance(0.00001)
simulation = Simulation(pdb.topology, system, integrator)
simulation.context.setPositions(positions)
simulation.context.setVelocities(velocities)

# append reporters
simulation.reporters.append(
    DCDReporter(('10ns_traj.dcd'), 1000))
simulation.reporters.append(
    StateDataReporter(
        stdout,
        10000,
        step=True,
        potentialEnergy=True,
        temperature=True,
        progress=True,
        remainingTime=True,
        speed=True,
        totalSteps=mdsteps,
        separator='\t'
        )
    )
simulation.reporters.append(
    PDBReporter(
        ('10ns_production_run_snapshots.pdb'),
        reportInterval = 10000
    )
)

# run production simulation fpr 10ns
#mdsteps = 20000000
mdsteps = 2000000
print('Running Production...')
simulation.step(mdsteps)
print('Done!')
simulation.saveState(('sim_10ns.state'))
simulation.saveCheckpoint(('sim_10ns.chk'))

