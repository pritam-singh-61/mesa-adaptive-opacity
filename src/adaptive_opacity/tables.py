"""Putting a new set of tables where MESA reads them."""

import glob
import os
import shutil


def install_tables(source, destination='custom_opacities', pattern='*.data'):
	"""Replaces the tables in destination with the ones in source.

	MESA must never restart on a partial table set, so the new set must have as many tables
	as the one it replaces (when there is one). Returns the number of tables installed.
	"""
	new = sorted(glob.glob(os.path.join(source, pattern)))
	old = sorted(glob.glob(os.path.join(destination, pattern)))
	if not new:
		raise RuntimeError(f'no tables ({pattern}) in {source}')
	if old and len(new) != len(old):
		raise RuntimeError(f'{len(new)} new tables in {source}, but {destination} holds {len(old)}')
	os.makedirs(destination, exist_ok=True)
	for f in old:
		os.remove(f)
	for f in new:
		shutil.copy2(f, destination)
	print(f'Installed {len(new)} tables in {destination}')
	return len(new)


def clear_kap_cache(patterns=('lowT*.bin',)):
	"""Deletes MESA's cached (binary) copies of the regenerated low-T tables.

	MESA reads the cache in preference to the .data file, so without this a
	restart can silently keep using the OLD opacities.
	Candidate cache locations are searched; every file removed is printed.
	"""
	roots = []
	for env in ('MESA_CACHES_DIR', 'MESA_TEMP_CACHES_DIR'):
		if os.environ.get(env):
			roots.append(os.environ[env])
	if os.environ.get('MESA_DIR'):
		roots.append(os.path.join(os.environ['MESA_DIR'], 'data', 'kap_data', 'cache'))
	roots.append(os.path.join(os.getcwd(), '.mesa_temp_cache'))

	removed = []
	for root in dict.fromkeys(roots):          # de-duplicate, keep order
		if not os.path.isdir(root):
			continue
		for pat in patterns:
			for f in glob.glob(os.path.join(root, '**', pat), recursive=True):
				os.remove(f)
				removed.append(f)
	for f in removed:
		print(f'Removed stale kap cache: {f}')
	if not removed:
		print('WARNING: no low-T cache files found. Either none exist yet (first build) '
		      'or MESA caches elsewhere - check where the kap .bin files live '
		      f'(searched: {roots}).')
	return len(removed)
