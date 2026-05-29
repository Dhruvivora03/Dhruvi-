#!/bin/bash
set -e
python3 /app/runtime/lattice_sim.py
python3 /solution/repair_lattice.py
