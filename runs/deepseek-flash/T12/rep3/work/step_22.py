import subprocess
code = r'''
import pandapower as pp, numpy as np, pandas as pd, pickle
d=pickle.load(open('setup.pkl','rb'))
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
Gmax=d['Gmax']; Ltot=d['Ltot']
def make_net(h,DC,out=None):
    net=pp.from_json('network.json'); net._ppc=None
    net.load['scaling']=h
    import pandapower as pp2
    net.load.loc[len(net.load)]=net.load.iloc[0]
    net.load.at[len(net.load)-1,'bus']=7
    net.load.at[len(net.load)-1,'p_mw']=DC
    net.load.at[len(net.load)-1,'q_mvar']=0.0
    net.load.at[len(net.load)-1,'scaling']=1.0
    S=h*Ltot+DC
    for i,r in gen.iterrows():
        kind=r.gen_id.split('_')[0]
        idx=int(r.gen_id.split('_')[1])
        p=r.p_max_mw*S/Gmax
        if kind=='gen': net.gen.at[idx,'p_mw']=p
        elif kind=='sgen': net.sgen.at[idx,'p_mw']=p
        elif kind=='ext_grid':
            pass # slack picks up
    if out is not None:
        if out<33: net.line.at[out,'in_service']=False
        else: net.trafo.at[out-33,'in_service']=False
    pp.rundcpp(net)
    return net,S
for out in [None,0,9,20,35]:
    for h,DC in [(1.0,157.3),(0.5,50.0)]:
        net,S=make_net(h,DC,out)
        res=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
        # model
        sc=[s for s in d['scen'] if s['out']==out][0]
        f=sc['A']*h*Ltot+sc['B']*DC+sc['C']
        lims=lim[sc['limitcol']].values
        print(out,h,DC,'slack',net.res_ext_grid.p_mw.values,'pmax-based',197*S/Gmax,
              'maxdiff_flow',np.abs(f-res).max(),
              'maxratio',np.max(np.abs(res)/lims))
'''
open('verify.py','w').write(code)
r=subprocess.run(['python','verify.py'],capture_output=True,text=True); print(r.stdout, r.stderr[-2000:])
