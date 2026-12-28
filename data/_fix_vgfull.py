import json, shutil
p='/root/.openclaw/workspace/yixue-dashboard/data/diagnose_300504_20261228.json'
d=json.load(open(p))
vg=d['view_gene']
vg['patterns']=[
 {"id":"M3","name":"技术概念型","total_vars":6,
  "vars":[
   {"var":"题材实锤(光通信/智屏)","status":"lit","evidence":"12-25工信部6G+智算集群政策·12-11天翼智屏框架签订"},
   {"var":"运营商集采订单","status":"lit","evidence":"电信天翼智屏2026集采+移动GPON多包框架(2026-015)"},
   {"var":"华为海思链协同","status":"lit","evidence":"11-24诊断海思链定位延续·智屏主控协同"},
   {"var":"小市值弹性","status":"lit","evidence":"50.9亿总/22.5亿自由流通"},
   {"var":"技术壁垒硬度","status":"partial","evidence":"网关/智屏整机制造为主·核心芯片外购"},
   {"var":"板块性暴动","status":"partial","evidence":"12-28通信设备涨停潮(通鼎/永鼎)带动·非独立暴动"}]},
 {"id":"M5","name":"景气共振","total_vars":5,
  "vars":[
   {"var":"业绩拐点","status":"lit","evidence":"Q3单季归母+418%·前三季+277%·扣非+240.7%"},
   {"var":"营收同步","status":"lit","evidence":"前三季营收12.83亿+30.4%"},
   {"var":"毛利率改善","status":"lit","evidence":"毛利率22.3%环比改善"},
   {"var":"订单可见度","status":"partial","evidence":"框架协议已签·实际采购金额以订单结算为准(不确定)"},
   {"var":"板块景气延续","status":"partial","evidence":"通信设备政策催化首日·持续性待验"}]}]
vg['top_pattern']='M3'
vg['total_lit']=7; vg['total_partial']=3; vg['total_unlit']=1; vg['total_vars']=11
d['matrix_L1']['gene']['full_detail']='M3六维4亮2部分(题材/订单/海思链/小市值亮·技术壁垒/板块暴动部分)+M5五维3亮2部分(业绩/营收/毛利率亮·订单可见度/板块景气部分)·沿用11-24双骨架判定'
json.dump(d,open(p,'w'),ensure_ascii=False,indent=1)
for dst in ['/root/.openclaw/workspace/yixue-dashboard/data/diagnose_300504.json',
            '/root/.openclaw/workspace/main/data/diagnose_300504.json',
            '/root/.openclaw/workspace/main/data/diagnose_300504_20261228.json']:
    shutil.copy(p,dst)
print('ok')
