import pandapower as pp, numpy as np, copy
from pandapower.pypower.makePTDF import makePTDF
from pandapower.pypower.idx_brch import BR_STATUS

net=pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=False)
ppc_base=net['_ppc']

# outage line_0: compare manual vs full conversion
ppc_manual=copy.deepcopy(ppc_base)
ppc_manual['branch'][0, BR_STATUS]=0
H_manual=makePTDF(ppc_manual['baseMVA'], ppc_manual['bus'], ppc_manual['branch'], slack=12)

net2=pp.from_json('network.json')
net2.line.loc[0,'in_service']=False
# need call _pd2ppc to build ppc; easiest rundcpp? But line_0 outage connected, run dcpp
pp.rundcpp(net2, check_connectivity=False)
ppc_full=net2['_ppc']
print('full branch 0 status', ppc_full['branch'][0, BR_STATUS], 'x', ppc_full['branch'][0,3])
H_full=makePTDF(ppc_full['baseMVA'], ppc_full['bus'], ppc_full['branch'], slack=12)
print('diff max', np.max(np.abs(H_manual-H_full)))
print(H_manual[1,0], H_full[1,0])