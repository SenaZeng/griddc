import pandapower as pp
import pandas as pd
net=pp.from_json('network.json')
print('switch count', len(net.switch))
print(net.switch.to_string())
