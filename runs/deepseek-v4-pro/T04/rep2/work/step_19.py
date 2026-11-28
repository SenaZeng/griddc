import pandapower as pp, numpy as np
net=pp.from_json('network.json')
net.line.loc[0,'in_service']=False
pp.rundcpp(net, check_connectivity=False)
br=net._ppc['internal']['branch']
print('shape', br.shape)
for i in range(len(br)):
    print(i, int(br[i,0]), int(br[i,1]), br[i,3])
