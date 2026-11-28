import os
import sys

import numpy as np
import pytest

from adaptive_opacity.builders import CommandBuilder, NearestBuilder, composition_co, quote
from adaptive_opacity.composition import (ATOMIC_WEIGHTS, build_normalized_abundances,
										  load_mixture, read_surface_composition,
										  write_composition)
from adaptive_opacity.pipeline import read_config, rebuild
from adaptive_opacity.restart import last_trigger, pick_photo
from adaptive_opacity.tables import install_tables
from adaptive_opacity.trigger import replay
from agbtools.opacity import mesa_table_name, write_mesa_table

# a made-up mixture for the tests (log eps, H = 12)
MIXTURE = 'Z,log_eps\n1,12.00\n2,10.93\n6,8.52\n7,7.92\n8,8.83\n10,8.08\n12,7.58\n14,7.55\n26,7.50\n'
SURFACE = '''# Z_zone 1.2000000000000000E-02
# Z_init 1.0000000000000000E-02
h1 0.70
he4 0.288
c12 0.0040
c13 0.0001
n14 0.0010
o16 0.0050
ne20 0.0012
'''


@pytest.fixture
def run_dir(tmp_path):
	"""A run folder with a reference mixture and a surface composition file."""
	(tmp_path / 'mix.csv').write_text(MIXTURE)
	(tmp_path / 'src').mkdir()
	(tmp_path / 'src' / 'surface_composition.txt').write_text(SURFACE)
	return tmp_path


def make_set(folder, co, n=4):
	"""A set of n small tables in MESA's layout, with co.txt saying which C/O it is for."""
	os.makedirs(folder, exist_ok=True)
	logt, logr = np.array([3.0, 3.5, 4.0]), np.array([-8.0, -4.0, 0.0])
	for i in range(n):
		x = 0.1 * i
		write_mesa_table(os.path.join(folder, mesa_table_name(x, 0.02)), logt, logr,
		                 np.full((3, 3), co), x, 0.02)
	open(os.path.join(folder, 'co.txt'), 'w').write(f'{co}\n')


def test_mixture(run_dir):
	"""Checks that the full mixture keeps MESA's surface C/O and Z."""
	ref = load_mixture(str(run_dir / 'mix.csv'))
	assert np.isclose(sum(ref), 1)
	surf, z_zone, z_init = read_surface_composition(str(run_dir / 'src' / 'surface_composition.txt'))
	assert (z_zone, z_init) == (0.012, 0.01)
	abun = build_normalized_abundances(ref, surf, z_zone, z_init)
	assert np.isclose(sum(abun), 1)
	# the C/O of the mixture is MESA's surface C/O (elements counted with their atomic weights)
	co_mesa = ((0.0040 + 0.0001) / 12.01) / (0.0050 / 16.00)
	assert np.isclose(abun[5] / abun[7], co_mesa, rtol=1e-6)
	# all metals together have MESA's surface Z
	mass = np.array(abun) * np.array(ATOMIC_WEIGHTS)
	mass /= mass.sum()
	assert np.isclose(mass[2:].sum(), z_zone, rtol=1e-6)


def test_replay():
	"""Replays the trigger on a C/O series with one rise in it."""
	co = np.r_[np.full(300, 0.5), np.linspace(0.5, 0.6, 50), np.full(300, 0.6)]
	t = replay(co, window=100)
	assert list(t.co_old[:1]) == [-1.0]               # the first build at the start
	assert len(t) == 2
	assert np.isclose(t.co_new.iloc[1], 0.6, atol=1e-3)
	# asked for once the C/O has settled again; the logged model is the oldest in the window
	assert t.model.iloc[1] + 100 > 340
	assert len(replay(co, window=100, threshold=0.5)) == 1


def test_nearest(tmp_path, run_dir):
	"""Checks that NearestBuilder picks the set nearest in C/O."""
	for co in (0.3, 1.0, 3.0):
		make_set(tmp_path / 'lib' / f'co{co}', co)
	comp = tmp_path / 'comp.csv'
	abun = [0.0] * 99
	abun[0], abun[5], abun[7] = 0.9, 0.0011, 0.001
	write_composition(str(comp), abun, 0.01, 0.01)
	assert np.isclose(composition_co(str(comp)), 1.1)
	n = NearestBuilder(str(tmp_path / 'lib')).build(str(comp), str(tmp_path / 'out'))
	assert n == 4
	assert (tmp_path / 'out' / 'lowT_z0.02_x0.0.data').read_text().strip().endswith('1.000')


def test_command(tmp_path):
	"""Runs CommandBuilder with a small script."""
	script = tmp_path / 'make.py'
	script.write_text('import sys, os\nopen(os.path.join(sys.argv[2], "lowT_z0.02_x0.7.data"), "w").write("x")\n')
	py = quote(sys.executable)
	b = CommandBuilder(f'{py} {quote(str(script))} {{composition}} {{out}}')
	assert b.build(str(tmp_path / 'c.csv'), str(tmp_path / 'built')) == 1
	with pytest.raises(RuntimeError):
		CommandBuilder(f'{py} -c "pass"').build('c.csv', str(tmp_path / 'empty'))


def test_partial_set(tmp_path):
	"""Checks that a set with fewer tables than the old one is not installed."""
	make_set(tmp_path / 'old', 0.5, n=4)
	make_set(tmp_path / 'new', 1.0, n=3)
	with pytest.raises(RuntimeError):
		install_tables(str(tmp_path / 'new'), str(tmp_path / 'old'))
	make_set(tmp_path / 'full', 1.0, n=4)
	assert install_tables(str(tmp_path / 'full'), str(tmp_path / 'old')) == 4


def test_photo(tmp_path):
	"""Checks which photo a restart uses."""
	(tmp_path / 'photos').mkdir()
	for m in (1000, 2000, 3000):
		(tmp_path / 'photos' / f'x{m}').write_text('')
	assert pick_photo(2500, str(tmp_path / 'photos')).endswith('x2000')
	with pytest.raises(RuntimeError):
		pick_photo(500, str(tmp_path / 'photos'))
	(tmp_path / 'log.txt').write_text('      2400   1.0E+09   0.5000   0.5300\n')
	assert last_trigger(str(tmp_path / 'log.txt')) == (2400, 0.53)


def test_rebuild(run_dir, monkeypatch):
	"""Runs a whole rebuild, without restarting MESA."""
	for co in (0.5, 1.0):
		make_set(run_dir / 'lib' / f'co{co}', co)
	make_set(run_dir / 'custom_opacities', 0.3)
	(run_dir / 'adaptive_opacity.yaml').write_text(
		'reference_mixture: mix.csv\nbuilder:\n  type: nearest\n  library: lib\n')
	monkeypatch.chdir(run_dir)
	rebuild(read_config('adaptive_opacity.yaml'), restart=False)
	text = (run_dir / 'custom_opacities' / 'lowT_z0.02_x0.0.data').read_text()
	assert text.strip().endswith('1.000')            # surface C/O 0.89 -> the C/O 1 set
