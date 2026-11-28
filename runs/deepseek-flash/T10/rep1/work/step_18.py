import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
print(net.shunt.p_mw.values, net.shunt.q_mvar.values)
print(net.load.p_mw.sum(), net.sgen.p_mw.sum(), net.gen.p_mw.sum(), net.ext_grid.p_mw.values)
