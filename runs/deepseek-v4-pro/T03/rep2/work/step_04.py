import pandapower as pp
import pandas as pd
pd.set_option('display.max_columns', None)
pd.set_option('display.width', 200)
net = pp.from_json('network.json')
for comp in ['line','trafo','load','sgen']:
    print('\n---', comp, '---')
    print(net[comp].to_string(max_colwidth=30))
print('\nbus count', net.bus.index.tolist())
print('line count', len(net.line), 'trafo count', len(net.trafo))
print('load buses:', net.load[['bus','p_mw']].to_string())
print('sgen buses:', net.sgen[['bus','p_mw']].to_string())
print('gen buses:', net.gen[['bus','p_mw']].to_string())
print('ext_grid bus/p:', net.ext_grid[['bus','p_mw','max_p_mw','min_p_mw']].to_string())
