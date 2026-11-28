import json, numpy as np
phi = float(np.load('sol.npz')['phi'])
json.dump({"value": round(phi,6)}, open('answer.json','w'))
print(open('answer.json').read())