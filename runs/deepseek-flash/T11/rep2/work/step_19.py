import numpy as np, pandas as pd, pandapower as pp
net=pp.from_json('network.json'); pp.rundcpp(net)
ppci=net['_ppc']['internal']; branch=ppci['branch']; nb=ppci['bus'].shape[0]; nl=branch.shape[0]
Cft=ppci['Cft'].toarray(); x=branch[:,3]; tap=branch[:,8]
for cand,name in [(1/(x*tap),'x*tap'),(1/(x*tap**2),'x*tap^2')]:
    print(name, np.abs(ppci['Bf'].toarray()-np.diag(cand)@Cft).max())
print(ppci['Bf'].toarray()[33][:6])
print(np.diag(1/(x*tap))[33,33])