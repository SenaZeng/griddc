import pandapower as pp, pandas as pd
net=pp.from_json('network.json')
limits=pd.read_csv('limits.csv')
for _,r in limits.iterrows():
    bid=r.branch_id; typ,idx=bid.split('_'); idx=int(idx)
    if typ=='line':
        fb=int(net.line.at[idx,'from_bus']); tb=int(net.line.at[idx,'to_bus'])
    else:
        fb=int(net.trafo.at[idx,'hv_bus']); tb=int(net.trafo.at[idx,'lv_bus'])
    if (fb,tb)!=(int(r.from_bus),int(r.to_bus)):
        print('mismatch', bid, (fb,tb), (r.from_bus,r.to_bus))
print('done')
