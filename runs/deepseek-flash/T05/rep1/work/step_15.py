import json, pickle, numpy as np, pandas as pd
cons = pickle.load(open('cons.pkl','rb'))
Dmax = 106.80738385818324
sel = [(c[1], c[2], abs(c[2] is None)) for c in cons if c[4]>0 and abs(c[2]+c[3]*Dmax)/c[4] >= 0.999]
print(sel)
ans = {"constraints": [{"branch": b, "outage": o} for (b,o,_) in sel]}
json.dump(ans, open('answer.json','w'), indent=1)
print(open('answer.json').read())
# also check generation adequacy
print('gen ratio', (2731.725+Dmax)/3405.0)
