import os,json
print(os.listdir('.'))
print(open('answer.json').read())
print(json.load(open('answer.json')))
