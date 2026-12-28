import json, shutil
p='/root/.openclaw/workspace/yixue-dashboard/data/diagnose_300504_20261228.json'
d=json.load(open(p))
names={"题材实锤(光通信/智屏)":"题材实锤","运营商集采订单":"订单/客户","华为海思链协同":"产业链协同","小市值弹性":"市值弹性","技术壁垒硬度":"技术壁垒","板块性暴动":"板块暴动",
"业绩拐点":"业绩拐点","营收同步":"营收增速","毛利率改善":"毛利率","订单可见度":"订单可见度","板块景气延续":"板块景气"}
for pat in d['view_gene']['patterns']:
    for v in pat['vars']:
        v['name']=names.get(v['var'],v['var'][:8])
json.dump(d,open(p,'w'),ensure_ascii=False,indent=1)
for dst in ['/root/.openclaw/workspace/yixue-dashboard/data/diagnose_300504.json',
            '/root/.openclaw/workspace/main/data/diagnose_300504.json',
            '/root/.openclaw/workspace/main/data/diagnose_300504_20261228.json']:
    shutil.copy(p,dst)
print('ok')
