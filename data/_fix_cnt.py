import json, shutil
p='/root/.openclaw/workspace/yixue-dashboard/data/diagnose_300504_20261228.json'
d=json.load(open(p))
d['view_gene']['total_partial']=4
json.dump(d,open(p,'w'),ensure_ascii=False,indent=1)
for dst in ['/root/.openclaw/workspace/yixue-dashboard/data/diagnose_300504.json',
            '/root/.openclaw/workspace/main/data/diagnose_300504.json',
            '/root/.openclaw/workspace/main/data/diagnose_300504_20261228.json']:
    shutil.copy(p,dst)
print('ok')
