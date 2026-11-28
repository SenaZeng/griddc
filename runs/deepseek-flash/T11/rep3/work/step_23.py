import numpy as np, json
P=158.4; T=168
ans=json.load(open('answer.json')); d=np.array(ans['d']); r=np.array(ans['r'])
assert len(d)==T and len(r)==T
x=P-d+r; C=np.cumsum(d); R=np.cumsum(r)
print('bounds:', d.min(), d.max(), 0.3*P, '|', r.min(), r.max(), 0.15*P)
print('x>=0:', x.min()>=0, '| R<=C all t:', (R<=C).all(), '| terminal:', R[-1]-C[-1])
print('deadline min margin:', min(R[t]-(C[t-7] if t>=7 else 0) for t in range(T)))
print('sum d =', d.sum(), ' nonzeros:', int((d>0).sum()), int((r>0).sum()))
print('d:', np.round(d,3).tolist())
print('r:', np.round(r,3).tolist())
