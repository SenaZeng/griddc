import subprocess
code = r'''
import pandapower as pp, numpy as np, networkx as nx
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE, REF
net=pp.from_json('network.json'); net._ppc=None; pp.rundcpp(net)
def connected_without(k):
    H=nx.MultiGraph()
    for i,r in net.line.iterrows():
        if k==i: continue
        H.add_edge(int(r.from_bus),int(r.to_bus))
    for i,r in net.trafo.iterrows():
        if k==33+i: continue
        H.add_edge(int(r.hv_bus),int(r.lv_bus))
    return nx.is_connected(H), sorted(nx.connected_components(H), key=len)[:-1] if not nx.is_connected(H) else []
for k in range(38):
    c,comp=connected_without(k)
    if not c: print('disconnected',k,'lines' if k<33 else 'trafo',comp)
'''
open('dbg.py','w').write(code)
r=subprocess.run(['python','dbg.py'],capture_output=True,text=True); print(r.stdout, r.stderr[-1500:])
