
# OpenMM imports
import openmm.app as app
import openmm as mm
import openmm.unit as unit
from openmmforcefields.generators import SMIRNOFFTemplateGenerator

# OpenFF-toolkit imports
from openff.toolkit import Molecule
from openff.toolkit import Topology as offTopology
from openff.units.openmm import to_openmm as offquantity_to_openmm

protein_path = "lysozyme.pdb"
ligand_path = "benzene.sdf"

# Load a molecule from a SDF file
ligand = Molecule.from_file(ligand_path)

# Load the protein from a PDB file
protein_pdb = app.PDBFile(protein_path)

# Create the SMIRNOFF template generator with the default force field
smirnoff = SMIRNOFFTemplateGenerator(molecules=ligand)

# We can check which version of the force field is being used
print(smirnoff.smirnoff_filename)

# Create an OpenMM ForceField object with AMBER ff14SB and TIP3P
ff = app.ForceField('amber/protein.ff14SB.xml', 'amber/tip3p_standard.xml')

# Add in the SMIRNOFF template generator
ff.registerTemplateGenerator(smirnoff.generator)

# Make an OpenMM Modeller object with the protein
modeller = app.Modeller(protein_pdb.topology, protein_pdb.positions)

# Make an OpenFF Topology of the ligand
ligand_off_topology = offTopology.from_molecules(molecules=[ligand])

# Convert it to an OpenMM Topology
ligand_omm_topology = ligand_off_topology.to_openmm()

# Get the positions of the ligand
ligand_positions = offquantity_to_openmm(ligand.conformers[0])

# Add the ligand to the Modeller
modeller.add(ligand_omm_topology, ligand_positions)

# Solvate
modeller.addSolvent(ff, padding=1.0*unit.nanometer, ionicStrength=0.15*unit.molar)

# Create the system, define the integrator, and create the simulation
system = ff.createSystem(modeller.topology, nonbondedMethod=app.PME, constraints=app.HBonds)
integrator = mm.LangevinMiddleIntegrator(300*unit.kelvin, 1/unit.picosecond, 0.002*unit.picoseconds)
simulation = app.Simulation(modeller.topology, system, integrator)

# set positions
simulation.context.setPositions(modeller.positions)

# minimization
#simulation.minimizeEnergy(maxIterations=100)

print('Saving...')
with open('system.xml', 'w') as output:
    output.write(mm.XmlSerializer.serialize(system))
positions = simulation.context.getState(getPositions=True).getPositions()
app.pdbfile.PDBFile.writeFile(simulation.topology, positions, open('t4l-bnz_solv.pdb', 'w'))
print('Done')
