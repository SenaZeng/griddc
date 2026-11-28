import pandapower as pp, pandas as pd
net=pp.from_json('network.json')
print(net.ext_grid.columns.tolist())
print(net.ext_grid.to_string())
