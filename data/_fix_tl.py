import json, shutil
p='/root/.openclaw/workspace/yixue-dashboard/data/diagnose_300504_20261228.json'
d=json.load(open(p))
# timeline节点补 dims四键+event键（对齐12-21旧档schema·前端渲染契约）
ev={
 "20261120":("event","两日-13.5%A杀至15.00(RSI19.58超卖)",{"gene":"-","state":"双底15.00","forecast":"-","report":"-"}),
 "20261124":("diagnose","首诊:z=1箱体偏强·模式3+模式5双骨架·中性偏强·冲关18.29前夜",{"gene":"模式3(4/6)+模式5(3.5/5)","state":"z=1箱体偏强","forecast":"中性偏强","report":"破18.29看21.6/不破回箱体"}),
 "20261211":("event","天翼智屏框架协议签订(2026-062)",{"gene":"模式3增强(订单实锤)","state":"-","forecast":"-","report":"弱验证→落地"}),
 "20261221":("diagnose","复诊#2:跃迁剧本兑现(破18.29),奔20.89前高,C型二波成立",{"gene":"沿用双骨架","state":"z=1→2","forecast":"中性偏强","report":"过20.89→主升/C型量度26.6-33.8"}),
 "20261225":("event","工信部会议:6G+超大规模智算集群政策",{"gene":"-","state":"-","forecast":"-","report":"板块政策火引信"}),
 "20261228":("diagnose","复诊#3:放量长阳+11.79%突破18.29三重验证位·z=2",{"gene":"沿用双骨架(Q3+418%加速)","state":"z=2放量突破","forecast":"中性偏强","report":"18.3守稳看20.9-21.6·跌破回箱体"})}
tl=[]
for t in d['timeline']:
    dt=str(t.get('date','')).replace('-','')
    typ,event,dims=ev.get(dt,("event",t.get('output',''),{"gene":"-","state":"-","forecast":"-","report":"-"}))
    tl.append({"date":dt,"type":typ,"event":event,"dims":dims})
d['timeline']=tl
# view_gene.patterns补score(前端兼容)
for pat in d['view_gene']['patterns']:
    pat['score']=pat.get('total_vars')
json.dump(d,open(p,'w'),ensure_ascii=False,indent=1)
for dst in ['/root/.openclaw/workspace/yixue-dashboard/data/diagnose_300504.json',
            '/root/.openclaw/workspace/main/data/diagnose_300504.json',
            '/root/.openclaw/workspace/main/data/diagnose_300504_20261228.json']:
    shutil.copy(p,dst)
print('timeline+score修复完成')
