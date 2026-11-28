import numpy as np, json, pandas as pd

# Load LP solution and coefficients
sol = np.load('lp_solution.npz')
P_flex = float(sol['P'][0])

co = np.load('coeffs.npz')
F_bg = co['F_bg']; F_dc = co['F_dc']; L = co['L']
h = pd.read_csv('load_profile.csv').h.values.astype(float)

# Rigid max: P for all t with |h*F_bg + P*F_dc| <= L
P_rigid = np.inf
for i in range(len(L)):
    Fb = F_bg[i]; Fd = F_dc[i]; lim = L[i]
    if Fd > 1e-12:
        P_rigid = min(P_rigid, float(((lim - h*Fb)/Fd).min()))
    elif Fd < -1e-12:
        P_rigid = min(P_rigid, float(((lim + h*Fb)/(-Fd)).min()))
    else:
        if not (np.abs(h*Fb) <= lim).all():
            raise RuntimeError('infeasible')

ans = {'value': P_flex, 'rigid_value': P_rigid}
print(ans)
with open('answer.json','w') as f:
    json.dump(ans, f, indent=2)
print(open('answer.json').read())
