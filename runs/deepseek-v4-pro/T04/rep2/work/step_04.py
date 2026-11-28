import pandapower as pp, numpy as np, pandas as pd
import pandapower.shortcircuit as sc
import pandapower as pp
from pandapower.pypower import makeBdc, makeSbus, ext2int
net=pp.from_json('network.json')
print(pp.__version__)
print(hasattr(pp, 'pypower'))
print(dir(pp.pypower)[:20])
print(makeBdc)
