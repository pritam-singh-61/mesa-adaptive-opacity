"""Surface composition from MESA, turned into the full mixture that a table builder needs.

MESA follows only the isotopes of its nuclear network. The metals outside the network keep
the ratios of a reference mixture, scaled to the initial metallicity; the metals inside it
keep MESA's ratios, scaled so that all metals add up to MESA's surface Z.
"""

import csv
import re

ELEMENT_MAP = {
	'h': 1, 'he': 2, 'li': 3, 'be': 4, 'b': 5, 'c': 6, 'n': 7, 'o': 8, 'f': 9, 'ne': 10,
	'na': 11, 'mg': 12, 'al': 13, 'si': 14, 'p': 15, 's': 16, 'cl': 17, 'ar': 18, 'k': 19, 'ca': 20,
	'sc': 21, 'ti': 22, 'v': 23, 'cr': 24, 'mn': 25, 'fe': 26, 'co': 27, 'ni': 28, 'cu': 29, 'zn': 30,
	'ga': 31, 'ge': 32, 'as': 33, 'se': 34, 'br': 35, 'kr': 36, 'rb': 37, 'sr': 38, 'y': 39, 'zr': 40,
	'nb': 41, 'mo': 42, 'tc': 43, 'ru': 44, 'rh': 45, 'pd': 46, 'ag': 47, 'cd': 48, 'in': 49, 'sn': 50,
	'sb': 51, 'te': 52, 'i': 53, 'xe': 54, 'cs': 55, 'ba': 56, 'la': 57, 'ce': 58, 'pr': 59, 'nd': 60,
	'pm': 61, 'sm': 62, 'eu': 63, 'gd': 64, 'tb': 65, 'dy': 66, 'ho': 67, 'er': 68, 'tm': 69, 'yb': 70,
	'lu': 71, 'hf': 72, 'ta': 73, 'w': 74, 're': 75, 'os': 76, 'ir': 77, 'pt': 78, 'au': 79, 'hg': 80,
	'tl': 81, 'pb': 82, 'bi': 83, 'po': 84, 'at': 85, 'rn': 86, 'fr': 87, 'ra': 88, 'ac': 89, 'th': 90,
	'pa': 91, 'u': 92, 'np': 93, 'pu': 94, 'am': 95, 'cm': 96, 'bk': 97, 'cf': 98, 'es': 99
}

ATOMIC_WEIGHTS = [
	1.008, 4.0026, 6.939, 9.013, 10.81, 12.01, 14.01, 16.00, 19.00, 20.18,
	22.99, 24.31, 26.98, 28.09, 30.98, 32.07, 35.45, 39.95, 39.10, 40.08,
	44.96, 47.90, 50.94, 52.00, 54.94, 55.85, 58.94, 58.71, 63.55, 65.37,
	69.72, 72.60, 74.92, 78.96, 79.91, 83.80, 85.48, 87.63, 88.91, 91.22,
	92.91, 95.95, 99.00, 101.1, 102.9, 106.4, 107.9, 112.4, 114.8, 118.7,
	121.8, 127.6, 126.9, 131.3, 132.9, 137.4, 138.9, 140.1, 140.9, 144.3,
	147.0, 150.4, 152.0, 157.3, 158.9, 162.5, 164.9, 167.3, 168.9, 173.0,
	175.0, 178.5, 181.0, 183.9, 186.3, 190.2, 192.2, 195.1, 197.0, 200.6,
	204.4, 207.2, 209.0, 210.0, 211.0, 222.0, 223.0, 226.1, 227.1, 232.0,
	231.0, 238.0, 237.0, 244.0, 243.0, 247.0, 247.0, 251.0, 254.0
]


def load_mixture(path):
	"""NUMBER fractions (sum = 1) of a reference mixture for the elements Z = 1..99.

	The file is a csv with the columns Z and log_eps (abundance by number on the scale where
	hydrogen is 12, as solar mixtures are usually quoted). Elements that are not listed get
	zero. Use the same mixture that the opacity tables of the run were made with.
	"""
	abund = [0.0] * 99
	with open(path, newline='') as f:
		for row in csv.DictReader(f):
			z = int(row['Z'])
			if 1 <= z <= 99:
				abund[z - 1] = 10 ** (float(row['log_eps']) - 12)
	total = sum(abund)
	if total <= 0:
		raise ValueError(f'No abundances read from {path}')
	return [a / total for a in abund]


def read_surface_composition(filename = 'src/surface_composition.txt'):
	"""Surface mass fractions written by run_star_extras: ({isotope: X}, Z of the surface
	zone, initial Z)."""
	surface_abunds = {}
	with open(filename, 'r', encoding='utf-8', errors='ignore') as f:
		for line in f:
			line_str = line.strip()
			if line_str.startswith('# Z_zone'):
				z_zone = float(line_str.split()[2])
			elif line_str.startswith('# Z_init'):
				z_init = float(line_str.split()[2])
			elif not line_str.startswith('#'):
				parts = line_str.split()
				if len(parts) == 2:
					isotope_name = parts[0].lower()
					frac = float(parts[1])
					surface_abunds[isotope_name] = frac
	return surface_abunds, z_zone, z_init


def build_normalized_abundances(abunds_standard,surface_abunds,z_zone,z_init):
	"""NUMBER fractions (sum = 1) for elements Z=1..99.

	abunds_standard : NUMBER fractions of the reference mixture (load_mixture)
	surface_abunds  : {isotope: MASS fraction} from MESA, outermost cell
	z_zone          : MESA surface metal mass fraction  (Z = 1 - X - Y)
	z_init          : initial metal mass fraction of the model
	"""
	n_el = 99

	# --- reference mixture converted to MASS fractions -------------------
	m_std = [abunds_standard[j] * ATOMIC_WEIGHTS[j] for j in range(n_el)]
	X_std = [m / sum(m_std) for m in m_std]
	Z_std = sum(X_std[2:])          # computed from the file, not hard-coded

	# --- MESA surface composition, summed per element (mass fractions) ---
	mesa_X = [0.0] * n_el
	in_net = [False] * n_el
	pattern = re.compile(r'^([a-zA-Z]+)\d*$')
	for isotope_name, frac in surface_abunds.items():
		match = pattern.match(isotope_name.lower())
		if match:
			z_num = ELEMENT_MAP.get(match.group(1))
			if z_num and 1 <= z_num <= n_el:
				mesa_X[z_num - 1] += frac
				in_net[z_num - 1] = True

	# --- metals NOT in the network: reference ratios, scaled to Z_init ----
	nonnet_scale = z_init / Z_std
	X_final = [0.0] * n_el
	for j in range(2, n_el):
		if not in_net[j]:
			X_final[j] = X_std[j] * nonnet_scale
	sum_notin = sum(X_final)

	# --- metals IN the network: keep MESA's ratios, fix the total --------
	sum_in = sum(mesa_X[j] for j in range(2, n_el) if in_net[j])
	if sum_in <= 0.0:
		raise ValueError('No metals found in the surface composition')
	net_scale = (z_zone - sum_notin) / sum_in
	if net_scale <= 0.0:
		raise ValueError(f'net_scale = {net_scale:.4f} <= 0: non-network metals '
		                 f'({sum_notin:.5f}) exceed Z_zone ({z_zone:.5f})')
	for j in range(2, n_el):
		if in_net[j]:
			X_final[j] = mesa_X[j] * net_scale

	# --- H and He straight from MESA -------------------------------------
	X_final[0] = mesa_X[0]
	X_final[1] = mesa_X[1]

	total_mass_sum = sum(X_final)
	print(f'Z_std(reference): {Z_std:.6f}, Z_init: {z_init:.6f}, Z_zone: {z_zone:.6f}, '
	      f'nonnet_scale: {nonnet_scale:.5f}, net_scale: {net_scale:.5f}')
	print(f'NEW ABUNDANCES - Mass Fraction Sum X+Y+Z = {total_mass_sum:.6f}')
	if abs(total_mass_sum - 1.0) > 1e-4:
		raise ValueError(f'Mass fractions sum to {total_mass_sum:.6f}, expected 1')

	# --- mass fractions -> number fractions ------------------------------
	abun_num = [X_final[j] / ATOMIC_WEIGHTS[j] for j in range(n_el)]
	abun_tot = sum(abun_num)
	abun_num = [v / abun_tot for v in abun_num]

	# --- C/O check (Z=6, Z=8) --------------------------------------------
	if abun_num[7] > 0:
		print(f'C/O (number) going into the table builder: {abun_num[5] / abun_num[7]:.4f}')
	return abun_num


def write_composition(path, abun_num, z_zone, z_init):
	"""Writes the mixture for a table builder: one line per element with Z, symbol and NUMBER
	fraction, after two header lines with the surface and initial metallicity."""
	symbol = {v: k for k, v in ELEMENT_MAP.items()}
	with open(path, 'w') as f:
		f.write(f'# Z_zone {z_zone:.16e}\n')
		f.write(f'# Z_init {z_init:.16e}\n')
		f.write('Z,element,number_fraction\n')
		for j, v in enumerate(abun_num):
			f.write(f'{j + 1},{symbol[j + 1]},{v:.10e}\n')
