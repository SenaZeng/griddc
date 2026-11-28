import os, json
print(os.getcwd())
for f in os.listdir('.'):
    print(f, os.path.getsize(f) if os.path.isfile(f) else '')
