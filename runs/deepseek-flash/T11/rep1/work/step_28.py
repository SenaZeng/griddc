src = r'''
import json, numpy as np
ans=json.load(open('answer.json')); d=np.array(ans['d']); r=np.array(ans['r']); P=158.4; T=168
C=np.cumsum(d); R=np.cumsum(r)
print('len',len(d),len(r))
print('d in [0,0.3P]:', d.min()>=0, d.max()<=0.3*P, d.max())
print('r in [0,0.15P]:', r.min()>=0, r.max()<=0.15*P, r.max())
print('C(t-6)<=R(t):', all(R[t]-(C[t-6] if t-6>=0 else 0)>=-1e-9 for t in range(T)))
print('R(t)<=C(t):', all(R[t]<=C[t]+1e-9 for t in range(T)))
print('R(T)=C(T):', C[-1], R[-1])
print('sum d =', d.sum(), ' x=P-d+r min/max', (P-d+r).min(), (P-d+r).max())
'''
open('final_check.py','w').write(src); exec(compile(src,'final_check.py','exec'))
print(open('answer.json').read()[:200])
