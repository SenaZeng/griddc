code = r'''
import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx
GEN=pd.read_csv('generators.csv'); LIM=pd.read_csv('limits.csv')
PTOT=GEN.p_max_mw.sum(); BASE=pp.from_json('network.json')
PBG=BASE.load.p_mw.sum(); BG=BASE.load.p_mw.values.copy()
branches=[('line',i,r.from_bus,r.to_bus) for i,r in BASE.line.iterrows()]+[('trafo',i,r.hv_bus,r.lv_bus) for i,r in BASE.trafo.iterrows()]
def build(): return pp.from_json('network.json')
def apply(net,x):
    k=(PBG+x)/PTOT
    net.gen['p_mw']=[GEN.at[i,'p_max_mw']*k for i in range(len(net.gen))]
    net.sgen['p_mw']=[GEN.at[len(net.gen)+i,'p_max_mw']*k for i in range(len(net.sgen))]
    net.ext_grid['p_mw']=[GEN.at[len(net.gen)+len(net.sgen)+i,'p_max_mw']*k for i in range(len(net.ext_grid))]
    net.load['p_mw']=BG.copy(); net.load.at[11,'p_mw']=BG[11]+x
def flows(net):
    pp.rundcpp(net,check_connectivity=False)
    return np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
def connected(skip):
    H=nx.Graph()
    for k,i,f,t in branches:
        if (k,i)==skip: continue
        H.add_edge(f,t)
    return H.number_of_nodes()==len(BASE.bus) and nx.number_connected_components(H)==1
def maxviol(x):
    v=0.0
    net=build(); apply(net,x); f=flows(net)
    for j,(k,i,a,b) in enumerate(branches):
        bid='%s_%d'%(k,i); row=LIM[LIM.branch_id==bid].iloc[0]
        ln,le=row.normal_mw,row.emergency_mw
        if bid=='line_17': ln,le=460.121,552.145
        v=max(v,abs(f[j])-ln)
    for br in branches:
        if not connected(br[:2]): continue
        net=build(); net[br[0]].at[br[1],'in_service']=False; apply(net,x); f=flows(net)
        for j,(k,i,a,b) in enumerate(branches):
            if branches[j][:2]==br[:2]: continue
            bid='%s_%d'%(k,i); row=LIM[LIM.branch_id==bid].iloc[0]
            ln,le=row.normal_mw,row.emergency_mw
            if bid=='line_17': ln,le=460.121,552.145
            v=max(v,abs(f[j])-le)
    return v
lo,hi=200.0,400.0
for _ in range(30):
    mid=(lo+hi)/2
    if maxviol(mid)<=0: lo=mid
    else: hi=mid
print('x_max in [%.9f, %.9f]'%(lo,hi))
# extra checks at lo
net=build(); apply(net,lo); pp.rundcpp(net,check_connectivity=False)
print('sum gen MW=%.6f  load+dc=%.6f  extgrid p=%.6f  predicted=%.6f'%(
  net.res_gen.p_mw.sum()+net.res_sgen.p_mw.sum()+net.res_ext_grid.p_mw.sum(),
  net.load.p_mw.sum(), net.res_ext_grid.p_mw.iloc[0], 197.0*(PBG+lo)/PTOT))
print('line_9 flow %.6f lim 146.99'%net.res_line.p_from_mw.iloc[9])
json.dump({'value':round(lo,4)},open('answer.json','w'))
print(open('answer.json').read())
'''
open('final.py','w').write(code)
import subprocess
r=subprocess.run(['python','final.py'],capture_output=True,text=True)
print(r.stdout, r.stderr[-2000:])
