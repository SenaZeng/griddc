import numpy as np, pandas as pd, pandapower as pp
x=np.load('x.npy'); gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); A=np.load('A.npy')
print([repr(v) for v in x])
print('line_9 idx', lim.index[lim.branch_id=='line_9'])
# sensitivity of line_9 to dc: increase dc by 1, gen_2 (bus6) compensates
G=np.zeros((24,len(gens)))
for k,b in enumerate(gens.bus.values): G[b,k]=1
k2 = gens.index[gens.gen_id=='gen_2'][0]
d = A[:,8]*1 + A[:,6]*1 + A[:,6]*0  # dc +1 at bus8, gen_2 +1 at bus6
print('d flow dc -> line_9', d[9], 'and all', np.round(d,4))