import json, pickle, numpy as np
cons = pickle.load(open('cons.pkl','rb'))
Dmax = 106.80738385818324
sel=[]
for (name, ko, c0, c1, lim) in cons:
    r = abs(c0 + c1*Dmax)/lim
    if r >= 0.999:
        sel.append((name, ko, r))
print(sel)
ans = {"constraints": [{"branch": b, "outage": o} for (b,o,r) in sel]}
json.dump(ans, open('answer.json','w'), indent=1)
print(open('answer.json').read())
print('gen ratio', (2731.725+Dmax)/3405.0)
