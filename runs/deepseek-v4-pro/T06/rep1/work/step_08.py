import pandapower as pp, pandas as pd, numpy as np, warnings, json
warnings.filterwarnings('ignore')

net0 = pp.from_json('network.json')
P_bg = net0.load['p_mw'].sum()
P_sum = 3405.0
Pmax = 257.4102500000037

def build(Pdc):
    net = pp.from_json('network.json')
    factor = (P_bg + Pdc) / P_sum
    net.gen['p_mw'] = net.gen['max_p_mw'] * factor
    net.sgen['p_mw'] = net.sgen['max_p_mw'] * factor
    pp.create_sgen(net, 12, p_mw=197.0*factor, max_p_mw=197.0, name='ext_grid_0_as_sgen')
    pp.create_load(net, 13, p_mw=Pdc, name='data_center')
    return net

limits = pd.read_csv('limits.csv')
limits.loc[limits.branch_id=='line_17', 'normal_mw'] = 460.121
limits.loc[limits.branch_id=='line_17', 'emergency_mw'] = 552.145

def get_flows(net):
    flows={}
    for _,row in limits.iterrows():
        bid=row.branch_id
        if bid.startswith('line_'):
            i=int(bid.split('_')[1]); flows[bid]=net.res_line.at[i,'p_from_mw']
        else:
            i=int(bid.split('_')[1]); flows[bid]=net.res_trafo.at[i,'p_hv_mw']
    return flows

max_viol = 0.0; worst=None
# base
net=build(Pmax); pp.rundcpp(net, calculate_voltage_angles=True)
flows=get_flows(net)
for bid,f in flows.items():
    lim=limits.loc[limits.branch_id==bid,'normal_mw'].iloc[0]
    viol=abs(f)-lim
    if viol>max_viol:
        max_viol=viol; worst=('base',None,bid,abs(f),lim)
print('base max violation', max_viol, worst, 'ext_grid', net.res_ext_grid.p_mw.iloc[0])
# outages
for out in limits['branch_id']:
    net=build(Pmax)
    if out.startswith('line_'):
        i=int(out.split('_')[1]); net.line.at[i,'in_service']=False
    else:
        i=int(out.split('_')[1]); net.trafo.at[i,'in_service']=False
    try:
        pp.rundcpp(net, calculate_voltage_angles=True)
    except Exception as e:
        print('outage error', out, e); continue
    if net.res_bus.va_degree.isna().any():
        continue
    flows=get_flows(net)
    for bid,f in flows.items():
        if bid==out: continue
        lim=limits.loc[limits.branch_id==bid,'emergency_mw'].iloc[0]
        viol=abs(f)-lim
        if viol>max_viol:
            max_viol=viol; worst=('out',out,bid,abs(f),lim)
print('overall max violation', max_viol, worst)
print('Pmax', Pmax)
