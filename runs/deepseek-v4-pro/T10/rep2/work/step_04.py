import pandas as pd
lp = pd.read_csv('load_profile.csv')
print(lp.describe())
print(lp.h.min(), lp.h.max())
# background total load h=1
import pandapower as pp
net = pp.from_json('network.json')
print('load p sum', net.load.p_mw.sum())
print('load q', net.load.q_mvar.sum())
print('gen p_mw', net.gen.p_mw.sum(), 'sgen p_mw', net.sgen.p_mw.sum(), 'ext p', net.ext_grid.p_mw.sum())
print(net.gen[['bus','p_mw','max_p_mw','min_p_mw','controllable']].to_string())
print(net.sgen[['bus','p_mw','max_p_mw','min_p_mw','controllable']].to_string())
