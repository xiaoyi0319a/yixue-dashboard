#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
enrichment_ratio.py — 满弓池富集倍数周报计算工具（可复跑标准件）
用法: python3 enrichment_ratio.py
输出: /root/.openclaw/workspace/outputs/富集倍数_周报.json （覆盖式更新）

════════════════════════════ 口径固化（docstring即规范） ════════════════════════════
富集倍数 = (池内点火数 / 池在册数) ÷ (全市场涨停数 / 全市场只数)
  · 池内点火 = 涨停或放量大阳事件，按 (code,date) 去重后逐事件计；同一票同日多源命中只计一次
  · 点火事件源（union三源，输出分源列示）:
      S1 台账  memory/满弓/池内启动观察.jsonl（ignite_type字段：涨停/放量大阳；event_date=记录date）
      S2 归因库 memory/满弓/归因库.jsonl 筛"点火类"：category∈{点火,点火熄灭} 或 note含"点火"；
         event_date=记录date（⚠事后补记/状态迁移记录按记录日期归周，单独列示不计入周点火数）：
         note含"移交火源点火档"或category="移出缩量区"的批量状态迁移记录 → 排除出周计数，单列excluded
      S3 天梯∩池 当日涨停名单 ∩ 当日归档快照strong层roster（涨停口径；mid/weak层无名单不可考→下限）
         涨停名单优先取 data/limitup_raw/ifind_limitup_*.json（回补+抽查日），12-15起取天梯文件codes字段
  · 池在册数 = 该自然周周五归档快照(yixue-dashboard/data/man_gong_archive/)
      新schema(12-06起): tiers.first + tiers.near_fire（不含drop已出列层）
      老schema(12-04前): strong(含elite) + mid_count + weak_count；alt口径=strong层
      ⚠老schema与新schema层定义不严格对应（12-04快照为粗筛宽松态），输出带schema标记与quality_flag
  · 全市场涨停数 = 天梯目录 ladder_YYYYMMDD.json 的 total_limitups（gross含ST）按自然周求和
      W46~W49=回补文件(iFind口径)；W50部分日(12-07~11)=韭研口径文件值；另输出ifindraw列示raw重查值
  · 全市场只数 = 5400（常量）
  · 周 = ISO自然周（周一至周日）
═══════════════════════════════════════════════════════════════════════════════════
已知局限（只报事实，不做预测）:
  - 全市场"放量大阳"无采集通道 → 市场侧只有涨停口径，倍数为"涨停口径倍数"
  - 归因库S2多为事后补记，event_date≠真实点火日的风险存在（如荣联科技11-29补记实际点火在前）
  - W49在册数(395)为12-04粗筛宽松快照，与W50(271)不可直接相比
"""
import json, os, glob, datetime, statistics

BASE = '/root/.openclaw/workspace/main'
LADDER = os.path.join(BASE, 'memory/满弓/涨停天梯')
RAW = os.path.join(BASE, 'data/limitup_raw')
GUIJI = os.path.join(BASE, 'memory/满弓/归因库.jsonl')
TAIZHANG = os.path.join(BASE, 'memory/满弓/池内启动观察.jsonl')
ARCHIVE = '/root/.openclaw/workspace/yixue-dashboard/data/man_gong_archive'
OUT = '/root/.openclaw/workspace/outputs/富集倍数_周报.json'
MARKET_TOTAL = 5400

# 周定义: ISO自然周 → (周五快照文件名, 周内交易日ladder日期)
WEEKS = {
    'W46': {'range': '11-09~11-15', 'days': ['20261109','20261110','20261111','20261112','20261113'], 'snap': '20261113'},
    'W47': {'range': '11-16~11-22', 'days': ['20261116','20261117','20261118','20261119','20261120'], 'snap': '20261120'},
    'W48': {'range': '11-23~11-29', 'days': ['20261123','20261124','20261125','20261126','20261127'], 'snap': '20261127'},
    'W49': {'range': '11-30~12-06', 'days': ['20261130','20261201','20261202','20261203','20261204'], 'snap': '20261204'},
    'W50': {'range': '12-07~12-13', 'days': ['20261207','20261208','20261209','20261210','20261211'], 'snap': '20261211'},
    'W51': {'range': '12-14~12-20', 'days': ['20261214','20261215','20261216','20261217','20261218'], 'snap': '20261218'},
}

def z6(c):
    return str(c).strip().zfill(6)

def load_ignitions():
    """返回 (events: {(code,date): {...}}, excluded_s2: [...])"""
    events = {}
    # S1 台账
    n1 = 0
    if os.path.exists(TAIZHANG):
        for line in open(TAIZHANG):
            line = line.strip()
            if not line: continue
            r = json.loads(line)
            code, date = z6(r.get('code','')), r.get('date','')
            if not code or not date or not code.isdigit(): continue
            events[(code, date)] = {'code': code, 'name': r.get('name'), 'date': date,
                                    'type': r.get('ignite_type') or '未标注', 'source': 'S1台账'}
            n1 += 1
    # S2 归因库
    n2 = n2x = 0
    for line in open(GUIJI):
        line = line.strip()
        if not line: continue
        r = json.loads(line)
        cat = r.get('category') or ''
        note = r.get('note') or ''
        if cat not in ('点火','点火熄灭') and '点火' not in note: continue
        if '移交火源点火档' in note or cat == '移出缩量区':
            n2x += 1
            continue
        code, date = z6(r.get('code','')), r.get('date','')
        if not code.isdigit() or not date: continue
        if '涨停' in note: t = '涨停'
        elif '大阳' in note: t = '放量大阳'
        else: t = '补记/其他'
        if (code, date) not in events:
            events[(code, date)] = {'code': code, 'name': r.get('name'), 'date': date, 'type': t, 'source': 'S2归因库'}
            n2 += 1
    return events, n1, n2, n2x

def day_limitup_codes(datestr):
    """当日涨停code集合：优先raw（iFind重查），否则天梯文件codes字段"""
    rp = os.path.join(RAW, f'ifind_limitup_{datestr}.json')
    if os.path.exists(rp):
        d = json.load(open(rp))
        if 's' in d:
            return {z6(c) for c, _, _ in d['s']}, 'ifindraw'
        return set(), 'raw_empty'
    lp = os.path.join(LADDER, f'ladder_{datestr}.json')
    if os.path.exists(lp):
        d = json.load(open(lp))
        codes = d.get('codes') or {}
        pool = d.get('pool_in_limitup') or {}
        return {z6(c) for c in list(codes.values()) + list(pool.keys())}, 'ladder'
    return set(), 'none'

def day_roster(datestr):
    p = os.path.join(ARCHIVE, f'man_gong_{datestr}.json')
    if not os.path.exists(p):
        d0 = datetime.datetime.strptime(datestr, '%Y%m%d').date()
        p = None
        for fwd in range(0, 8):
            cand = os.path.join(ARCHIVE, f'man_gong_{(d0+datetime.timedelta(days=fwd)).strftime("%Y%m%d")}.json')
            if os.path.exists(cand): p = cand; break
        if p is None:
            for back in range(1, 8):
                cand = os.path.join(ARCHIVE, f'man_gong_{(d0-datetime.timedelta(days=back)).strftime("%Y%m%d")}.json')
                if os.path.exists(cand): p = cand; break
    if p is None: return set(), None
    d = json.load(open(p))
    if 'tiers' in d:  # 新schema: first+near_fire=在册层(drop已出列不计)
        codes = set()
        for k, v in d['tiers'].items():
            if isinstance(v, list) and k != 'drop':
                codes |= {z6(s['code']) for s in v if isinstance(s, dict) and s.get('code')}
        return codes, os.path.basename(p)
    return {z6(s['code']) for s in d.get('strong', []) if isinstance(s, dict) and s.get('code')}, os.path.basename(p)

def roster_count(snapfile):
    d = json.load(open(os.path.join(ARCHIVE, snapfile)))
    if 'tiers' in d:
        n = sum(len(v) for k, v in d['tiers'].items() if isinstance(v, list) and k != 'drop')
        return n, len(d.get('strong', [])) if isinstance(d.get('strong'), list) else n, 'tiers(first+near)'
    strong = len(d.get('strong', []))
    return strong + (d.get('mid_count') or 0) + (d.get('weak_count') or 0), strong, 'old(strong+mid+weak)'

def market_total(days):
    gross = ifind = None
    ifind_cov = 0
    for ds in days:
        lp = os.path.join(LADDER, f'ladder_{ds}.json')
        if os.path.exists(lp):
            d = json.load(open(lp))
            gross = (gross or 0) + (d.get('total_limitups') or 0)
        rp = os.path.join(RAW, f'ifind_limitup_{ds}.json')
        if os.path.exists(rp):
            d = json.load(open(rp))
            if 's' in d:
                ifind = (ifind or 0) + d['n']
                ifind_cov += 1
    if ifind is not None and ifind_cov < len(days):
        ifind = None  # 覆盖率不足整周→置空,防误导
    return gross, ifind

def iso_week(datestr):
    d = datetime.datetime.strptime(datestr, '%Y-%m-%d').date()
    return d.isocalendar()

def main():
    events, n1, n2, n2x = load_ignitions()
    # S3 天梯∩池
    n3 = 0
    pool_names = {}
    for wk, cfg in WEEKS.items():
        for ds in cfg['days']:
            codes, src = day_limitup_codes(ds)
            roster, rfile = day_roster(ds)
            for c in codes & roster:
                iso = f'{ds[:4]}-{ds[4:6]}-{ds[6:]}'
                if (c, iso) not in events:
                    events[(c, iso)] = {'code': c, 'name': None, 'date': iso, 'type': '涨停', 'source': 'S3天梯∩池'}
                    n3 += 1

    rows = []
    for wk, cfg in WEEKS.items():
        y, m, dd = int(cfg['days'][0][:4]), int(cfg['days'][0][4:6]), int(cfg['days'][0][6:])
        week_start = datetime.date(y, m, dd)
        week_end = week_start + datetime.timedelta(days=6)
        # 池内点火（该ISO周内）
        evs = [e for (c, dt), e in events.items()
               if week_start <= datetime.datetime.strptime(dt, '%Y-%m-%d').date() <= week_end]
        pool_ign = len(evs)
        by_src = {}
        by_type = {}
        for e in evs:
            by_src[e['source']] = by_src.get(e['source'], 0) + 1
            by_type[e['type']] = by_type.get(e['type'], 0) + 1
        # 在册数
        rc, rc_alt, schema = roster_count(f"man_gong_{cfg['snap']}.json")
        # 市场涨停
        gross, ifind = market_total(cfg['days'])
        pool_rate = pool_ign / rc * 100 if rc else None
        mkt_rate = gross / MARKET_TOTAL * 100 if gross else None
        ratio = round(pool_rate / mkt_rate, 2) if (pool_rate and mkt_rate) else None
        rows.append({
            '周别': wk, '日期范围': cfg['range'],
            '池内点火': pool_ign, '点火源分布': by_src, '点火类型分布': by_type,
            '池在册数': rc, '在册数_alt_strong层': rc_alt, 'roster_schema': schema,
            '池内率%': round(pool_rate, 3) if pool_rate else None,
            '市场涨停_gross': gross, '市场涨停_ifindraw': ifind,
            '市场率%': round(mkt_rate, 3) if mkt_rate else None,
            '富集倍数': ratio,
            'quality_flag': 'W49在册数为12-04粗筛宽松快照,与邻周不可比' if wk == 'W49' else (
                'W50市场涨停含韭研源文件值' if wk == 'W50' else ''),
        })
    ratios = [r['富集倍数'] for r in rows if r['富集倍数'] is not None]
    out = {
        'generated_at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'),
        'tool': 'scripts/enrichment_ratio.py',
        'market_total_const': MARKET_TOTAL,
        'weeks': rows,
        'median_ratio': round(statistics.median(ratios), 2) if ratios else None,
        'source_counts': {'S1台账载入': n1, 'S2归因库计入': n2, 'S2状态迁移排除': n2x, 'S3天梯∩池新增': n3, 'union总事件': len(events)},
        'caveats': [
            '市场侧仅涨停口径(全市场放量大阳无采集通道)',
            'S2归因库多为事后补记,事件日期=记录日期,可能与真实点火日错位',
            'S3池内判定=归档快照在册层(老schema=strong,新schema=first+near),池内点火为下限',
            'W46~W49市场涨停=iFind回补口径;W50部分交易日=韭研口径文件值(ifindraw=raw重查整周覆盖值:W50=339;W51raw未覆盖整周置空,12-14单日重查=51 vs 文件71)',
            'W49在册数395为粗筛宽松快照,倍数被低估方向扭曲',
            '基准口径修正:摸底报告(20261219)的"市场率"将周涨停总数除以(5400×5)=27000而池内率未除5,两侧基准不一致,其倍数0.65/5.33不可与本工具周事件口径倍数直接比较;本工具池内率与市场率同为周事件/静态基数口径',
        ],
        'report_baseline_20261219': {'W50': 0.65, 'W51': 5.33, 'note': '摸底报告值,市场率误除5,基准不一致,仅供参考'},
    }
    with open(OUT, 'w') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
