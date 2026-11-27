"""The rebuild trigger of run_star_extras, replayed on a C/O series.

During a run, run_star_extras keeps the surface C/O of the last WINDOW models. When the
C/O has settled (largest minus smallest value in the window below STABLE_RANGE) and its
mean is more than THRESHOLD above the C/O of the tables in use, it asks for new tables
and MESA is restarted from the oldest model of the window. replay() applies the same rule
to the C/O of a history file, to see how often a choice of settings would rebuild.
"""

import numpy as np
import pandas as pd

WINDOW = 200            # models in the C/O window
STABLE_RANGE = 0.005    # largest minus smallest C/O in the window for it to count as settled
THRESHOLD = 0.02        # relative rise of the mean C/O that asks for new tables


def replay(co, models=None, ages=None, window=WINDOW, stable_range=STABLE_RANGE,
		   threshold=THRESHOLD, last=-1.0):
	"""Rebuilds the trigger would ask for along a C/O series.

	co, models and ages are one value per model. last is the C/O of the tables at the start
	(-1 means no tables yet, so the first settled window always triggers, as at the start of
	a run). The series is followed without the restarts, so after the first rebuild this is
	an estimate. Returns a table like the trigger log: model, age, co_old, co_new.
	"""
	co = np.asarray(co, float)
	n = len(co)
	models = np.arange(1, n + 1) if models is None else np.asarray(models)
	ages = np.full(n, np.nan) if ages is None else np.asarray(ages, float)
	buf = np.zeros(window)
	idx = np.zeros(window, int)
	filled, ptr, rows = 0, -1, []
	for i in range(n):
		ptr = (ptr + 1) % window
		buf[ptr], idx[ptr] = co[i], i
		filled = min(filled + 1, window)
		if filled < window:
			continue
		mean = buf.mean()
		if buf.max() - buf.min() < stable_range and (mean - last) / abs(last) > threshold:
			oldest = idx[(ptr + 1) % window]
			rows.append((int(models[oldest]), float(ages[oldest]), last, float(mean)))
			last = float(mean)
			buf[:] = mean
	return pd.DataFrame(rows, columns=['model', 'age', 'co_old', 'co_new'])
