import pandapower as pp, numpy as np
net=pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=False)
print('baseMVA', net._ppc['baseMVA'])
print(net._ppc['internal']['baseMVA'])
print(net.sn_mva if 'sn_mva' in net else None)
# bus column p? ppc bus columns
from pandapower.pypower.idx_bus import PD, QD, GS, BS, BUS_TYPE, BUS_I, VA, VM, BASE_KV, VMAX, VMIN
print('PD idx', PD)
print(net._ppc['bus'][:3])
