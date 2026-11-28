import pandapower as pp
import pandas as pd
from pathlib import Path
net=pp.from_json('network.json')
print('ext_grid cols', net.ext_grid.columns.tolist())
print(net.ext_grid.to_string())
print('gen cols', net.gen.columns.tolist())
print(net.gen[['bus','p_mw','min_p_mw','max_p_mw','slack','in_service']].to_string())
print('sgen cols', net.sgen.columns.tolist())
print(net.sgen[['bus','p_mw','min_p_mw','max_p_mw','in_service']].to_string())
print('load:')
print(net.load[['bus','p_mw','q_mvar','const_z_percent','const_i_percent','in_service']].to_string())
limits=pd.read_csv('limits.csv')
print('limits full:')
print(limits.to_string())
print('line index from net:', net.line.index.tolist())
print('trafo index:', net.trafo.index.tolist())
