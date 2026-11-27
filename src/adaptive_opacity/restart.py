"""Restarting MESA from the last photo before the rebuild was asked for."""

import glob
import os
import re
import subprocess


def last_trigger(log_file='LOGS/opacity_trigger_log.txt'):
	"""(model to roll back to, new C/O) from the last line of the trigger log.

	Each line of the log is: model number, star age, C/O of the tables in use, new C/O.
	"""
	if not os.path.exists(log_file):
		raise RuntimeError(f'trigger log {log_file} not found')
	with open(log_file, 'r') as f:
		lines = [l for l in f.readlines() if l.strip()]
	if not lines:
		raise RuntimeError(f'trigger log {log_file} is empty')
	last_line = lines[-1].strip().split()
	return int(last_line[0]), float(last_line[3])


def pick_photo(target_model, photo_dir='photos'):
	"""The photo with the highest model number that is not later than target_model."""
	valid_photos = []
	for p in glob.glob(os.path.join(photo_dir, '*')):
		numbers = re.findall(r'\d+', os.path.basename(p))
		if numbers:
			model_num = int(numbers[0])
			if model_num <= target_model:
				valid_photos.append((model_num, p))
	if not valid_photos:
		raise RuntimeError(f'no photo in {photo_dir} at or before model {target_model}')
	return max(valid_photos, key=lambda x: x[0])[1]


def handle_restart_and_execute(log_file='LOGS/opacity_trigger_log.txt', photo_dir='photos',
							   restart_command='./re', run=True):
	"""Records the new C/O for run_star_extras, clears the trigger flag and restarts MESA from
	the last photo before the model where the C/O window started. Returns the photo used."""
	target_model, new_co_mean = last_trigger(log_file)
	print(f'Target rollback model from the log: {target_model}')
	with open(os.path.join(os.path.dirname(log_file), 'last_compiled_co.txt'), 'w') as f:
		f.write(f'{new_co_mean}\n')
	photo = pick_photo(target_model, photo_dir)
	flag_file = os.path.join(os.path.dirname(log_file), 'opacity_trigger_active.flag')
	if os.path.exists(flag_file):
		os.remove(flag_file)
	print(f'Selected restart photo: {photo}')
	if run:
		exit_status = subprocess.call([restart_command, os.path.basename(photo)])
		if exit_status != 0:
			print(f'Warning: the restart returned exit status {exit_status}')
	return photo
