import json, numpy as np
with open('answer.json') as f: ans=json.load(f)
def clean(v):
    return 0.0 if v==0 else v
ans['d']=[clean(x) for x in ans['d']]
ans['r']=[clean(x) for x in ans['r']]
with open('answer.json','w') as f:
    json.dump(ans,f)
print('cleaned. sum d', sum(ans['d']), 'sum r', sum(ans['r']))
print('lengths', len(ans['d']), len(ans['r']))
print(ans['r'][:10])
