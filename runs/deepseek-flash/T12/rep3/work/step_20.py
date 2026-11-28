import subprocess
code = r'''
import pandapower as pp, numpy as np, networkx as nx
net=pp.from_json('network.json')
print(len(net.line))
H=nx.MultiGraph()
for i,r in net.line.iterrows(): H.add_edge(int(r.from_bus),int(r.to_bus))
for i,r in net.trafo.iterrows(): H.add_edge(int(r.hv_bus),int(r.lv_bus))
print('base connected',nx.is_connected(H))
print('bus6 nbrs', list(H.neighbors(6)))
res=[]
for k in range(38):
    H2=H.copy()
    if k<33:
        rr=net.line.loc[k]; H2=nx.MultiGraph()
        for i,r in net.line.iterrows():
            if i==k: continue
            H2.add_edge(int(r.from_bus),int(r.to_bus))
        for i,r in net.trafo.iterrows(): H2.add_edge(int(r.hv_bus),int(r.lv_bus))
    else:
        H2=nx.MultiGraph()
        for i,r in net.line.iterrows(): H2.add_edge(int(r.from_bus),int(r.to_bus))
        for i,r in net.trafo.iterrows():
            if i==k-33: continue
            H2.add_edge(int(r.hv_bus),int(r.lv_bus))
    if not nx.is_connected(H2): res.append(k)
print('disconnected list',res)
'''
open('dbg2.py','w').write(code)
r=subprocess.run(['python','dbg2.py'],capture_output=True,text=True); print(r.stdout[:3000], r.stderr[-2000:])
