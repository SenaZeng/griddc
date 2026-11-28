import json, numpy as np
sol=np.load('/work/solution_flex_orig.npz')
P=float(sol['P'])
inter=np.load('/work/intervals_orig.npz')
rigid=float(inter['Ymax'].min())
ans={"value": P, "rigid_value": rigid}
with open('/work/answer.json','w') as f:
    json.dump(ans,f)
print(ans)
print(open('/work/answer.json').read())