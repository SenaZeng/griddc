import pandapower as pp, pandas as pd
pd.set_option('display.width',200); pd.set_option('display.max_columns',50)
net=pp.from_json('network.json')
print(net.load.to_string())
print(net.sgen.to_string())
print(net.gen.to_string())
print(net.ext_grid.to_string())
print(net.shunt.to_string())
print(net.bus[['name','vn_kv','in_service']].to_string())
