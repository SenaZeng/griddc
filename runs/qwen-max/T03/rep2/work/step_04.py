import pandapower as pp, pandas as pd
net0 = pp.from_json('network.json')
print(net0.trafo.columns.tolist())
print(net0.trafo.T)
print(net0.line.columns.tolist())