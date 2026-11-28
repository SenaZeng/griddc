import numpy as np, pandas as pd, pickle, pandapower as pp, json, copy
from scipy.optimize import linprog
net = pp.from_json('network.json')
NB=24; NL=len(net.line); NT=len(net.trafo); NBR=NL+NT
gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
As=pickle.load(open('As.pkl','rb'))
branches=[('line',i) for i in net.line.index]+[('trafo',i) for i in net.trafo.index]
NG=len(gens)
norm=limits.normal_mw.values; emer=limits.emergency_mw.values
Cg=np.zeros((NB,NG))
for j,r in gens.iterrows(): Cg[r.bus,j]=1.0
Lbus=np.bincount(net.load.bus.values, weights=net.load.p_mw.values, minlength=NB)
e1=np.zeros(NB); e1[1]=1.0
n=NG+1
def solve(margin):
    A_ub=[]; b_ub=[]
    def add_case(M, lims, mask=None):
        lims=np.array(lims)-margin
        Ac=M@Cg; Al=M@Lbus; Ad=M@e1
        for k in range(M.shape[0]):
            if mask is not None and not mask[k]: continue
            row=np.zeros(n); row[:NG]=Ac[k]; row[NG]=-Ad[k]
            A_ub.append(row); b_ub.append(lims[k]+Al[k])
            A_ub.append(-row); b_ub.append(lims[k]-Al[k])
    add_case(As['base'], norm)
    for br in branches:
        if br==('line',9): continue
        mask=np.ones(NBR,bool); mask[branches.index(br)]=False
        add_case(As[br], emer, mask)
    A_eq=np.zeros((1,n)); A_eq[0,:NG]=1; A_eq[0,NG]=-1
    res=linprog(np.r_[np.zeros(NG),-1.0], A_ub=np.array(A_ub), b_ub=np.array(b_ub),
                A_eq=A_eq, b_eq=np.array([Lbus.sum()]),
                bounds=[(0,r.p_max_mw) for _,r in gens.iterrows()]+[(0,None)], method='highs')
    return res
r0=solve(0.0); print('exact optimum', r0.x[NG])
r=solve(3e-5); print('margin 3e-5', r.x[NG])
x=r.x
disp={gid: round(float(v),6) for gid,v in zip(gens.gen_id, x[:NG])}
dc=round(sum(disp.values())-float(Lbus.sum()),6)
print('dc', dc)
answer={"value": dc, "dispatch": disp}
json.dump(answer, open('answer.json','w'), indent=1)

# verify
disp=answer['dispatch']; dc=answer['value']
netc=copy.deepcopy(net)
for gid in gens.gen_id:
    if gid.startswith('gen_'): netc.gen.at[int(gid.split('_')[1]),'p_mw']=disp[gid]
    elif gid.startswith('sgen_'): netc.sgen.at[int(gid.split('_')[1]),'p_mw']=disp[gid]
netc.load.at[1,'p_mw']=netc.load.at[1,'p_mw']+dc
pp.rundcpp(netc)
f=np.concatenate([netc.res_line.p_from_mw.values, netc.res_trafo.p_hv_mw.values])
print('balance', abs(sum(disp.values())-net.load.p_mw.sum()-dc), 'ext_grid', netc.res_ext_grid.p_mw.values)
print('base max ratio', (np.abs(f)/norm).max())
worst=0; wi=None
for br in branches:
    netd=copy.deepcopy(net)
    for gid in gens.gen_id:
        if gid.startswith('gen_'): netd.gen.at[int(gid.split('_')[1]),'p_mw']=disp[gid]
        elif gid.startswith('sgen_'): netd.sgen.at[int(gid.split('_')[1]),'p_mw']=disp[gid]
    netd.load.at[1,'p_mw']=netd.load.at[1,'p_mw']+dc
    kind,idx=br
    (netd.line if kind=='line' else netd.trafo).at[idx,'in_service']=False
    try: pp.rundcpp(netd)
    except Exception: print('skip islanding',br); continue
    fd=np.concatenate([netd.res_line.p_from_mw.values, netd.res_trafo.p_hv_mw.values])
    m=np.ones(len(branches),bool); m[branches.index(br)]=False
    rr=(np.abs(fd)/emer)[m]
    if rr.max()>worst: worst=rr.max(); wi=(br, fd[m][np.argmax(rr)], emer[m][np.argmax(rr)])
print('worst cont ratio', worst, wi)
print('bounds ok', all(-1e-12<=disp[g]<=float(gens.loc[gens.gen_id==g,'p_max_mw'].iloc[0])+1e-12 for g in disp))
