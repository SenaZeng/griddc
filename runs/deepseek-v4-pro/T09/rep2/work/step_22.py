import numpy as np, pandas as pd, pandapower as pp
sol=np.load('flex_sol.npz'); P=float(sol['P']); x=sol['x']
h=pd.read_csv('load_profile.csv')['h'].values
lims=pd.read_csv('limits.csv'); limits=lims['normal_mw'].values
A=np.load('A.npy'); net=pp.from_json('network.json'); gens=pd.read_csv('generators.csv')
S=gens.p_max_mw.sum(); G=gens.groupby('bus')['p_max_mw'].sum().to_dict(); L=net.load.groupby('bus')['p_mw'].sum(); B=L.sum(); Ldict=L.to_dict(); buses=list(net.bus.index)
H=np.array([G.get(b,0.0)/S*B - Ldict.get(b,0.0) for b in buses]); D=np.array([G.get(b,0.0)/S - (1.0 if b==0 else 0.0) for b in buses])
alpha=A@H; beta=A@D
flows=alpha[:,None]*h[None,:] + beta[:,None]*x[None,:]
margin=np.abs(flows)-limits[:,None]
# top 10 branch max margins
branch_margin=margin.max(axis=1)
order=np.argsort(branch_margin)[::-1]
for l in order[:10]:
    print('branch', lims.branch_id[l], 'max margin', branch_margin[l], 'limit', limits[l])
# count near zero for line_0
print('line_0 binding hours count margin>-1e-6', np.sum(margin[0]>-1e-6))
print('line_0 min margin', margin[0].min(), 'max', margin[0].max())
# line_0 flow at all hours vs limit
