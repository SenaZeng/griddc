import numpy as np, pandas as pd, pandapower as pp, copy
net=pp.from_json('network.json'); g=pd.read_csv('generators.csv'); M=np.load('M.npy')
A=np.load('A.npy');B=np.load('B.npy'); lim=pd.read_csv('limits.csv').normal_mw.values
h=pd.read_csv('load_profile.csv').h.values; Gt=g.p_max_mw.sum(); nb=24
ub=np.load('ub.npy');T=len(ub);x=np.load('lpsol3.npy');P=x[0];D=x[1:1+T];r=x[1+T:1+2*T];X=P-D+r
Gen=np.zeros(nb); 
for _,row in g.iterrows(): Gen[int(row.bus)]+=row.p_max_mw
load=np.zeros(nb)
for _,row in net.load.iterrows(): load[int(row.bus)]+=row.p_mw
def sim(t,xv):
    n=copy.deepcopy(net)
    n.load['p_mw']=0.0; n.gen['p_mw']=0.0; n.sgen['p_mw']=0.0; n.shunt['p_mw']=0.0
    L=load.sum()*h[t]
    Pinj=Gen*(L+xv)/Gt - load*h[t]
    Pinj[6]-=xv
    n.sgen=pd.DataFrame({'name':None,'bus':np.arange(nb),'p_mw':Pinj,'q_mvar':0.0,'in_service':True,'type':None,'scaling':1.0,'controllable':False})
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values]), Pinj.sum()
for t in [628,6366,1495,8442,0,100]:
    fl,s=sim(t,X[t]); lin=A*h[t]+B*X[t]
    print(t,"sumInj",round(s,9),"diff",np.abs(fl-lin).max(),"maxRatio",np.abs(fl).max(),"viol",(np.abs(fl)-lim).max())
print("line_9 at 628:",sim(628,X[628])[0][9],"limit",lim[9])
# rigid check at h min
tm=int(np.argmin(h)); Prig=(-141.947-A[9]*h[tm])/B[9]
print("Prig analytic",Prig, "ub min",ub.min(), "h",h[tm])
fl,_=sim(tm,Prig); print("rigid worst:",(np.abs(fl)-lim).max(), "line9", fl[9])
