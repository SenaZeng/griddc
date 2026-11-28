import os, glob
print(os.getcwd())
for f in glob.glob('*'):
    print(f)
print('--- prompt.md ---')
print(open('prompt.md', encoding='utf-8').read())