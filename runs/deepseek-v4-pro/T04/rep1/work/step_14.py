import pandapower as pp, numpy as np
net=pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=False)
br=net._ppc['branch']
for i in range(br.shape[0]):
    print(i, int(br[i,0]), int(br[i,1]))
