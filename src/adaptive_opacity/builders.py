"""Table builders: whatever makes a set of opacity tables for a given composition.

A builder is any object with build(composition_file, out_dir) that leaves a full set of
tables in MESA's lowT_*.data format in out_dir. Two are included:

CommandBuilder       runs a command of your own (the opacity code you use)
NearestBuilder  picks the closest set from a library of sets made in advance; it needs
					 no opacity code, so the whole loop can be tested anywhere
"""

import glob
import os
import shlex
import shutil
import subprocess


def quote(text):
	"""Quotes one path for the shell: cmd.exe on Windows (it does not read single quotes),
	the POSIX shell elsewhere."""
	if os.name == 'nt':
		return subprocess.list2cmdline([text])
	return shlex.quote(text)


class CommandBuilder:
	"""Runs a command that turns a composition file into tables.

	command may contain {composition} and {out}, which are replaced by the composition file
	and the output folder, e.g. 'python3 /path/to/your_opacity_code.py {composition} {out}'.
	"""

	def __init__(self, command, pattern='*.data'):
		"""pattern matches the table files the command writes."""
		self.command = command
		self.pattern = pattern

	def build(self, composition_file, out_dir):
		"""Runs the command for one composition and checks that it left tables in
		out_dir."""
		os.makedirs(out_dir, exist_ok=True)
		for f in glob.glob(os.path.join(out_dir, self.pattern)):
			os.remove(f)
		cmd = self.command.format(composition=quote(composition_file), out=quote(out_dir))
		print(f'Building tables: {cmd}', flush=True)
		status = subprocess.call(cmd, shell=True)
		if status != 0:
			raise RuntimeError(f'table builder exited with status {status}')
		made = glob.glob(os.path.join(out_dir, self.pattern))
		if not made:
			raise RuntimeError(f'table builder wrote no tables ({self.pattern}) to {out_dir}')
		return len(made)


def composition_co(composition_file):
	"""C/O (number) of a composition file written by write_composition."""
	frac = {}
	with open(composition_file) as f:
		for line in f:
			parts = line.strip().split(',')
			if len(parts) == 3 and parts[0].isdigit():
				frac[int(parts[0])] = float(parts[2])
	return frac.get(6, 0.0) / frac[8]


class NearestBuilder:
	"""Copies the set of tables whose C/O is closest to the composition's.

	library holds one folder per set, each with its tables and a file co.txt that contains
	the C/O the set was made for.
	"""

	def __init__(self, library, pattern='*.data'):
		"""Reads co.txt of every set in library."""
		self.sets = []
		for d in sorted(glob.glob(os.path.join(library, '*'))):
			if os.path.exists(os.path.join(d, 'co.txt')):
				self.sets.append((float(open(os.path.join(d, 'co.txt')).read().split()[0]), d))
		if not self.sets:
			raise RuntimeError(f'no table sets (folders with co.txt) in {library}')
		self.pattern = pattern

	def build(self, composition_file, out_dir):
		"""Copies the set nearest in C/O to out_dir."""
		co = composition_co(composition_file)
		best_co, best = min(self.sets, key=lambda s: abs(s[0] - co))
		print(f'C/O {co:.3f}: using the set made for C/O {best_co:.3f} ({best})', flush=True)
		os.makedirs(out_dir, exist_ok=True)
		for f in glob.glob(os.path.join(out_dir, self.pattern)):
			os.remove(f)
		made = glob.glob(os.path.join(best, self.pattern))
		for f in made:
			shutil.copy2(f, out_dir)
		return len(made)


def make_builder(cfg):
	"""The builder named in the configuration (the 'builder' section)."""
	b = cfg['builder']
	if b['type'] == 'command':
		return CommandBuilder(b['command'], b.get('pattern', '*.data'))
	if b['type'] == 'nearest':
		return NearestBuilder(b['library'], b.get('pattern', '*.data'))
	raise ValueError(f"unknown builder type {b['type']!r} (use 'command' or 'nearest')")
