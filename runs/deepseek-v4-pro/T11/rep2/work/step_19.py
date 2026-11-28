import numpy as np, json
sol=np.load('final_lp_eps.npz')
d=sol['d'].copy(); r=sol['r'].copy()
d[np.abs(d)<1e-12]=0.0; r[np.abs(r)<1e-12]=0.0
P=158.4; T=168
d=np.clip(d,0,0.3*P); r=np.clip(r,0,0.15*P)
C=np.cumsum(d); R=np.cumsum(r)
print('sum d', d.sum(), 'sum r', r.sum(), 'diff', C[-1]-R[-1])
ans={'d': d.tolist(), 'r': r.tolist()}
with open('answer.json','w') as f: json.dump(ans,f)
print('written cleaned')
