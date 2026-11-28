import pandapower as pp, pandas as pd, numpy as np, json

UNITS = pd.read_csv('generators.csv')
LIM = pd.read_csv('limits.csv')
PMAX_TOT = UNITS.p_max_mw.sum()
H = 1.0
BUS_DC = 1

def make_net(Pdc=0.0, out=None):
    net = pp.from_json('network.json')
    L = net.load.p_mw.sum()*H
    total = L + Pdc
    # loads
    net.load['p_mw'] = net.load.p_mw*H
    net.load.loc[net.load.bus==BUS_DC,'p_mw'] += Pdc
    # remove original slack, add dummy slack (absorbs residual = 0)
    net.ext_grid.drop(net.ext_grid.index, inplace=True)
    pp.create_ext_grid(net, bus=12, vm_pu=1.0)
    # dispatch
    net.gen['p_mw'] = 0.0; net.sgen['p_mw'] = 0.0
    extra = []
    for _, u in UNITS.iterrows():
        p = u.p_max_mw*total/PMAX_TOT
        kind, idx = u.gen_id.rsplit('_',1)
        idx = int(idx)
        if kind=='gen':
            net.gen.at[idx,'p_mw'] = p
        elif kind=='sgen':
            net.sgen.at[idx,'p_mw'] = p
        else:  # ext_grid -> fixed injection via sgen
            pp.create_sgen(net, bus=int(u.bus), p_mw=p)
    if out is not None:
        kind, idx = out.rsplit('_',1); idx=int(idx)
        if kind=='line': net.line.at[idx,'in_service']=False
        elif kind=='trafo': net.trafo.at[idx,'in_service']=False
        else: raise ValueError(out)
    return net

def flows(Pdc=0.0, out=None):
    net = make_net(Pdc, out)
    pp.rundcpp(net)
    f = {}
    for i in net.line.index:
        f[f'line_{i}'] = net.res_line.at[i,'p_from_mw'] if net.line.at[i,'in_service'] else 0.0
    for i in net.trafo.index:
        f[f'trafo_{i}'] = net.res_trafo.at[i,'p_hv_mw'] if net.trafo.at[i,'in_service'] else 0.0
    res = net.res_ext_grid.p_mw.sum()
    return f, res

f0, res0 = flows(0.0)
print('slack residual at Pdc=0:', res0)
print(pd.Series(f0))
