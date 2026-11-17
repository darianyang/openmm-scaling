from sys import stdout

# OpenMM imports
import openmm.app as app
import openmm as mm
import openmm.unit as unit

# Load coordinates from the PDB file
pdb = app.pdbfile.PDBFile('t4l-bnz_solv.pdb')

# Load the system, define the integrator, and create the simulation
with open('system.xml') as input:
    system = mm.XmlSerializer.deserialize(input.read())

# Set up a basic integrator
integrator = mm.LangevinMiddleIntegrator(300*unit.kelvin, 1/unit.picosecond, 0.002*unit.picoseconds)

# Set up the simulation using the topology from the PDB and the loaded system
# by default will try to select the fastest available platform already
#simulation = app.Simulation(pdb.topology, system, integrator)

# (Optional) Set up a platform (e.g., CUDA if available)
platform = mm.Platform.getPlatformByName('CUDA')
simulation = app.Simulation(pdb.topology, system, integrator, platform)

print("Platform used:", simulation.context.getPlatform().getName())

# Set particle positions from the PDB
simulation.context.setPositions(pdb.positions)


print("Minimizing energy...")
simulation.minimizeEnergy(maxIterations=100)

simulation.context.setVelocitiesToTemperature(300*unit.kelvin)

# add barostat (NPT)
system.addForce(mm.MonteCarloBarostat(1*unit.atmosphere, 300*unit.kelvin))
simulation.context.reinitialize(True)

#simulation.reporters.append(app.PDBReporter('traj.pdb', 100))
simulation.reporters.append(app.DCDReporter('traj.dcd', 100))

simulation.reporters.append(app.StateDataReporter(stdout, 100, step=True,
        potentialEnergy=True, temperature=True, speed=True))

print("Running simulation...")
simulation.step(1000)
