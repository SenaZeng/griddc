import json, numpy as np
a=json.load(open('answer.json'))
d=[0.0 if v==0 else v for v in a['d']]
r=[0.0 if v==0 else v for v in a['r']]
json.dump({'d':d,'r':r}, open('answer.json','w'))
print('ok', sum(d), sum(r))