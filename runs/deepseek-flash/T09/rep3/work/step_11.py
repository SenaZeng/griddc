import pandapower as pp, numpy as np
from pandapower.pypower.makePTDF import makePTDF
net=pp.from_json('network.json'); pp.runpp(net); ppci=net._ppc
H=makePTDF(ppci['baseMVA'], ppci['bus'], ppci['branch'], slack=12)
Hn=np.load('Hnum.npy')
print(np.max(np.abs(H-Hn)))
for j in [0,1,12,20]:
    print('col',j)
    print(np.round(H[:,j],4))
    print(np.round(Hn[:,j],4))
