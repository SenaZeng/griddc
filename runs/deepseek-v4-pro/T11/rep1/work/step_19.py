import json, numpy as np
ans=json.load(open('answer.json'))
d=ans['d']; r=ans['r']
# Clean negative zeros only
d=[0.0 if x==0 else x for x in d]
r=[0.0 if x==0 else x for x in r]
# verify lengths and bounds
P=158.4
assert len(d)==len(r)==168
for x in d+r:
    if x < -1e-12: print('negative')
print('sum d',sum(d),'sum r',sum(r))
with open('answer.json','w') as f:
    json.dump({'d':d,'r':r}, f, allow_nan=False)
print('wrote cleaned answer.json')
print(open('answer.json').read()[:200])