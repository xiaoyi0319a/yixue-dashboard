#!/usr/bin/env python3
"""
集群快照 —— 每周一重扫后执行，从 man_gong.json 提取 clusters 数据存标准化快照。
用法: python3 scripts/snapshot_clusters.py [--date YYYYMMDD]
"""
import json, os, sys, argparse, shutil

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAP_DIR = os.path.join(BASE, 'memory', '满弓', '集群快照')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', help='快照日期 YYYYMMDD，默认取man_gong.json里的date')
    ap.add_argument('--source', default=os.path.join(BASE, 'data', 'man_gong.json'))
    ap.add_argument('--backfill', help='从git历史回填: 传commit hash 或直接传json文件路径')
    args = ap.parse_args()

    os.makedirs(SNAP_DIR, exist_ok=True)

    if args.backfill:
        if os.path.isfile(args.backfill):
            with open(args.backfill) as f:
                d = json.load(f)
        else:
            import subprocess
            r = subprocess.run(['git', 'show', f'{args.backfill}:data/man_gong.json'],
                               capture_output=True, text=True, cwd=BASE)
            if r.returncode != 0:
                print(f'ERROR: git show {args.backfill} failed: {r.stderr}')
                sys.exit(1)
            d = json.loads(r.stdout)
    else:
        with open(args.source) as f:
            d = json.load(f)

    snap_date = args.date or d.get('date', '').replace('-', '')
    if not snap_date:
        print('ERROR: 无法确定快照日期')
        sys.exit(1)

    clusters_raw = d.get('clusters', [])
    if not clusters_raw:
        print('ERROR: man_gong.json 无 clusters 数据')
        sys.exit(1)

    has_sel = 'sel' in clusters_raw[0]
    clusters = []
    for c in clusters_raw:
        entry = {
            'name': c['name'],
            'pool_n': c.get('n', c.get('pool_n', 0)),
        }
        if has_sel:
            entry['sel'] = c.get('sel', 0)
            entry['fire_n'] = c.get('fire_n', 0)
            entry['D'] = c.get('D', False)
        else:
            entry['sel'] = c.get('n', 0)  # 老格式n=名单级
            entry['fire_n'] = 0
            entry['D'] = False
        clusters.append(entry)

    snapshot = {
        'date': snap_date,
        'source': f'git:{args.backfill}' if args.backfill else 'man_gong.json',
        'format': 'v2' if has_sel else 'v1',
        'total_pool': sum(c['pool_n'] for c in clusters),
        'total_sel': sum(c['sel'] for c in clusters),
        'n_clusters': len(clusters),
        'clusters': clusters,
    }

    out = os.path.join(SNAP_DIR, f'clusters_{snap_date}.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=2)

    print(f'✅ 快照已存: {out}')
    print(f'   池级={snapshot["total_pool"]} 名单={snapshot["total_sel"]} 集群={snapshot["n_clusters"]}个')

if __name__ == '__main__':
    main()
