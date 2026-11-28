import pandas as pd, numpy as np, json
import pandapower as pp
from scipy.optimize import linprog

net=pp.from_json('network.json')
gen=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
K=np.load('K.npy')
with open('mapping.json') as f: mapping=json.load(f)
slack_bus=mapping['slack_bus']; non_slack=mapping['non_slack']
nbus=len(net.bus)
load_by_bus=net.load.groupby('bus')['p_mw'].sum()
load_by_bus=load_by_bus.reindex(range(nbus), fill_value=0.0).values
print('load_by_bus', load_by_bus)

gens=gen.copy()
nG=len(gens)
G_excl=np.zeros((len(non_slack), nG))
for k,row in gens.iterrows():
    b=int(row['bus'])
    if b!=slack_bus:
        j=non_slack.index(b)
        G_excl[j,k]=1.0
# e8 for d
d_bus=8
e8=np.zeros(len(non_slack))
if d_bus!=slack_bus:
    e8[non_slack.index(d_bus)]=1.0
else:
    print('d bus is slack, not handled')

L_excl=np.array([load_by_bus[b] for b in non_slack])
KG=K @ G_excl
Ke=K @ e8
KL=K @ L_excl
norm=limits['normal_mw'].values  # order line_0..line_32, trafo_0..trafo_4 matches K rows? yes if limits order matches. check limits branch ids.
print('limits head', limits.head())
print('limits branch ids', limits['branch_id'].tolist())

# Check K row order: we concatenated line then trafo; limits file order is line_0..line_32 then trafo_0..trafo_4. Verify first ids.
# Construct objective: variables [x(33), d]
c=np.zeros(nG+1); c[-1]=-1
# bounds
bounds=[(0,row['p_max_mw']) for _,row in gens.iterrows()] + [(0, None)]
# equality overall balance: sum x - total_load - d = 0
A_eq=np.zeros((1,nG+1)); A_eq[0,:nG]=1; A_eq[0,-1]=-1
b_eq=[load_by_bus.sum()]
# inequality
A_ub=[]; b_ub=[]
# flow <= norm
# KG x - Ke d <= norm + KL
A1=np.hstack([KG, -Ke.reshape(-1,1)])
b1=norm + KL
# -flow <= norm => -KG x + Ke d <= norm - KL
A2=np.hstack([-KG, Ke.reshape(-1,1)])
b2=norm - KL
A_ub=np.vstack([A1,A2]); b_ub=np.concatenate([b1,b2])
print('A_ub shape', A_ub.shape)
res=linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print(res.success, res.message)
print('obj', -res.fun)
x=res.x[:nG]; d=res.x[-1]
print('d', d)
print('gen sum', x.sum(), 'load+dc', load_by_bus.sum()+d)
print('gen slack units', gens.iloc[gens['bus'].values==slack_bus]['gen_id'].tolist())
for k,row in gens.iterrows():
    if x[k]>1e-7:
        print(row['gen_id'], row['bus'], x[k], 'cap', row['p_max_mw'])
# compute flows from K
inj_excl=G_excl@x - L_excl - e8*d
flows=K@inj_excl
print('max abs flow', np.max(np.abs(flows)))
limit_viol=[]
for i,row in limits.iterrows():
    if abs(flows[i]) > row['normal_mw'] + 1e-6:
        limit_viol.append((row['branch_id'], flows[i], row['normal_mw']))
print('viol', limit_viol)
# binding constraints
for i,row in limits.iterrows():
    if abs(abs(flows[i])-row['normal_mw'])<1e-4:
        print('bind', row['branch_id'], flows[i], row['normal_mw'])
