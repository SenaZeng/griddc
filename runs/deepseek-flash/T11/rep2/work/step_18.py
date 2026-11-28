import numpy as np, pandas as pd, pandapower as pp, scipy.sparse as sp
net=pp.from_json('network.json'); pp.rundcpp(net)
ppci=net['_ppc']['internal']
branch=ppci['branch']; nb=ppci['bus'].shape[0]; nl=branch.shape[0]
Cft=ppci['Cft'].toarray()
x=branch[:,3]; b=1/x
Bf_mine=np.diag(b)@Cft
Bf_pp=ppci['Bf'].toarray()
print(np.abs(Bf_pp-Bf_mine).max())
i,j=np.unravel_index(np.argmax(np.abs(Bf_pp-Bf_mine)), Bf_pp.shape); print(i,j,Bf_pp[i,j],Bf_mine[i,j])
print(branch[:,8][33:], branch[:,9][33:])
print(ppci['shift'])
# show Bbus compare
Bbus_pp=ppci['Bbus'].toarray(); print(np.abs(Bbus_pp-Cft.T@np.diag(b)@Cft).max())