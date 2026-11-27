"""One rebuild, as run by MESA's rn and re scripts when run_star_extras has asked for one:
surface composition -> full mixture -> new tables -> installed for MESA -> restart."""

import argparse
import os

import yaml

from adaptive_opacity.builders import make_builder
from adaptive_opacity.composition import (build_normalized_abundances, load_mixture,
										  read_surface_composition, write_composition)
from adaptive_opacity.restart import handle_restart_and_execute
from adaptive_opacity.tables import clear_kap_cache, install_tables

DEFAULTS = {
	'surface_composition': 'src/surface_composition.txt',
	'composition_out': 'LOGS/composition_for_tables.csv',
	'build_dir': 'table_build',
	'tables': 'custom_opacities',
	'cache_patterns': ['lowT*.bin'],
	'trigger_log': 'LOGS/opacity_trigger_log.txt',
	'photos': 'photos',
	'restart_command': './re',
}


def read_config(path):
	"""adaptive_opacity.yaml with the defaults filled in."""
	with open(path) as f:
		cfg = yaml.safe_load(f) or {}
	for k, v in DEFAULTS.items():
		cfg.setdefault(k, v)
	for k in ('reference_mixture', 'builder'):
		if k not in cfg:
			raise SystemExit(f'{path}: "{k}" is missing')
	return cfg


def rebuild(cfg, restart=True):
	"""Makes and installs the tables for the current surface composition, then restarts."""
	standard_abunds = load_mixture(cfg['reference_mixture'])
	surface_abunds, z_zone, z_init = read_surface_composition(cfg['surface_composition'])
	normalized_abun = build_normalized_abundances(standard_abunds, surface_abunds, z_zone, z_init)
	os.makedirs(os.path.dirname(cfg['composition_out']) or '.', exist_ok=True)
	write_composition(cfg['composition_out'], normalized_abun, z_zone, z_init)
	make_builder(cfg).build(cfg['composition_out'], cfg['build_dir'])
	install_tables(cfg['build_dir'], cfg['tables'])
	clear_kap_cache(tuple(cfg['cache_patterns']))
	if restart:
		return handle_restart_and_execute(cfg['trigger_log'], cfg['photos'], cfg['restart_command'])


def main(argv=None):
	"""Command line: update-opacities, as the rn and re scripts call it."""
	p = argparse.ArgumentParser(prog='update-opacities',
	                            description='Rebuild the low-T opacity tables for the current surface '
	                                        'composition of a MESA run and restart it.')
	p.add_argument('--config', default='adaptive_opacity.yaml', help='configuration file')
	p.add_argument('--no-restart', action='store_true', help='install the tables but do not restart MESA')
	a = p.parse_args(argv)
	rebuild(read_config(a.config), restart=not a.no_restart)
