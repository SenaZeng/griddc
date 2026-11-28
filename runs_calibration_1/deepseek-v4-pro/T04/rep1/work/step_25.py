import pandapower as pp, numpy as np
from pandapower.pypower.makePTDF import makePTDF
net=pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=False)
H=makePTDF(net['_ppc']['baseMVA'], net['_ppc']['bus'], net['_ppc']['branch'], slack=12)
P=np.zeros(24); P[0]=1; P[12]=-1
print(H@P)
print(net.res_line.p_from_mw.values[:5]) # from earlier? this net has original flows, not unit
