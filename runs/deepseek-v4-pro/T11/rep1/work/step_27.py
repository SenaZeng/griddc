import json, numpy as np
ans=json.load(open('answer_eps_1e-05.json'))
d=[0.0 if x==0 else x for x in ans['d']]
r=[0.0 if x==0 else x for x in ans['r']]
P=158.4; T=168
assert len(d)==len(r)==T
# convert to lists already
d=np.array(d); r=np.array(r)
C=np.cumsum(d); R=np.cumsum(r)
for t in range(T):
    assert R[t] <= C[t] + 1e-9
    prev=C[t-6] if t>=6 else 0.0
    assert prev <= R[t] + 1e-9
assert abs(R[-1]-C[-1])<1e-9
print('sum d',d.sum(),'sum r',r.sum())
with open('answer.json','w') as f:
    json.dump({'d':d.tolist(),'r':r.tolist()}, f, allow_nan=False)
print('wrote final answer.json')
print(open('answer.json').read()[:160])