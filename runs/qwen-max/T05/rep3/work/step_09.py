import numpy as np, pandas as pd, pandapower as pp, inspect
from pandapower.pypower import makeBdc as mb
print(inspect.getsource(mb.calc_b_from_branch))
net = pp.from_json('network.json')
print(net.sgen[['bus','p_mw','scaling','in_service']].to_string())