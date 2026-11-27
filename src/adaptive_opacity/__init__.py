"""Low-temperature opacity tables that follow the surface composition of a MESA model.

During the thermally pulsing AGB, dredge-up raises the surface C/O. Opacity tables made for a
fixed (scaled-solar) composition then no longer describe the envelope. This package rebuilds
the tables during the run each time the surface C/O has settled at a new value, installs them
where MESA reads them, and restarts the run from shortly before the change.
"""

__version__ = '0.1.0'
