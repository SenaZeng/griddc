import os, glob
print(os.getcwd())
for f in glob.glob('*'):
    print(f, os.path.getsize(f))
print('--- prompt ---')
with open('prompt.md', encoding='utf-8') as fh:
    print(fh.read())
