from pandapower.pypower import makePTDF, makeLODF, makeBdc
import inspect
print(inspect.getsource(makePTDF))
print('---LODF---')
print(inspect.getsource(makeLODF))