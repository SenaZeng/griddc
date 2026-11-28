import os, glob
print(os.getcwd())
print(glob.glob('*'))
print('--- prompt.md ---')
with open('prompt.md', encoding='utf-8') as f:
    print(f.read())
