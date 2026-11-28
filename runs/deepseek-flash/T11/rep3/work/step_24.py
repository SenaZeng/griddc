import numpy as np, json
P=158.4; T=168
ans=json.load(open('answer.json'))
d=[0.0+v for v in ans['d']]; r=[0.0+v for v in ans['r']]
d=[v if v>0 else 0.0 for v in d]; r=[v if v>0 else 0.0 for v in r]
json.dump({'d':d,'r':r}, open('answer.json','w'))
# re-verify from file
a=json.load(open('answer.json')); dd=np.array(a['d']); rr=np.array(a['r']); x=P-dd+rr
C=np.cumsum(dd); R=np.cumsum(rr)
print('sum d', dd.sum(), 'min d', dd.min(), 'min r', rr.min(), 'max r', rr.max(), 'max d', dd.max())
print('x min', x.min(), 'R<=C', (R<=C).all(), 'terminal', R[-1]-C[-1],
      'deadline margin', min(R[t]-(C[t-7] if t>=7 else 0) for t in range(T)))
print('len', len(a['d']), len(a['r']))
