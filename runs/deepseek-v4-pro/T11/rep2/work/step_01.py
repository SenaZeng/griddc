import os
print(os.getcwd())
for f in os.listdir('.'):
    print(f)
print('---prompt---')
print(open('prompt.md', encoding='utf-8').read())
