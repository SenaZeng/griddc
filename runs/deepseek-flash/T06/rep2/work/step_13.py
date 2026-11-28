code = r'''
import pandapower as pp, pandas as pd, numpy as np, networkx as nx, warnings
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv'); lim_df = pd.read_csv('limits.csv')
BG = net.load.p_mw.sum()
branches = [('line',i) for i in net.line.index]+[('trafo',i) for i in net.trafo.index]
limits={}
for _,r in lim_df.iterrows():
    k,ix=r.branch_id.rsplit('_',1); ix=int(ix)
    n_,e_=r.normal_mw,r.emergency_mw
    if r.branch_id=='line_17': n_,e_=460.121,552.145
    limits[(k,ix)]=(n_,e_)
pp.create_load(net, bus=13, p_mw=0.0, name='dc')
dcidx=net.load.index[-1]
gdf = gen_df[~gen_df.gen_id.str.startswith('ext')].copy()
Ptot = gdf.p_max_mw.sum()
def run(dc):
    for i,row in gdf.iterrows():
        g=row.p_max_mw*(BG+dc)/Ptot
        k,ix=row.gen_id.rsplit('_',1); ix=int(ix)
        net[k].at[ix,'p_mw']=g
    net.load.at[dcidx,'p_mw']=dc
    pp.rundcpp(net)
    return {(t,i):(net.res_line.at[i,'p_from_mw'] if t=='line' else net.res_trafo.at[i,'p_hv_mw']) for t,i in branches if net[t].at[i,'in_service']}
up=np.inf; who=None
for out in [None]+branches:
    for t,i in branches: net[t].at[i,'in_service']=True
    if out: net[out[0]].at[out[1],'in_service']=False
    G=nx.Graph(); G.add_nodes_from(net.bus.index)
    for t,i in branches:
        if out and (t,i)==out: continue
        if t=='line': G.add_edge(net.line.at[i,'from_bus'],net.line.at[i,'to_bus'])
        else: G.add_edge(net.trafo.at[i,'hv_bus'],net.trafo.at[i,'lv_bus'])
    if not nx.is_connected(G): continue
    fa=run(0.0); fb=run(1000.0)
    for k in fa:
        a_=fa[k]; b_=(fb[k]-a_)/1000.0; L=limits[k][0] if out is None else limits[k][1]
        if abs(b_)>1e-12:
            hi=max((-L-a_)/b_,(L-a_)/b_)
            if hi<up: up=hi; who=(out,k,round(a_,3),round(b_,6),L)
print('excl ext_grid upper', up, who)
'''
open('step_f.py','w').write(code)
exec(compile(code,'s','exec'))
