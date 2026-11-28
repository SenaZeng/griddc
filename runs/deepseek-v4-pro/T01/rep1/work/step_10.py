import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gens['p_max_mw'].sum()
net = pp.from_json('network.json')
load_total = net.load.p_mw.sum()
cap = Pmax_total - load_total

def f(pdc):
    net = pp.from_json('network.json')
    pp.create_load(net, bus=8, p_mw=pdc, q_mvar=0, name='dc')
    D=load_total+pdc; k=D/Pmax_total
    for _,row in gens.iterrows():
        gid=row['gen_id']; p=row['p_max_mw']*k
        if gid.startswith('gen_'):
            net.gen.at[int(gid.split('_')[1]),'p_mw']=p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]),'p_mw']=p
    pp.rundcpp(net, init='flat')
    vals={}
    for idx in net.line.index: vals[f'line_{idx}']=net.res_line.at[idx,'p_from_mw']
    for idx in net.trafo.index: vals[f'trafo_{idx}']=net.res_trafo.at[idx,'p_hv_mw']
    return vals
s0=f(0); s1=f(1)
rows=[]
for name,lim in limits.set_index('branch_id')['normal_mw'].items():
    a=s0[name]; b=s1[name]-s0[name]
    hi=(lim-a)/b if b>0 else (-lim-a)/b
    lo=(-lim-a)/b if b>0 else (lim-a)/b
    # Actually constraints: -lim <= a+b p <= lim => interval [lo,hi] depending sign
    cands=[(-lim-a)/b,(lim-a)/b]
    lo,hi=sorted(cands)
    # individual p_hi = hi
    rows.append((name, a, b, lo, hi, hi-lo))
rows_sorted=sorted(rows, key=lambda x: x[4])
print('Top 12 lowest upper bound')
for r in rows_sorted[:12]:
    print(r)
print('cap', cap)
# exact line_9
a=s0['line_9']; b=s1['line_9']-s0['line_9']; L=153.281
p_exact=(L-a)/b
print('line_9 a,b,p_exact', repr(a), repr(b), repr(p_exact))
# Check lower bounds all <=0?
max_lower=max(r[3] for r in rows)
print('max lower', max_lower)
