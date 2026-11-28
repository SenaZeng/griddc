import pandas as pd, numpy as np
import pandapower as pp
from scipy.optimize import linprog
net=pp.from_json('network.json')
gen=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
K=np.load('K_t.npy')
import json
mapping=json.load(open('mapping.json'))
slack=mapping['slack_bus']; non_slack=mapping['non_slack']
load_by_bus=net.load.groupby('bus')['p_mw'].sum().reindex(range(len(net.bus)), fill_value=0.0).values
nG=len(gen)
G=np.zeros((len(non_slack),nG))
for k,row in gen.iterrows():
    b=int(row['bus'])
    if b!=slack: G[non_slack.index(b),k]=1
e8=np.zeros(len(non_slack)); e8[non_slack.index(8)]=1
L=np.array([load_by_bus[b] for b in non_slack])
KG=K@G; Ke=K@e8; KL=K@L
norm=limits['normal_mw'].values
c=np.zeros(nG+1); c[-1]=-1
bounds=[(0,row['p_max_mw']) for _,row in gen.iterrows()]+[(0,None)]
Aeq=np.zeros((1,nG+1)); Aeq[0,:nG]=1; Aeq[0,-1]=-1; beq=[load_by_bus.sum()]
A=np.vstack([np.hstack([KG,-Ke.reshape(-1,1)]), np.hstack([-KG,Ke.reshape(-1,1)])])
b=np.concatenate([norm+KL, norm-KL])
res=linprog(c,A_ub=A,b_ub=b,A_eq=Aeq,b_eq=beq,bounds=bounds,method='highs')
x=res.x[:nG]; d=res.x[-1]
for i,row in gen.iterrows():
    p=x[i]
    if p>1e-8 and p<row['p_max_mw']-1e-8:
        print('partial', row['gen_id'], row['bus'], p, 'cap', row['p_max_mw'])
    elif p<1e-8 and row['p_max_mw']>1e-8:
        print('zero despite cap', row['gen_id'], row['bus'], p, 'cap', row['p_max_mw'])
print('d', repr(d))
# compute flow row line_9 = index 9
inj=G@x - L - e8*d
flow9=K[9]@inj
print('flow9', repr(flow9), 'norm', repr(norm[9]))
# print all variables
for i,row in gen.iterrows():
    print(row['gen_id'], repr(x[i]))
