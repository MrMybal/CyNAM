"""Writes a trained network as the block of weights that CyDSP reads: python trial/export.py <model.npz>..."""
import sys
from pathlib import Path

from common import CACHE
from cynam.dense import pack
from methods import Model

for name in sys.argv[1:]:
    out = (CACHE / name).with_suffix(".cydn")
    out.write_bytes(pack(Model.load(CACHE / name).layers))
    print(out)
