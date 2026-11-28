import numpy as np, json
d = json.load(open('model.json'))
M = np.load('M.npy'); f0 = np.load('f0.npy')
h = np.array(d['h']); share=np.array(d['share']); lb=np.array(d['load_base'])
Lbg=d['Lbg']; G=d['G']; normal=np.array(d['normal']); names=d['branch_names']
e6 = np.zeros(len(share)); e6[6]=1.0
A = M @ (share*Lbg - lb)
B = M @ (share - e6)

ub = G - h.max()*Lbg
binding = ('gen_capacity', None, None)
lbnd = 0.0
for l in range(len(names)):
    for t in range(len(h)):
        a = h[t]*A[l]; b = B[l]; L = normal[l]
        if abs(b) < 1e-12:
            if abs(a) > L + 1e-9:
                print('INFEASIBLE branch', names[l], t)
            continue
        u1 = (L - a)/b; u2 = (-L - a)/b
        u = max(u1,u2); lo = min(u1,u2)
        if u < ub:
            ub = u; binding = (names[l], t+1, h[t])
        lbnd = max(lbnd, lo)
print('max Pdc =', ub, 'binding:', binding, 'lower bound needed:', lbnd)
print('gen cap ub:', G - h.max()*Lbg)
# show top few tight constraints
cands=[]
for l in range(len(names)):
    if abs(B[l])<1e-12: continue
    for t in range(len(h)):
        a=h[t]*A[l]; b=B[l]; L=normal[l]
        u=max((L-a)/b,(-L-a)/b)
        cands.append((u,names[l],t+1,h[t],A[l],B[l]))
cands.sort()
for c in cands[:8]: print(c)
json.dump({'Pdc':ub}, open('pdc.json','w'))