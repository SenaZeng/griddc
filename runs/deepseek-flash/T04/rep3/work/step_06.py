import pandapower as pp, pandas as pd
pd.set_option('display.width',200)
net = pp.from_json('network.json')
print(net.gen[['bus','p_mw','max_p_mw','min_p_mw','in_service','slack','controllable']].to_string())
print(net.sgen[['bus','p_mw','max_p_mw','min_p_mw','in_service','controllable']].to_string())
print(net.ext_grid.to_string())
print(len(net.bus), net.bus.index.tolist())
print("total load", net.load.p_mw.sum())
