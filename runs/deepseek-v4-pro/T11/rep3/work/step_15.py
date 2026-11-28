import numpy as np, json
sol=np.load('lp_solution.npz')
d=sol['d']; r=sol['r']
T=len(d)
ans={'d':[float(x) for x in d], 'r':[float(x) for x in r]}
with open('answer.json','w') as f:
    json.dump(ans,f)
print('written', len(ans['d']), len(ans['r']))
print('sum d', sum(ans['d']))
# Show first few
print(ans['d'][:10])
print(ans['r'][:10])
