import pandapower as pp, numpy as np
net = pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=True)
ppc = net._ppc
print(ppc['branch'][33:38])
# column names? dtype.names? likely no names. Print columns index
br = ppc['branch']
for i in range(33,38):
    print(i, 'r', br[i,2], 'x', br[i,3], 'b', br[i,4], 'rateA', br[i,5], 'ratio', br[i,8], 'angle', br[i,9])
