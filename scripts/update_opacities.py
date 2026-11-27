"""Called by MESA's rn and re scripts (python3 src/update_opacities.py) after run_star_extras
has asked for new tables. Reads adaptive_opacity.yaml in the run folder."""

from adaptive_opacity.pipeline import main

if __name__ == '__main__':
	main()
