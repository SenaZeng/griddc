import pandapower as pp, numpy as np, pandas as pd
from pandapower.converter import to_ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_brch import F_BUS,T_BUS,BR_X,BR_R,TAP,SHIFT,BR_STATUS,PF,QF,PT,QT
from pandapower.pypower.idx_bus import PD,BUS_I,GS
net=pp.from_json('network.json')
ppc=to_ppc(net, init='flat')
print(ppc['baseMVA'])
br=ppc['branch']; print(br.shape); print(br[:,[F_BUS,T_BUS,BR_X,BR_STATUS,PF,PT]])
print(ppc['bus'][:,[PD,GS]])
