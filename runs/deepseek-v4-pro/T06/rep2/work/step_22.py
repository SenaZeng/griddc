import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
gens=pd.read_csv('generators.csv'); Pmax_sum=gens.p_max_mw.sum()
limits=pd.read_csv('limits.csv')
limits.loc[limits.branch_id=='line_17','normal_mw']=460.121
limits.loc[limits.branch_id=='line_17','emergency_mw']=552.145
line_ids=[f'line_{i}' for i in range(33)]; trafo_ids=[f'trafo_{i}' for i in range(5)]

def flows(x):
    net=pp.from_json('network.json')
    factor=(net.load.p_mw.sum()+x)/Pmax_sum
    for i in range(10): net.gen.at[i,'p_mw']=gens.loc[i,'p_max_mw']*factor
    for i in range(22): net.sgen.at[i,'p_mw']=gens.loc[10+i,'p_max_mw']*factor; net.sgen.at[i,'q_mvar']=0
    pp.create_gen(net,bus=12,p_mw=gens.loc[32,'p_max_mw']*factor,min_p_mw=0,max_p_mw=197,name='ext_as_gen',vm_pu=net.ext_grid.vm_pu.iloc[0])
    pp.create_load(net,bus=13,p_mw=x,q_mvar=0,name='dc')
    pp.rundcpp(net, trafo_model='t')
    return net.res_line.p_from_mw.values.copy(), np.maximum(net.res_trafo.p_hv_mw.abs().values, net.res_trafo.p_lv_mw.abs().values)

f0l,f0t=flows(0)
f1l,f1t=flows(300)
ubs=[]
for i,b in enumerate(line_ids):
    a=f0l[i]; sl=(f1l[i]-a)/300
    L=limits.loc[limits.branch_id==b,'normal_mw'].values[0]
    candidates=[]
    if sl>1e-12:
        candidates.append((L-a)/sl)
        # -L bound: a+sl*x >= -L -> x >= (-L-a)/sl, lower not upper
    elif sl<-1e-12:
        # a+sl*x >= -L -> x <= (-L-a)/sl (since sl negative)
        candidates.append((-L-a)/sl)
    # positive L bound if sl negative? a+sl*x <= L -> x >= (L-a)/sl (lower)
    if candidates:
        ub=min(candidates)
        if ub>0: ubs.append((ub,b,a,sl,L))
for j,b in enumerate(trafo_ids):
    a=f0t[j]; sl=(f1t[j]-a)/300
    L=limits.loc[limits.branch_id==b,'normal_mw'].values[0]
    candidates=[]
    if sl>1e-12:
        candidates.append((L-a)/sl)
    elif sl<-1e-12:
        candidates.append((-L-a)/sl)
    if candidates:
        ub=min(candidates)
        if ub>0: ubs.append((ub,b,a,sl,L))
ubs.sort()
for u in ubs[:10]: print(u)
