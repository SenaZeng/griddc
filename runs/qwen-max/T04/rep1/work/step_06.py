import pandapower.auxiliary as aux
print([n for n in dir(aux) if 'option' in n.lower()])
import inspect, pandapower
print(pandapower.__version__)