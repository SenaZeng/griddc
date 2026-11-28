import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')

net0 = pp.from_json('network.json')
P_bg = net0.load['p_mw'].sum()

def build(Pdc):
    net = pp.from_json('network.json')
    factor = (P_bg + Pdc) / 3405.0
    net.gen['p_mw'] = net.gen['max_p_mw'] * factor
    net.sgen['p_mw'] = net.sgen['max_p_mw'] * factor
    pp.create_sgen(net, 12, p_mw=197.0*factor, max_p_mw=197.0, name='ext_grid_0_as_sgen')
    pp.create_load(net, 13, p_mw=Pdc, name='data_center')
    return net

limits = pd.read_csv('limits.csv')
limits.loc[limits.branch_id=='line_17', 'normal_mw'] = 460.121
limits.loc[limits.branch_id=='line_17', 'emergency_mw'] = 552.145

def base_flows(Pdc):
    net=build(Pdc); pp.rundcpp(net, calculate_voltage_angles=True)
    flows=[]
    for _,row in limits.iterrows():
        bid=row.branch_id
        if bid.startswith('line_'):
            i=int(bid.split('_')[1]); f=net.res_line.at[i,'p_from_mw']
        else:
            i=int(bid.split('_')[1]); f=net.res_trafo.at[i,'p_hv_mw']
        flows.append(f)
    return np.array(flows)

for delta in [1, 10, 100]:
    a=base_flows(0); b=(base_flows(delta)-a)/delta
    c=base_flows(100)
    print('delta', delta, 'max err at P=100', np.max(np.abs(c - (a+b*100))))
