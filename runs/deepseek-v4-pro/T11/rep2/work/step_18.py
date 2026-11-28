import numpy as np, json
sol=np.load('final_lp_eps.npz')
d=sol['d']; r=sol['r']
# Ensure nonnegative, bounds
P=158.4; T=168
d=np.clip(d,0,0.3*P); r=np.clip(r,0,0.15*P)
# Optionally enforce exact terminal equality by tiny adjustment to last r? Let's inspect last values and slack.
C=np.cumsum(d); R=np.cumsum(r)
print('last d,r,q', d[-1], r[-1], P-d[-1]+r[-1])
print('end diff', C[-1]-R[-1])
# We'll leave full floats.
ans={'d': d.tolist(), 'r': r.tolist()}
with open('answer.json','w') as f:
    json.dump(ans, f)
print('written')
# print first few
print(ans['d'][:10])
print(ans['r'][:10])
