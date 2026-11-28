import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
print(net.gen[['bus','p_mw','max_p_mw','in_service']])
print(net.sgen[['bus','p_mw','in_service']])
print(net.ext_grid[['bus','p_mw']] if 'p_mw' in net.ext_grid else net.ext_grid)
