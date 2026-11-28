import pandapower as pp, numpy as np
net=pp.from_json('network.json')
net.line.loc[0,'in_service']=False
pp.rundcpp(net, check_connectivity=False)
br=net._ppc['branch']
print('shape', br.shape)
for r in range(br.shape[0]):
    print(r, 'f', int(br[r,0]), 't', int(br[r,1]), 'status col?', br[r,10])
