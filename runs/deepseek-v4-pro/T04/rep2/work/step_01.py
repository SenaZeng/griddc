import os, json
print(os.getcwd())
print(os.listdir('.'))
if os.path.exists('prompt.md'):
    print(open('prompt.md', encoding='utf-8').read())
