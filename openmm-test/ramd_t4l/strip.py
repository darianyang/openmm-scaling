import mdtraj as md

# === INPUT FILES ===
traj_file = 'ramd_trajectory.dcd'     # your OpenMM trajectory
topology_file = 't4l-bnz_solv.pdb'   # or topology.prmtop

# === OUTPUT FILE ===
output_file = 'stripped_imaged_trajectory_2ps.dcd'
output_pdb_file = 'stripped.pdb'

# === Load trajectory ===
print("Loading trajectory...")
traj = md.load(traj_file, top=topology_file)

# === Image into primary unit cell ===
print("Imaging trajectory...")
traj.image_molecules(inplace=True)

# === Select only protein (and/or ligand, optional) ===
print("Stripping water and ions...")
# Keep protein only; modify this if you want to keep more
#atom_indices = traj.topology.select('protein')
atom_indices = traj.topology.select('not water and not resname NA CL K CA MG')
stripped_traj = traj.atom_slice(atom_indices)

# === Save new trajectory ===
print(f"Saving stripped trajectory to: {output_file}")
stripped_traj.save_dcd(output_file)

# === Save first frame as PDB ===
print(f"Saving first frame to PDB: {output_pdb_file}")
stripped_traj[0].save_pdb(output_pdb_file)

print("Done.")

