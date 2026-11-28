import pickle, numpy as np, pandas as pd, pandapower as pp, json
det = pickle.load(open('details.pkl','rb'))
cons, Pmax, L, C = det['cons'], det['Pmax'], det['L'], det['C']
ratios = sorted([(abs(a+d*Pmax)/M, b, o) for b,o,a,d,M in cons], reverse=True)
for r in ratios[:10]: print(r)
print("gen ratio", (L+Pmax)/C)

# independent verification: direct rundcpp at Pmax and Pmax+0.01
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
dc_idx = pp.create_load(net, bus=2, p_mw=0.0)
eg_extra = pp.create_sgen(net, bus=12, p_mw=0.0)
def run(P, outage=None):
    D=L+P
    for i in range(10): net.gen.at[i,'p_mw']=gens.p_max_mw[i]*D/C
    for i in range(22): net.sgen.at[i,'p_mw']=gens.p_max_mw[10+i]*D/C
    net.sgen.at[eg_extra,'p_mw']=gens.p_max_mw.iloc[-1]*D/C
    net.load.at[dc_idx,'p_mw']=P
    if outage:
        k,i=outage.rsplit('_',1); net[k].at[int(i),'in_service']=False
    pp.rundcpp(net)
    f={}
    for i in net.line.index: f[f'line_{i}']=net.res_line.at[i,'p_from_mw']
    for i in net.trafo.index: f[f'trafo_{i}']=net.res_trafo.at[i,'p_hv_mw']
    if outage:
        k,i=outage.rsplit('_',1); net[k].at[int(i),'in_service']=True
    return f
lim = pd.read_csv('limits.csv').set_index('branch_id')
for outage in [None,'line_21','trafo_0']:
    f = run(Pmax, outage)
    worst = max((abs(f[b])/ (lim.at[b,'normal_mw'] if outage is None else lim.at[b,'emergency_mw']), b) for b in lim.index if b!=outage)
    f2 = run(Pmax+0.01, outage)
    worst2 = max((abs(f2[b])/ (lim.at[b,'normal_mw'] if outage is None else lim.at[b,'emergency_mw']), b) for b in lim.index if b!=outage)
    print(outage, "at Pmax:", worst, " at Pmax+0.01:", worst2, " line_5 flow:", f['line_5'])
print(open('answer.json').read())