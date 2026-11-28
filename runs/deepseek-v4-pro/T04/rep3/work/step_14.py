import numpy as np, pandas as pd, json
from scipy.optimize import linprog

d=np.load('ptdf.npz', allow_pickle=True)
normal_ptdf=d['normal_ptdf']
cont_ptdfs=d['cont_ptdfs']
normal_lim=d['normal_lim']
emerg_lim=d['emerg_lim']
non_slack=d['non_slack_buses'].astype(int)
slack=int(d['slack_bus'])
branch_ids=list(d['branch_ids'])

gen_df=pd.read_csv('generators.csv')
gen_ids=gen_df.gen_id.tolist()
buses=gen_df.bus.to_numpy()
pmax=gen_df.p_max_mw.to_numpy(dtype=float)
n_gen=len(gen_df)
print('n_gen', n_gen, 'pmax', pmax)

import pandapower as pp
net=pp.from_json('network.json')
bg_series=net.load.groupby('bus')['p_mw'].sum()
bg=np.zeros(len(net.bus))
for b,v in bg_series.items():
    bg[int(b)]=v
total_load=bg.sum()
print('total_load', total_load)

# non_slack positions
bus_to_pos={b:i for i,b in enumerate(non_slack)}
C_ns=np.zeros((len(non_slack), n_gen))
for i,b in enumerate(buses):
    b=int(b)
    if b in bus_to_pos:
        C_ns[bus_to_pos[b], i]=1.0
print('C_ns row sums (gen count non slack)', C_ns.sum(axis=1))
L_ns=np.array([bg[b] for b in non_slack], dtype=float)
e_dc=np.zeros(len(non_slack))
e_dc[bus_to_pos[1]]=1.0
print('bus_to_pos[1]', bus_to_pos[1], 'L_ns', L_ns)

# Build normal constraints
M = normal_ptdf @ C_ns
v = normal_ptdf @ e_dc
shift = normal_ptdf @ L_ns
A_norm = np.vstack([np.hstack([M, -v[:,None]]),
                    np.hstack([-M, v[:,None]])])
b_norm = np.concatenate([normal_lim + shift, normal_lim - shift])
print('A_norm shape', A_norm.shape, 'b_norm', b_norm.shape)

# Build cont constraints
A_list=[A_norm]; b_list=[b_norm]
for cidx in range(cont_ptdfs.shape[0]):
    P=cont_ptdfs[cidx]
    M=P @ C_ns
    v=P @ e_dc
    shift=P @ L_ns
    A_c=np.vstack([np.hstack([M, -v[:,None]]),
                   np.hstack([-M, v[:,None]])])
    b_c=np.concatenate([emerg_lim + shift, emerg_lim - shift])
    A_list.append(A_c); b_list.append(b_c)
A_ub=np.vstack(A_list)
b_ub=np.concatenate(b_list)
print('A_ub shape', A_ub.shape, 'b_ub', b_ub.shape)

# equality sum Pg - Pdc = total_load
A_eq=np.zeros((1, n_gen+1))
A_eq[0,:n_gen]=1.0
A_eq[0,n_gen]=-1.0
b_eq=np.array([total_load])
print('A_eq', A_eq, b_eq)

# bounds
bounds=[(0.0, pmax[i]) for i in range(n_gen)] + [(0.0, None)]
c=np.zeros(n_gen+1); c[n_gen]=-1.0  # minimize -Pdc

res=linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print(res.success, res.message)
print('objective', -res.fun)
x=res.x
P=x[:n_gen]
Pdc=x[n_gen]
print('Pdc max', Pdc)
print('sum gen', P.sum(), 'total load+Pdc', total_load+Pdc)
print('dispatch')
for i,gid in enumerate(gen_ids):
    print(gid, P[i])
# Check normal flows and margins
I_ns = C_ns @ P - L_ns - e_dc*Pdc
flows_norm = normal_ptdf @ I_ns
print('normal flow max abs', np.max(np.abs(flows_norm)))
print('normal margins min (lim-abs)', np.min(normal_lim - np.abs(flows_norm)))
# print binding branches normal
for k,bid in enumerate(branch_ids):
    if abs(abs(flows_norm[k])-normal_lim[k]) < 1e-5:
        print('normal binding', bid, flows_norm[k], normal_lim[k])
# check contingencies
worst=[]
for cidx in range(cont_ptdfs.shape[0]):
    Pmat=cont_ptdfs[cidx]
    flows=Pmat @ I_ns
    margin=np.min(emerg_lim - np.abs(flows))
    worst.append((margin, d['cont_branch_ids'][cidx], np.argmin(emerg_lim - np.abs(flows)), np.min(emerg_lim - np.abs(flows))))
worst_sorted=sorted(worst)
print('worst contingency margins', worst_sorted[:10])
# save solution
sol={'Pdc':Pdc, 'P':P}
np.savez('solution_raw.npz', P=P, Pdc=Pdc, gen_ids=np.array(gen_ids,dtype=object))
print('saved')
