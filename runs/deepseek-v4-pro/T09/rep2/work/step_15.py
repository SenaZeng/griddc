import numpy as np, pandas as pd, pandapower as pp
sol=np.load('flex_sol.npz'); P=float(sol['P']); d=sol['d']; r=sol['r']; x=sol['x']
h=pd.read_csv('load_profile.csv')['h'].values
lims=pd.read_csv('limits.csv')
limits=lims['normal_mw'].values
A=np.load('A.npy'); net=pp.from_json('network.json'); gens=pd.read_csv('generators.csv')
S=gens.p_max_mw.sum(); G=gens.groupby('bus')['p_max_mw'].sum().to_dict(); L=net.load.groupby('bus')['p_mw'].sum(); B=L.sum(); Ldict=L.to_dict(); buses=list(net.bus.index)
H=np.array([G.get(b,0.0)/S*B - Ldict.get(b,0.0) for b in buses])
D=np.array([G.get(b,0.0)/S - (1.0 if b==0 else 0.0) for b in buses])
alpha=A@H; beta=A@D
flows=alpha[:,None]*h[None,:] + beta[:,None]*x[None,:]
margin=np.abs(flows)-limits[:,None]
print('max margin', margin.max())
# print top margins
idx = np.unravel_index(np.argmax(margin), margin.shape)
print('top branch', idx[0], lims.branch_id[idx[0]], 'hour', idx[1]+1, 'flow', flows[idx], 'limit', limits[idx[0]], 'margin', margin[idx])
# print all near binding within 1e-6
tol=1e-5
rows, cols = np.where(margin > -tol)
for l,t in sorted(zip(rows, cols), key=lambda z: -margin[z[0],z[1]])[:30]:
    print('near bind', lims.branch_id[l], 'hour', t+1, 'h', h[t], 'x', x[t], 'flow', flows[l,t], 'limit', limits[l], 'margin', margin[l,t])
# print schedule where d/r nonzero
print('hours with d>1e-9:', [(i+1, h[i], d[i], x[i]) for i in np.where(d>1e-8)[0]])
print('hours with r>1e-9:', [(i+1, h[i], r[i], x[i]) for i in np.where(r>1e-8)[0]])
# cumulative status
C=np.cumsum(d); R=np.cumsum(r)
print('nonzero C-R maybe')
for i in range(len(d)):
    if abs(d[i])>1e-8 or abs(r[i])>1e-8:
        print(i+1, 'h', h[i], 'd', d[i], 'r', r[i], 'x', x[i], 'C', C[i], 'R', R[i], 'C-R', C[i]-R[i])
