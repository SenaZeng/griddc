import pandapower as pp, pandas as pd, numpy as np, json, warnings, traceback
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
# Modify line_17 normal and emergency
limits.loc[limits.branch_id=='line_17', 'normal_mw'] = 460.121
limits.loc[limits.branch_id=='line_17', 'emergency_mw'] = 552.145

def run_all(Pdc):
    net = build(Pdc)
    pp.rundcpp(net, calculate_voltage_angles=True)
    # base flows
    res=[]
    for _, row in limits.iterrows():
        bid=row.branch_id
        if bid.startswith('line_'):
            i=int(bid.split('_')[1])
            flow=net.res_line.at[i,'p_from_mw']
        else:
            i=int(bid.split('_')[1])
            flow=net.res_trafo.at[i,'p_hv_mw']
        res.append({'scenario':'base','outage':'none','branch':bid,'flow':flow})
    # contingencies
    for _, out in limits.iterrows():
        bid=out.branch_id
        net = build(Pdc)
        if bid.startswith('line_'):
            i=int(bid.split('_')[1]); net.line.at[i,'in_service']=False
        else:
            i=int(bid.split('_')[1]); net.trafo.at[i,'in_service']=False
        try:
            pp.rundcpp(net, calculate_voltage_angles=True)
            va = net.res_bus.va_degree
            if va.isna().any():
                connected=False
            else:
                connected=True
        except Exception as e:
            connected=False
        if not connected:
            res.append({'scenario':'out','outage':bid,'branch':'CONNECTED','flow':np.nan})
            continue
        for _, row in limits.iterrows():
            bid2=row.branch_id
            if bid2==bid: continue
            if bid2.startswith('line_'):
                j=int(bid2.split('_')[1])
                flow=net.res_line.at[j,'p_from_mw']
            else:
                j=int(bid2.split('_')[1])
                flow=net.res_trafo.at[j,'p_hv_mw']
            res.append({'scenario':'out','outage':bid,'branch':bid2,'flow':flow})
    return pd.DataFrame(res)

df=run_all(0)
print(df[df.scenario=='out'][['outage','branch','flow']].groupby('outage').count())
# list disconnected
disc = df[(df.scenario=='out') & (df.branch=='CONNECTED')]
print('disconnected outages:', disc.outage.tolist())
print('nan rows', df.flow.isna().sum())
# check all outages
print('total rows', len(df))
