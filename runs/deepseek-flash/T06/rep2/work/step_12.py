code = r'''
import pandas as pd, numpy as np
a = 124.31068281938326
b = (168.3635462555066-a)/500
print('b', repr(b))
print('dc*', repr((146.99-a)/b))

# alternative: exclude ext_grid from total capacity
import pandapower as pp, networkx as nx, warnings
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
lim_df = pd.read_csv('limits.csv')
BG = net.load.p_mw.sum()
branches = [('line',i) for i in net.line.index]+[('trafo',i) for i in net.trafo.index]
limits={}
for _,r in lim_df.iterrows():
    kind, idx = r.branch_id.rsplit('_',1); idx=int(idx)
    n_,e_=r.normal_mw,r.emergency_mw
    if r.branch_id=='line_17': n_,e_=460.121,552.145
    limits[(kind,idx)]=(n_,e_)

def run(gen_table, Ptot, dc):
    # set dispatch
    for i,row in gen_table.iterrows():
        g = row.p_max_mw*(BG+dc)/Ptot
        k,ix = row.gen_id.rsplit('_',1); ix=int(ix)
        if k=='gen': net.gen.at[ix,'p_mw']=g
        elif k=='sgen': net.sgen.at[ix,'p_mw']=g
    net.load.at[100,'p_mw']=dc   # dc load index
    pp.rundcpp(net)
    out={}
    for t,i in branches:
        if not net[t].at[i,'in_service']: continue
        out[(t,i)] = net.res_line.at[i,'p_from_mw'] if t=='line' else net.res_trafo.at[i,'p_hv_mw']
    return out

dcidx = pp.create_load(net, bus=13, p_mw=0.0, name='dc')
print('dc load index', dcidx)

def analyze(gdf, Ptot, label):
    up = np.inf
    for out in [None]+branches:
        for t,i in branches: net[t].at[i,'in_service']=True
        if out: net[out[0]].at[out[1],'in_service']=False
        # connectivity
        G=nx.Graph(); G.add_nodes_from(net.bus.index)
        for t,i in branches:
            if out and (t,i)==out: continue
            if t=='line': G.add_edge(net.line.at[i,'from_bus'],net.line.at[i,'to_bus'])
            else: G.add_edge(net.trafo.at[i,'hv_bus'],net.trafo.at[i,'lv_bus'])
        if not nx.is_connected(G): continue
        fa=run(gdf,Ptot,0.0); fb=run(gdf,Ptot,1000.0)
        for k in fa:
            a_=fa[k]; b_=(fb[k]-a_)/1000.0
            L = limits[k][0] if out is None else limits[k][1]
            if abs(b_)>1e-12:
                r1=(-L-a_)/b_; r2=(L-a_)/b_
                hi=max(r1,r2)
                if hi<up: up=hi; who=(out,k,a_,b_,L)
    print(label,'upper=',up, who)

for t,i in branches: net[t].at[i,'in_service']=True
gdf_all = gen_df.copy(); analyze(gdf_all, gdf_all.p_max_mw.sum(), 'incl ext_grid')
gdf_noext = gen_df[~gen_df.gen_id.str.startswith('ext')].copy(); analyze(gdf_noext, gdf_noext.p_max_mw.sum(), 'excl ext_grid')
'''
open('step_e.py','w').write(code)
exec(compile(code,'s','exec'))
