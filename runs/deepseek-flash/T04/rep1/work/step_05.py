import pandapower as pp, numpy as np, pandas as pd
from pandapower.converter.pypower import to_ppc
from pandapower.pypower.makeBdc import makeBdc
net = pp.from_json('network.json')
ppc = to_ppc(net, mode='pf', calculate_voltage_angles=True, init='flat', trafo_model='t', switch_rx_ratio=2, check_connectivity=True, trafo3w_losses='hv', v_debug=False)
print(ppc.keys())
print(ppc['bus'][:, :4])
print(ppc['branch'][:,:5])
print(ppc['gen'][:,:10])
print(ppc['baseMVA'])
