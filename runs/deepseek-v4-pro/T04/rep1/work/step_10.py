import pandapower as pp, numpy as np
net = pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=True)
ppc = net._ppc
Bf = ppc['internal']['Bf'].toarray()
Bbus = ppc['internal']['Bbus'].toarray()
print('baseMVA', ppc['baseMVA'])
for r in range(33,38):
    row = Bf[r]
    nz = np.nonzero(row)[0]
    print('branch', r, 'nz', nz, row[nz])
print('Bbus rows 23,2,10,8,11,9:')
for i in [23,2,10,8,11,9]:
    print(i, Bbus[i])
