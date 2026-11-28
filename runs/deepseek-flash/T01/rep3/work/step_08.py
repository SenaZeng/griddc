import pandapower as pp, numpy as np, pandas as pd, copy
from pandapower.converter import to_ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import PD,BUS_I
net=pp.from_json('network.json')
ppc=to_ppc(copy.deepcopy(net), init='flat'); ppc['bus'][:,PD]=0.0
out=makeBdc(ppc['bus'],ppc['branch'])
print(type(out), out if not isinstance(out,tuple) else len(out))
for o in (out if isinstance(out,tuple) else []):
    print(type(o), getattr(o,'shape',None))
