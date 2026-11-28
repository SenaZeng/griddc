code = r'''
import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx
GEN=pd.read_csv('generators.csv'); LIM=pd.read_csv('limits.csv')
PTOT=GEN.p_max_mw.sum(); BASE=pp.from_json('network.json')
PBG=BASE.load.p_mw.sum(); BG=BASE.load.p_mw.values.copy(); NL,NT=len(BASE.line),len(BASE.trafo)
branches=[('line',i,r.from_bus,r.to_bus) for i,r in BASE.line.iterrows()]+[('trafo',i,r.hv_bus,r.lv_bus) for i,r in BASE.trafo.iterrows()]
NB=len(branches)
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

def check(x, verbose=False):
    """returns (max normal ratio, max emergency ratio, viol count)"""
    worst=[]
    net=build(); apply(net,x); f=flows(net)
    for j,(k,i,a,b) in enumerate(branches):
        bid='%s_%d'%(k,i); row=LIM[LIM.branch_id==bid].iloc[0]
        ln,le=row.normal_mw,row.emergency_mw
        if bid=='line_17': ln,le=460.121,552.145
        worst.append((abs(f[j])/ln,'normal',bid,abs(f[j]),ln))
    res=[]
    for br in branches:
        if not connected(br[:2]): continue
        net=build(); net[br[0]].at[br[1],'in_service']=False; apply(net,x); f=flows(net)
        for j,(k,i,a,b) in enumerate(branches):
            if branches[j][:2]==br[:2]: continue
            bid='%s_%d'%(k,i); row=LIM[LIM.branch_id==bid].iloc[0]
            ln,le=row.normal_mw,row.emergency_mw
            if bid=='line_17': ln,le=460.121,552.145
            worst.append((abs(f[j])/le,'N1_%s_%d'%(br[0],br[1]),bid,abs(f[j]),le))
    worst.sort(reverse=True)
    return worst

for x in [257.41025, 257.45]:
    w=check(x)
    print('=== x=',x)
    for z in w[:6]: print('  ratio=%.6f case=%s branch=%s flow=%.4f lim=%.4f'%z)
    print('  violations:', sum(1 for z in w if z[0]>1+1e-9))
'''
open('verify.py','w').write(code)
import subprocess
r=subprocess.run(['python','verify.py'],capture_output=True,text=True)
print(r.stdout, r.stderr[-2000:])
