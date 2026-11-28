import pandapower as pp, numpy as np, pandas as pd
from pandapower.pypower.idx_brch import F_BUS,T_BUS,BR_X,TAP
net0=pp.from_json('network.json')
pp.rundcpp(net0)
ppc=net0._ppc
print('res_bus va', np.round(net0.res_bus.va_degree.values,3))
br=ppc['branch']; bus=ppc['bus']; nb=bus.shape[0]; nl=br.shape[0]
f=br[:,F_BUS].astype(int); t=br[:,T_BUS].astype(int)
print('branch f,t', list(zip(f,t)))
print('ppc bus PD', bus[:,2], 'gen', bus[:,1])
print('VAmax/min', bus[:,11], bus[:,12])
