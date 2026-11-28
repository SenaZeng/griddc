import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
pp.rundcpp(net)
ppc = net._ppc
print('baseMVA', ppc['baseMVA'], net.sn_mva)
br = ppc['branch']; nb=len(ppc['bus']); nl=br.shape[0]
print(br[:,:5])
print(br[:,9], br[:,8])  # tap, status
