import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json

g = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
fund = pp.from_json('network.json')
nb = len(fund.bus)
Pload = fund.load.p_mw.sum()*1.0
Pmax = g.p_max_mw.sum()

# base injections
pmax_bus = g.groupby('bus').p_mw.sum().reindex(range(nb), fill_value=0.0) if False else np.zeros(nb)
for _,r in g.iterrows():
    pmax_bus[int(r.bus)] += r.p_max_mw
load_bus = np.zeros(nb)
for _,r in fund.load.iterrows():
    load_bus[int(r.bus)] += r.p_mw

p_a = pmax_bus/Pmax*Pload - load_bus
p_b = pmax_bus/Pmax

def make_net(slack_bus=0):
    m = pp.from_json('network.json')
    m.load['p_mw']=0.0; m.load['q_mvar']=0.0
    m.sgen['p_mw']=0.0; m.sgen['q_mvar']=0.0
    m.gen['in_service']=False
    m.shunt['in_service']=False
    m.ext_grid['bus']=slack_bus
    return m

def flows(inj, out=None, slack_bus=0):
    m = make_net(slack_bus)
    if out is not None:
        if out.startswith('line_'):
            m.line.loc[int(out.split('_')[1]),'in_service']=False
        else:
            m.trafo.loc[int(out.split('_')[1]),'in_service']=False
    for b in range(nb):
        if abs(inj[b])>0:
            pp.create_sgen(m, b, p_mw=float(inj[b]), q_mvar=0.0)
    pp.rundcpp(m)
    f = {}
    for i in m.line.index:
        f[f'line_{i}'] = m.res_line.loc[i,'p_from_mw']
    for i in m.trafo.index:
        f[f'trafo_{i}'] = m.res_trafo.loc[i,'p_hv_mw']
    return f

F1 = flows(p_a)
F2 = flows(p_a+p_b)
F3 = flows(p_a, slack_bus=7)
print('slack-independence maxdiff', max(abs(F1[k]-F3[k]) for k in F1))
print('F1', {k: round(v,3) for k,v in F1.items()})
print('F2', {k: round(v,3) for k,v in F2.items()})
