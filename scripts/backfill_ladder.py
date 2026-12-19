#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
backfill_ladder.py — 涨停天梯历史回补构建器（A路20261219批次）
可复跑：原始报文(data/limitup_raw/ifind_limitup_*.json) → 现行天梯schema文件(memory/满弓/涨停天梯/ladder_YYYYMMDD.json)

回补窗口: 2026-11-09 ~ 2026-12-04 的20个交易日 (W46~W49)
数据源: iFind智能选股 search_stocks "YYYY年M月D日涨停的股票，包含连续涨停天数"
        —— 与涨停天梯cron V1.0(2ca882cc) Step1/Step2 同源同口径(收盘涨停名单含ST/北交所；连板天数同"连续涨停2天以上"查询口径)
口径差异说明:
  1) 集群归类：cron当日流水线用pool标签+个股行业API逐个归类；回补批次用branch13现标签(12-15版)回贴，池外票归"其他"——历史时点概念归属不可考，属低成本近似
  2) pool_in_limitup：回补文件用当日归档快照strong层判定在池（mid/weak层只有计数无名单，不可考）→ 池内交集为下限
  3) 封板时间/封单额等东财扩展字段未取（iFind查询未含），天梯schema本就不要求
原始报文留存: data/limitup_raw/（含3日CSV全量: 1127/1130/1208）
"""
import json, os, datetime, sys

BASE = '/root/.openclaw/workspace/main'
RAW = os.path.join(BASE, 'data/limitup_raw')
LADDER = os.path.join(BASE, 'memory/满弓/涨停天梯')
ARCHIVE = '/root/.openclaw/workspace/yixue-dashboard/data/man_gong_archive'
BRANCH13 = '/root/.openclaw/workspace/outputs/sancha_full_branch13.json'

BACKFILL_DAYS = [  # 20个交易日 W46~W49
    '20261109','20261110','20261111','20261112','20261113',
    '20261116','20261117','20261118','20261119','20261120',
    '20261123','20261124','20261125','20261126','20261127',
    '20261130','20261201','20261202','20261203','20261204',
]
WEEKDAYS = '一二三四五六日'

def load_raw(datestr):
    p = os.path.join(RAW, f'ifind_limitup_{datestr}.json')
    with open(p) as f:
        d = json.load(f)
    if 's' in d:  # compact
        return [(c, n, s) for c, n, s in d['s']]
    # verbose (仅1109): 解析markdown表
    import re
    rows = []
    for line in d['data']['answer'].splitlines():
        m = re.match(r'\|\s*(\d{6})\.(?:SZ|SH|BJ)\s*\|\s*([^|]+?)\s*\|\s*涨停\s*\|\s*(\d+)\s*\|', line)
        if m:
            rows.append((m.group(1), m.group(2), int(m.group(3))))
    return rows

def is_st(name):
    return name.lstrip('*').startswith('ST')

def day_roster(datestr):
    """当日归档快照strong层code集合；无当日存档则用当周周五存档"""
    p = os.path.join(ARCHIVE, f'man_gong_{datestr}.json')
    if not os.path.exists(p):
        # 无当日存档：同周内向前找（周初用周末/周五快照），再向后找
        d0 = datetime.datetime.strptime(datestr, '%Y%m%d').date()
        found = None
        for fwd in range(0, 8):
            cand = (d0 + datetime.timedelta(days=fwd)).strftime('%Y%m%d')
            if os.path.exists(os.path.join(ARCHIVE, f'man_gong_{cand}.json')):
                found = cand
                break
        if not found:
            for back in range(1, 8):
                cand = (d0 - datetime.timedelta(days=back)).strftime('%Y%m%d')
                if os.path.exists(os.path.join(ARCHIVE, f'man_gong_{cand}.json')):
                    found = cand
                    break
        if not found:
            return set(), None
        p = os.path.join(ARCHIVE, f'man_gong_{found}.json')
    with open(p) as f:
        d = json.load(f)
    codes = set()
    for s in d.get('strong', []) or []:
        if isinstance(s, dict) and s.get('code'):
            codes.add(str(s['code']).zfill(6))
    return codes, os.path.basename(p)

def main():
    with open(BRANCH13) as f:
        tags = json.load(f)['tags']
    tags = {str(k).zfill(6): v for k, v in tags.items()}

    for ds in BACKFILL_DAYS:
        stocks = load_raw(ds)
        d = datetime.datetime.strptime(ds, '%Y%m%d').date()
        iso = d.strftime('%Y-%m-%d')
        total = len(stocks)
        st_list = [n for _, n, _ in stocks if is_st(n)]
        effective = [(c, n, s) for c, n, s in stocks if not is_st(n)]
        lianban = [(c, n, s) for c, n, s in stocks if s >= 2]
        roster, roster_file = day_roster(ds)

        clusters = {}
        pool_tagged = 0
        pool_in = {}
        codes_map = {}
        for c, n, s in stocks:
            codes_map[n] = c
            if is_st(n):
                continue
            in_pool = c in roster
            if in_pool:
                pool_in[c] = n
                pool_tagged += 1
            tag = tags.get(c) if in_pool else None
            key = tag if tag else ('池内未标注' if in_pool else '其他')
            clusters.setdefault(key, []).append(n)
        clusters = {k: {'count': len(v), 'stocks': v} for k, v in
                    sorted(clusters.items(), key=lambda kv: -len(kv[1]))}

        lianban_stocks = [
            {'name': n, 'code': c, 'streak': s,
             'board': (tags.get(c) if c in roster else None) or None}
            for c, n, s in sorted(lianban, key=lambda x: -x[2])
        ]

        out = {
            'date': iso,
            'day_of_week': '周' + WEEKDAYS[d.weekday()],
            'source': f'iFind智能选股历史回补·A路20261219（{d.month}月{d.day}日涨停+连续涨停天数；与cron V1.0同源同口径）',
            'total_limitups': total,
            'st_excluded': st_list,
            'effective_count': len(effective),
            'lianban_count': len(lianban),
            'lianban_stocks': lianban_stocks,
            'classified': {'pool_tagged': pool_tagged, 'manual': len(effective) - pool_tagged},
            'unclassified_concepts_pending': 0,
            'clusters': clusters,
            'pool_in_limitup': pool_in,
            'codes': codes_map,
            'backfilled': True,
            'backfill_batch': 'A路20261219',
            'note': ('历史回补：源=iFind智能选股(search_stocks)单日查询，收盘涨停口径含ST/北交所，连板天数=iFind连续涨停天数字段；'
                     'ST单独剔出；集群=branch13现标签(12-15版)回贴，池外归"其他"，非历史时点概念归属；'
                     f'pool_in_limitup按当日归档快照strong层判定(roster={roster_file})，mid/weak层无名单不可考，池内交集为下限；'
                     '封板时间/封单额未取。原始报文: data/limitup_raw/ifind_limitup_%s.json' % ds),
        }
        fp = os.path.join(LADDER, f'ladder_{ds}.json')
        with open(fp, 'w') as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        print(f'{iso} 总{total} 非ST{len(effective)} 连板{len(lianban)} 池内{pool_tagged} roster={roster_file} -> {fp}')

if __name__ == '__main__':
    main()
