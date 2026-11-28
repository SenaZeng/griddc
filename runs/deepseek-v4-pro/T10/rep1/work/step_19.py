import pandapower as pp
net=pp.from_json('network.json')
print(net.load['scaling'].unique())
print(net.load[['bus','p_mw','scaling']].to_string())
print(net.load.groupby('bus').apply(lambda df: (df.p_mw*df.scaling).sum()).to_string())
