import pandapower.pypower as pyp, os, inspect
print(os.listdir(os.path.dirname(pyp.__file__)))
print([x for x in dir(pyp) if 'make' in x.lower() or 'dc' in x.lower()])