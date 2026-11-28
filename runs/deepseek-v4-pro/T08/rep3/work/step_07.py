import pandapower as pp, numpy as np
net = pp.from_json('network.json')
ppc = pp.converter.to_ppc(net, calculate_voltage_angles=False, init='flat')
from pandapower.pypower.idx_bus import BUS_I, BUS_TYPE, PD, QD, GS, BS, BUS_AREA, VM, VA, BASE_KV, ZONE, VMAX, VMIN, LAM_P, LAM_Q, MU_VMAX, MU_VMIN, REF
print(ppc['bus'][:, [BUS_I,BUS_TYPE,PD,GS,BS,REF]])
