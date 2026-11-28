Low-temperature opacity tables that follow the surface composition of a [MESA](https://docs.mesastar.org) model during the thermally pulsing AGB.

![tests](https://github.com/pritam-singh-61/mesa-adaptive-opacity/actions/workflows/tests.yml/badge.svg)

Each third dredge-up raises the surface C/O of a TP-AGB star. MESA's low-temperature opacity tables are made for one fixed mixture, so after a few dredge-ups they describe an oxygen-rich envelope that the star no longer has. This tool rebuilds the tables during the run whenever the surface C/O has settled at a new value, installs them where MESA reads them, and restarts the run from just before the change. I wrote it for my M.S. thesis, where it made 1,010 rebuilds over a grid of 121 TP-AGB models ([tpagb-lowT-opacity](https://github.com/pritam-singh-61/tpagb-lowT-opacity)).

## How it works

1. `run_star_extras` keeps the surface C/O of the last 200 models. When the C/O has settled (largest minus smallest value below 0.005) and its mean is more than 2 percent above the C/O of the tables in use, it writes the surface composition and the initial and surface metallicity to `src/surface_composition.txt`, logs the request in `LOGS/opacity_trigger_log.txt` and stops the run.
2. `update-opacities` (run by `rn` or `re`) turns the composition into a full mixture. Metals outside MESA's nuclear network keep the ratios of a reference mixture scaled to the initial metallicity; metals in the network keep MESA's ratios, scaled so that all metals add up to MESA's surface Z.
3. A table builder makes a full set of tables for that mixture, in MESA's `lowT_*.data` format. The set replaces the one in use (a partial set is refused), and MESA's binary copies of the old tables are deleted so they cannot be read again by mistake.
4. MESA restarts from the last photo at or before the first model of the 200-model window.

One rebuild in the thesis run of a 2.0 M☉ model at Z = 0.003, step by step:

![One rebuild](docs/fig69_rebuild_zoom.png)

The surface C/O of the same run and of the Z = 0.008 run, the C/O of the tables in use, and how far the surface is ahead of the tables before each rebuild:

![Surface C/O and table C/O](docs/fig61_table_lag.png)

Any program that makes tables for a given composition can be the builder (`CommandBuilder` runs it). `NearestBuilder` picks the closest of a library of table sets made in advance, so the loop can be tried without an opacity code.

## Install and use

```
pip install git+https://github.com/pritam-singh-61/mesa-adaptive-opacity
```

### Work folder setup

The commands run from the MESA work folder, the folder that holds `rn`, `re` and the inlists, and every path in `adaptive_opacity.yaml` is relative to it. A set-up run looks like this (files marked * are made by the run):

```
work_folder/
  rn, re                    end with the lines of mesa/rn_snippet.sh; re is the script the restart calls
  inlist_TPAGB              x_logical_ctrl(3) = .true.
  inlist_common             kap_lowT_prefix = 'my_tables/lowT_atop' (see below)
  adaptive_opacity.yaml     copy of mesa/adaptive_opacity.example.yaml, filled in
  reference_mixture.csv     columns Z and log_eps, for the mixture your tables are made for
  custom_opacities/         the tables in use (lowT_*.data); the first set must already be here
  photos/                   MESA photos, needed to restart
  src/run_star_extras.f90   with the pieces of mesa/adaptive_tables.f90 added
  src/surface_composition.txt *   written by run_star_extras when it asks for new tables
  LOGS/opacity_trigger_active.flag *     exists only while a rebuild is requested
  LOGS/opacity_trigger_log.txt *         one line per request: model, age, C/O of the tables in use, new C/O
  LOGS/last_compiled_co.txt *            C/O of the tables in use, read by run_star_extras at a restart
  LOGS/composition_for_tables.csv *      composition handed to the builder
  table_build/ *            the builder's output, copied to custom_opacities/ when complete
```

MESA reads low-temperature tables from `$MESA_DIR/data/kap_data/<kap_lowT_prefix>`. To have it read `custom_opacities`, `rn` and `re` of the thesis runs make a link in `kap_data` that points to the work folder's `custom_opacities`, and `kap_lowT_prefix` names the link:

```
ln -sfn "$PWD/custom_opacities" "$MESA_DIR/data/kap_data/my_tables"
```

The thesis folders do this per grid point so that runs in parallel do not share tables (`rn` and `re` in [tpagb-lowT-opacity](https://github.com/pritam-singh-61/tpagb-lowT-opacity) under `mesa/atop_adaptive`). The inlist also lists the X and Z values of the table set (`user_kap_lowT_Xs`, `user_kap_lowT_Zs`), and the builder has to write exactly that set.

To set it up:

1. Add the pieces in `mesa/adaptive_tables.f90` to `run_star_extras.f90` and set `x_logical_ctrl(3) = .true.` in the TP-AGB inlist.
2. Make the link and set `kap_lowT_prefix` as above, put a first set of tables in `custom_opacities`, and add the lines in `mesa/rn_snippet.sh` to the end of `rn` and `re`.
3. Copy `mesa/adaptive_opacity.example.yaml` to `adaptive_opacity.yaml` and fill in the reference mixture and the builder.

The complete set-up used for the thesis grid is in [tpagb-lowT-opacity](https://github.com/pritam-singh-61/tpagb-lowT-opacity) under `mesa/atop_adaptive`.

`adaptive_opacity.trigger.replay` applies the trigger rule to the C/O column of a history file, to see how many rebuilds other window lengths or thresholds would give before running anything:

```python
from agbtools import read_history, c_to_o
from adaptive_opacity.trigger import replay

d = read_history('LOGS/history.data')
co = c_to_o(d.surface_c12, d.surface_o16, c13=d.surface_c13)
print(replay(co, d.model_number, d.star_age, window=200, threshold=0.02))
```

## Tests

`pytest` runs 7 tests, including a whole rebuild with the nearest-set builder in a temporary run folder. They run on Linux, macOS and Windows on every push.

## Credits

The TP-AGB routines this plugs into are those of Huscher et al. (2025) and Rees & Izzard (2024). The tables for the thesis were made with AtOP, the low-temperature opacity code of Jason Ferguson's group at Wichita State University, which is not distributed here.

MIT licence. Pritam Singh, Wichita State University.
