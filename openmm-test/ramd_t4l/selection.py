import mdtraj as md
import numpy as np

# Load the PDB file
traj = md.load_pdb('t4l-bnz_solv.pdb')

# Get the topology
top = traj.topology

# Define ligand residue name(s) adjust to match your file (e.g., 'BEN' for benzene)
ligand_resnames = ['UNK']

# Select ligand atoms
ligand_atoms = [atom.index for atom in top.atoms if atom.residue.name in ligand_resnames]

# Select only heavy atoms of the ligand (non-hydrogen)
ligand_heavy_atoms = [atom.index for atom in top.atoms 
                      if atom.residue.name in ligand_resnames and atom.element.symbol != 'H']

# Select Cα atoms in the protein
ca_atoms = [atom.index for atom in top.atoms if atom.name == 'CA' and atom.residue.is_protein]

# Compute all pairwise distances between ligand atoms and CA atoms
pairs = np.array([[lig_atom, ca_atom] for lig_atom in ligand_atoms for ca_atom in ca_atoms])
distances = md.compute_distances(traj, pairs, periodic=False)

# Find CA atoms within 0.6 nm of any ligand atom
within_cutoff = distances[0] < 0.6  # assuming one frame
nearby_ca_indices = np.unique([ca_atoms[i % len(ca_atoms)] for i, flag in enumerate(within_cutoff) if flag])

# Print results
print("Cα atoms within 0.5 nm of ligand:",list(nearby_ca_indices))
print("Heavy atom indices of ligand:", list(ligand_heavy_atoms))

