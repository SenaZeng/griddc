import numpy as np, pandas as pd, json
NB=24; NBR=38
PTDF0 = np.load('ptdf_base.npy')
z = np.load('ptdfs.npz')
PTDFS = [z[f'c{j}'] for j in range(NBR)]

net_info = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
bg = np.zeros(NB)
import pandapower as pp
net = pp.from_json('network.json')
for r in net.load.itertuples(): bg[r.bus] += r.p_mw
pmax = np.zeros(NB)
for r in net_info.itertuples(): pmax[r.bus] += r.p_max_mw
H = bg.sum(); PT = pmax.sum(); print(H, PT)
b0 = pmax*H/PT - bg
coef = pmax/PT; coef[6] -= 1.0
print('sum b0', b0.sum(), 'sum coef', coef.sum())

scen = []  # (PTDF, limits vector, active mask)
scen.append((PTDF0, lim.normal_mw.values, np.ones(NBR, bool)))
for j in range(NBR):
    if j==9: continue
    mask = np.ones(NBR, bool); mask[j]=False
    scen.append((PTDFS[j], lim.emergency_mw.values, mask))
print('n scenarios', len(scen))

C = np.zeros((len(scen), NBR)); K = np.zeros((len(scen), NBR)); L = np.zeros((len(scen), NBR)); A=np.zeros((len(scen),NBR),bool)
for i,(M,lm,mask) in enumerate(scen):
    C[i] = M @ b0
    K[i] = M @ coef
    L[i] = lm
    A[i] = mask

lp = pd.read_csv('load_profile.csv'); print(lp.columns.tolist(), lp.shape)
h = lp.iloc[:,1].values if lp.shape[1]>1 else lp.iloc[:,0].values
print(h[:5], h.min(), h.max(), len(h))
np.savez('sens.npz', C=C, K=K, L=L, A=A)
