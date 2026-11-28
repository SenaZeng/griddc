import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')

net = pp.from_json('network.json')
orig_load = net.load.p_mw.copy()
Pmax_total = 3405.0
P0 = orig_load.sum()
limits = pd.read_csv('limits.csv')
load_profile = pd.read_csv('load_profile.csv')
Dmax = 232.4398792270531

if not ((net.sgen.bus==12) & (net.sgen.name=='ext_grid_share')).any():
    pp.create_sgen(net, 12, p_mw=0, name='ext_grid_share', max_p_mw=197, min_p_mw=0, controllable=False)

def run_case(h, D):
    net.load.p_mw = orig_load * h
    net.load.loc[net.load.bus==6, 'p_mw'] += D
    alpha = (P0*h + D)/Pmax_total
    net.gen.p_mw = net.gen.max_p_mw.values * alpha
    net.sgen.p_mw = net.sgen.max_p_mw.values * alpha
    net.sgen.loc[(net.sgen.bus==12)&(net.sgen.name=='ext_grid_share'), 'p_mw'] = 197.0*alpha
    pp.rundcpp(net, check_connectivity=False)
    flows = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    return flows, net.res_ext_grid.p_mw.values[0], net.res_gen.p_mw.values, net.res_sgen.p_mw.values

bad=[]
max_viol=0
for idx,row in load_profile.iterrows():
    h=row.h; t=row.hour
    flows, slack, pg, psg = run_case(h, Dmax)
    viol = np.maximum(np.abs(flows)-limits.normal_mw.values, 0)
    max_viol=max(max_viol, viol.max())
    if viol.max()>1e-6:
        bad.append((t, h, viol.max(), np.argmax(viol)))
    if abs(slack)>1e-6:
        bad.append(('slack',t,h,slack))
    if pg.max() > net.gen.max_p_mw.values.max()+1e-8 or pg.min() < -1e-8:
        bad.append(('gen', t, pg.max(), pg.min()))
    if psg.max() > net.sgen.max_p_mw.values.max()+1e-8 or psg.min() < -1e-8:
        bad.append(('sgen', t, psg.max(), psg.min()))
print('max violation', max_viol)
print('bad', bad[:10], 'count', len(bad))
# Binding at hour 149
flows, slack, pg, psg = run_case(0.48, Dmax)
print('hour 149 slack', slack)
for i,row in limits.iterrows():
    f=flows[i]
    if abs(abs(f)-row.normal_mw)<1e-6:
        print('binding', row.branch_id, 'flow', f, 'limit', row.normal_mw)
print('flows at hour149:', flows)
print('limits:', limits.normal_mw.values)
