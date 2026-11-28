import sys; sys.path.insert(0,'.')
import numpy as np, pandapower as pp
from dcsolve import *
from collections import defaultdict
net, gens, lim, lp = load_case()
P=100.0
net2 = pp.from_json('network.json')
set_loads(net2,1.0); dispatch(net2, gens, P)
pp.create_load(net2, bus=1, p_mw=P, q_mvar=0, name='dc')
Ltot = net2.load.p_mw.sum(); Pm = gens.p_max_mw.sum(); fac=(Ltot+P)/Pm
print('Ltot',Ltot,'fac',fac)
gbus=defaultdict(float)
for tab, idx, bus, pmax in element_map(net2, gens):
    gbus[bus]+=pmax*fac
print(dict(gbus))
print(net2.load.groupby('bus').p_mw.sum())
print(net2.gen[['bus','p_mw']])
