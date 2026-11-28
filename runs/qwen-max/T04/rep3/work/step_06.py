script = r'''
import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx
from pandapower.pypower.makeBdc import makeBdc
from scipy.optimize import linprog

net = pp.from_json('network.json')
pp.rundcpp(net)
ppc = net._ppc
bus = ppc['bus']; branch = ppc['branch']
nb = bus.shape[0]; nl = branch.shape[0]
ref = int(np.where(bus[:,1]==3)[0][0])

def ptdf_of(br):
    Bbus, Bf, Pbusinj, Pfinj = makeBdc(bus, br)
    keep = [i for i in range(nb) if i!=ref]
    Binv = np.linalg.inv(Bbus[keep,:][:,keep].toarray())
    P = np.zeros((br.shape[0], nb))
    P[:,keep] = Bf[:,keep].toarray() @ Binv
    const = Pfinj - P @ Pbusinj
    return P, const

P0, c0 = ptdf_of(branch)
print('const term max abs:', np.max(np.abs(c0)))

branch_names = [f'line_{i}' for i in range(len(net.line))] + [f'trafo_{i}' for i in range(len(net.trafo))]
limits = pd.read_csv('limits.csv').set_index('branch_id').loc[branch_names]
normal = limits['normal_mw'].values; emerg = limits['emergency_mw'].values
fbus = branch[:,0].astype(int); tbus = branch[:,1].astype(int)
buslook = net._pd2ppc_lookups['bus']
for k,name in enumerate(branch_names):
    assert fbus[k]==buslook[int(limits.loc[name,'from_bus'])] and tbus[k]==buslook[int(limits.loc[name,'to_bus'])], name

gens = pd.read_csv('generators.csv')
ng = len(gens)
gbus_ppc = [buslook[int(b)] for b in gens['bus']]
pmax = gens['p_max_mw'].values
h = float(pd.read_csv('load_profile.csv')['h'].iloc[0])
loadvec = np.zeros(nb)
for _,r in net.load.iterrows():
    loadvec[buslook[int(r['bus'])]] += h*r['p_mw']*r['scaling']
total_load = loadvec.sum()
dc_ppc = buslook[1]
print('total load', total_load, 'sum pmax', pmax.sum())

nv = ng+1
Aeq = np.zeros((1,nv)); Aeq[0,:ng]=1; Aeq[0,ng]=-1
beq = np.array([total_load])
M = np.zeros((nb,nv))
for i,bb in enumerate(gbus_ppc): M[bb,i] += 1.0
M[dc_ppc,ng] -= 1.0

rows=[]; rhs=[]; tags=[]
def add_scenario(P, const, keep_branches, lim, tag):
    A = P @ M
    b = const - P @ loadvec
    for j,k in enumerate(keep_branches):
        rows.append(A[j]);  rhs.append(lim[k]-b[j]); tags.append((tag,branch_names[k],'+'))
        rows.append(-A[j]); rhs.append(lim[k]+b[j]); tags.append((tag,branch_names[k],'-'))

add_scenario(P0, c0, list(range(nl)), normal, 'base')
nscen=0
for c in range(nl):
    Gc = nx.Graph(); Gc.add_nodes_from(range(nb))
    for k in range(nl):
        if k!=c: Gc.add_edge(fbus[k], tbus[k])
    if not nx.is_connected(Gc):
        print('skip disconnected contingency', branch_names[c]); continue
    Pc, cc = ptdf_of(np.delete(branch, c, axis=0))
    add_scenario(Pc, cc, [k for k in range(nl) if k!=c], emerg, 'out_'+branch_names[c])
    nscen+=1
print('contingencies considered:', nscen, 'constraint rows:', len(rows))

Aub = np.array(rows); bub = np.array(rhs)
cobj = np.zeros(nv); cobj[ng] = -1
bounds = [(0,pm) for pm in pmax] + [(0,None)]
res = linprog(cobj, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print(res.status, res.message)
x = res.x
d = x[ng]
print('max DC power =', d)
dispatch = {gens['gen_id'][i]: float(x[i]) for i in range(ng)}
print(dispatch)
# binding constraints
slack = bub - Aub@x
for i in np.argsort(slack)[:12]:
    print('tight:', tags[i], 'slack', slack[i])
json.dump({'value': float(d), 'dispatch': dispatch}, open('answer_draft.json','w'), indent=1)
np.save('sol_x.npy', x)
'''
open('solve.py','w').write(script)
exec(script)