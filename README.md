Low-temperature opacity tables that follow surface composition of a [MESA](https://docs.mesastar.org) model during the thermally pulsing AGB.

![tests](https://github.com/pritam-singh-61/mesa-adaptive-opacity/actions/workflows/tests.yml/badge.svg)

Each third dredge-up raises surface C/O of a TP-AGB star. MESA's low-temperature opacity tables are made for one fixed mixture, so after a few dredge-ups they describe an oxygen-rich envelope that star no longer has. This tool rebuilds tables during a run whenever surface C/O has settled at a new value, installs them where MESA reads them, and restarts from just before change. I wrote it for my M.S. thesis, where it made 1,010 rebuilds over a grid of 121 TP-AGB models ([tpagb-lowT-opacity](https://github.com/pritam-singh-61/tpagb-lowT-opacity)).

## How it works

1. `run_star_extras` keeps surface C/O of last 200 models. When C/O has settled (largest minus smallest value below 0.005) and its mean is more than 2 percent above C/O of tables in use, it writes surface composition and initial and surface metallicity to `src/surface_composition.txt`, logs the request in `LOGS/opacity_trigger_log.txt` and stops run.
2. `update-opacities` (run by `rn` or `re`) turns composition into a full mixture. Metals outside MESA's nuclear network keep ratios of a reference mixture scaled to initial metallicity; metals in the network keep MESA's ratios, scaled so that all metals add up to MESA's surface Z.
3. A table builder makes a full set of tables for that mixture, in MESA's `lowT_*.data` format. It replaces the set in use (a partial set is refused), and MESA's binary copies of old tables are deleted so they cannot be read again by mistake.
4. MESA restarts from last photo at or before first model of 200-model window.

One rebuild in a thesis run of a 2.0 M☉ model at Z = 0.003, step by step:

![One rebuild](docs/fig69_rebuild_zoom.png)

Surface C/O of same run and of Z = 0.008 run, C/O of tables in use, and how far surface is ahead of tables before each rebuild:

![Surface C/O and table C/O](docs/fig61_table_lag.png)

Any program that makes tables for a given composition can be a builder (`CommandBuilder` runs it). `NearestBuilder` picks closest of a library of table sets made in advance, so loop can be tried without an opacity code.

## Install and use

```
pip install git+https://github.com/pritam-singh-61/mesa-adaptive-opacity
```

### Work folder setup

Commands run from MESA work folder, which holds `rn`, `re` and inlists, and every path in `adaptive_opacity.yaml` is relative to it. A set-up run looks like this (files marked * are made by the run):

```
work_folder/
  rn, re                    end with lines of mesa/rn_snippet.sh; re is script that restart calls
  inlist_TPAGB              x_logical_ctrl(3) = .true.
  inlist_common             kap_lowT_prefix = 'my_tables/lowT_atop' (see below)
  adaptive_opacity.yaml     copy of mesa/adaptive_opacity.example.yaml, filled in
  reference_mixture.csv     columns Z and log_eps, for the mixture your tables are made for
  custom_opacities/         tables in use (lowT_*.data); the first set must already be here
  photos/                   MESA photos, needed to restart
  src/run_star_extras.f90   with pieces of mesa/adaptive_tables.f90 added
  src/surface_composition.txt *   written by run_star_extras when it asks for new tables
  LOGS/opacity_trigger_active.flag *     exists only while a rebuild is requested
  LOGS/opacity_trigger_log.txt *         one line per request: model, age, C/O of tables in use, new C/O
  LOGS/last_compiled_co.txt *            C/O of tables in use, read by run_star_extras at a restart
  LOGS/composition_for_tables.csv *      composition handed to builder
  table_build/ *            builder's output, copied to custom_opacities/ when complete
```

MESA reads low-temperature tables from `$MESA_DIR/data/kap_data/<kap_lowT_prefix>`. To have it read `custom_opacities`, `rn` and `re` of thesis runs make a link in `kap_data` that points to work folder's `custom_opacities`, and `kap_lowT_prefix` names that link:

```
ln -sfn "$PWD/custom_opacities" "$MESA_DIR/data/kap_data/my_tables"
```

Thesis folders do this per grid point so that runs in parallel do not share tables (`rn` and `re` in [tpagb-lowT-opacity](https://github.com/pritam-singh-61/tpagb-lowT-opacity) under `mesa/atop_adaptive`). Inlist also lists X and Z values of table set (`user_kap_lowT_Xs`, `user_kap_lowT_Zs`), and builder has to write exactly that set.

To set it up:

1. Add pieces in `mesa/adaptive_tables.f90` to `run_star_extras.f90` and set `x_logical_ctrl(3) = .true.` in the TP-AGB inlist.
2. Make the link and set `kap_lowT_prefix` as above, put a first set of tables in `custom_opacities`, and add lines in `mesa/rn_snippet.sh` to end of `rn` and `re`.
3. Copy `mesa/adaptive_opacity.example.yaml` to `adaptive_opacity.yaml` and fill in reference mixture and builder.

Complete set-up used for thesis grid is in [tpagb-lowT-opacity](https://github.com/pritam-singh-61/tpagb-lowT-opacity) under `mesa/atop_adaptive`.

`adaptive_opacity.trigger.replay` applies trigger rule to C/O column of a history file, to see how many rebuilds other window lengths or thresholds would give before running anything:

```python
from agbtools import read_history, c_to_o
from adaptive_opacity.trigger import replay

d = read_history('LOGS/history.data')
co = c_to_o(d.surface_c12, d.surface_o16, c13=d.surface_c13)
print(replay(co, d.model_number, d.star_age, window=200, threshold=0.02))
```

## Tests

`pytest` runs 7 tests, including a whole rebuild with nearest-set builder in a temporary run folder. They run on Linux, macOS and Windows on every push.

## Credits

TP-AGB routines this plugs into are those of Huscher et al. (2025) and Rees & Izzard (2024). Tables for thesis were made with AtOP, low-temperature opacity code of Jason Ferguson's group at Wichita State University, which is not distributed here.

MIT licence. Pritam Singh, Wichita State University.
