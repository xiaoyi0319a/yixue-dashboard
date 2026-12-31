#!/usr/bin/env python3
"""个股诊断收尾自动验证器（挂 Step 7.5——清单自动验证，禁止人工勾选）
用法: python3 scripts/verify_diagnose.py <code> <YYYY-MM-DD>
exit 0=全过可push, exit 1=拦截（错误清单=修复指引）
设计原则：今天两次事故（漏push/view_state漏同步）的结构性防线——所有检查自动断言，不靠记忆。
"""
import sys, json, os, re, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
GRADES = ["偏多", "偏强", "中性偏强", "无方向", "中性偏弱", "偏弱", "偏空"]


def err_list():
    return []


def check_files(code, date, errs):
    a = f"{DATA}/diagnose_{code}.json"
    b = f"{DATA}/diagnose_{code}_{date.replace('-', '')}.json"
    if not os.path.exists(a):
        errs.append(f"缺文件 {a}")
        return None
    if not os.path.exists(b):
        errs.append(f"缺日期存档 {b}")
    da = json.load(open(a, encoding="utf-8"))
    if os.path.exists(b):
        db = json.load(open(b, encoding="utf-8"))
        if da != db:
            errs.append("diagnose_{code}.json 与日期存档内容不一致（双写撕裂）")
    return da


def check_dates(d, date, errs):
    if d.get("date") != date:
        errs.append(f"顶层date={d.get('date')} ≠ 入参{date}")
    meta = d.get("diagnose_meta", {})
    if str(meta.get("snapshot_time", ""))[:10] != date:
        errs.append(f"diagnose_meta.snapshot_time={meta.get('snapshot_time')} 非当日")
    hist = d.get("history", [])
    if hist and hist[-1].get("date") != date:
        errs.append(f"history末行date={hist[-1].get('date')} ≠ 当日（未追加今天）")
    tl = d.get("timeline", [])
    if tl and tl[-1].get("date") != date:
        errs.append(f"timeline末行date={tl[-1].get('date')} ≠ 当日")


def check_gate(d, errs):
    if not d.get("matrix_L1", {}).get("gene", {}).get("pattern"):
        errs.append("门禁①基因pattern空")
    cur = d.get("matrix_grid", {}).get("current", {})
    z, g = cur.get("z"), cur.get("g")
    if not (isinstance(z, int) and 0 <= z <= 4):
        errs.append(f"门禁②matrix_grid.z非法:{z}")
    if not (isinstance(g, int) and 0 <= g <= 6):
        errs.append(f"门禁②matrix_grid.g非法:{g}")
    direction = d.get("fusion", {}).get("direction")
    if direction not in GRADES:
        errs.append(f"门禁③direction非7档:{direction}")
    rep = d.get("matrix_L1", {}).get("report")
    if not rep:
        errs.append("门禁④report=null")
    elif "现场版" in str(rep.get("date", "")) and rep.get("weight_ranking"):
        errs.append("门禁④report为现场版且三字段非null（7.0b硬凑拦截）")
    elif "现场版" in str(rep.get("date", "")) and "例外通道" not in str(
            d.get("matrix_L1", {}).get("report_update", {}).get("trigger", "")) and "V4.7" not in str(
            d.get("matrix_L1", {}).get("report_update", {}).get("trigger", "")):
        # ⭐豁免补丁（12-30补·对齐12-15轻量先行架构）：trigger含"V4.7"=子代理异步补跑中=架构默认两阶段，放行现场版上板（回填后date换真值）
        errs.append("门禁④report为现场版（⭐12-21老师质询后补:7.0默认路径=当次V4.7全量,现场版仅例外通道两条件"
                    "[老师明说简版/连诊≥3只],且须在report_update.trigger显式标注'例外通道'——12-21实锤两首诊"
                    "现场版被提前push上板=此断言缺失之洞）")
    # ⭐门禁⑤时间因果链（patch19·12-21拍板——verdict卡内③.5位,≥2行带日期）
    tc = d.get("verdict", {}).get("time_chain")
    if not (isinstance(tc, list) and len(tc) >= 2 and all(isinstance(x, str) and len(x) > 10 for x in tc)):
        errs.append("门禁⑤verdict.time_chain缺失或过短（patch19:时间因果链≥2行带日期——已兑现环/当前环/下一环）")



# ⭐Step7.4 Schema契约断言（2026-12-04老师"为什么视而不见"——物理防呆：键名错=exit非0）
SCHEMA_CONTRACT = {
    # (路径, 键, 类型) —— 对照workflow/个股诊断工作流.md Step7.4内嵌模板
    'matrix_L2': ['active_risks', 'vetoes', 'extreme_day'],
    'matrix_L1.report_update': ['type', 'trigger', 'prev_date', 'changed_fields'],
}
CONTRACT_BANS = {
    # 禁用的自创键名（历史事故：我曾用这些替代模板键）
    'matrix_L2': ['veto_points'],
    'matrix_L1.gene': ['reasons'],
    'daily_chain': [],  # 节点名检查走下方固定6节点
}
DAILY_CHAIN_FIXED = ['MACD底座', '柱体油门', '奇门修正', '合成定级', '三源目标价', '对账回填']


def check_schema_contract(d, errs):
    """Step7.4模板契约断言——防'凭印象写JSON'事故（12-04立）"""
    for path, keys in SCHEMA_CONTRACT.items():
        obj = d
        for seg in path.split('.'):
            obj = (obj or {}).get(seg, {})
        if not isinstance(obj, dict):
            errs.append(f'⭐Schema契约:{path}非对象')
            continue
        for k in keys:
            if k not in obj:
                errs.append(f'⭐Schema契约:{path}缺模板键[{k}]')
    for path, banned in CONTRACT_BANS.items():
        obj = d
        for seg in path.split('.'):
            obj = (obj or {}).get(seg, {}) if isinstance(obj, dict) else {}
        if isinstance(obj, dict):
            for b in banned:
                if b in obj:
                    errs.append(f'⭐Schema契约:{path}含禁用自创键[{b}]——按Step7.4模板改名')
    chain = d.get('daily_chain') or []
    if len(chain) != 6:
        errs.append(f'⭐Schema契约:daily_chain非6节点({len(chain)})')
    else:
        for node, expect in zip(chain, DAILY_CHAIN_FIXED):
            if expect not in (node.get('name') or ''):
                errs.append(f'⭐Schema契约:daily_chain节点应为[{expect}]实=[{node.get("name")}]——模板固定6节点,禁混入L1/L2内容')
                break
    v = d.get('verification')
    if d.get('history') and len(d.get('history', [])) <= 1 and v is not None:
        errs.append('⭐Schema契约:首诊verification应为null（模板:首诊null）')


def check_schema(d, errs):
    L0 = d.get("matrix_L0", {})
    for k in ("v0", "a_macd"):
        if not isinstance(L0.get(k), dict):
            errs.append(f"schema:matrix_L0.{k}非对象封装")
    if not isinstance(L0.get("cell"), dict):
        errs.append("schema:matrix_L0.cell非对象")
    fu = d.get("fusion", {})
    if not fu.get("confidence"):
        errs.append("schema:fusion.confidence空")
    if not fu.get("form"):
        errs.append("schema:fusion.form空")
    vg = d.get("view_gene", {})
    if not isinstance(vg.get("patterns"), list) or not vg.get("patterns"):
        errs.append("schema:view_gene.patterns空")
    else:
        tot = sum(p.get("total_vars", 0) for p in vg["patterns"])
        if vg.get("total_vars") != tot:
            errs.append(f"schema:view_gene.total_vars({vg.get('total_vars')})≠各模式之和({tot})")
    # 12-28渲染契约防线(stock.html renderMatrix/renderTimeline崩溃源——天邑点不开实锤):
    tl2=d.get('timeline') or []
    for i2,nd in enumerate(tl2):
        if not isinstance(nd.get('dims'),dict):
            errs.append(f'渲染契约:timeline[{i2}]缺dims四键——前端时间线渲染崩(12-28天邑实锤)')
    mg=d.get('matrix_grid') or {}
    if not isinstance(mg.get('zones'),list) or len(mg.get('zones') or [])<5:
        errs.append('渲染契约:matrix_grid.zones非5档数组——renderMatrix forEach崩(12-28实锤)')
        gn=(d.get('matrix_L1') or {}).get('gene') or {}
        for k3 in ('zones','grades','current'):
            if not gn.get(k3):
                errs.append('渲染契约:matrix_L1.gene缺'+k3+'——renderMatrix 594行g.'+k3+'.forEach崩(12-28天邑点不开真凶)')
    vs = d.get("view_state", {})
    for k in ("zones", "judgment", "transitions"):
        if not isinstance(vs.get(k), list):
            errs.append(f"schema:view_state.{k}非数组")
    if not (isinstance(vs.get("current_idx"), int) and 0 <= vs["current_idx"] <= 4):
        errs.append(f"schema:view_state.current_idx非法:{vs.get('current_idx')}")
    dc = d.get("daily_chain", [])
    if not isinstance(dc, list) or len(dc) != 6:
        errs.append(f"schema:daily_chain非6节点({len(dc) if isinstance(dc,list) else type(dc)})")
    for i, h in enumerate(d.get("history", [])):
        for k in ("v0", "a_macd", "q_bias", "pred", "hit", "cell"):
            if k not in h:
                errs.append(f"schema:history[{i}]缺{k}")
    pr = d.get("prev_diagnose")
    if pr is not None and not isinstance(pr.get("prev_z"), int):
        errs.append("schema:prev_diagnose缺prev_z数值")
    # ⭐12-18复诊diff对象断言（12-18实锤：对比上次诊断条只有标题没有内容——前端renderCompare读p.zone/gene/grade/target_price/timing的{prev,current,changed},prev_diagnose只留date/direction/note时渲染空条=对比栏形同虚设）
    if pr is not None and isinstance(pr.get("prev_z"), int):
        for k in ("zone", "gene", "grade", "target_price", "timing"):
            o = pr.get(k)
            if not isinstance(o, dict) or "prev" not in o or "current" not in o:
                errs.append(f"schema:prev_diagnose.{k}缺diff对象(prev/current)——对比上次诊断条将无内容渲染")
    vd = d.get("verdict", {})
    if not vd.get("summary"):
        errs.append("schema:verdict.summary空")
    else:
        dim = vd.get("dims_oneliner", {})
        for k in ("gene", "state", "report", "forecast"):
            if not dim.get(k):
                errs.append(f"schema:verdict.dims_oneliner缺{k}")
    # ⭐12-17看板渲染契约完整性（老师拍板：回填/诊断收尾必检——黄框'--'事故防线
    # 事故=688315再诊verdict重建dict时漏key_risk/tracking+tp.confidence,前端verdict-risk-track与重叠区置信度双双渲染'--'）
    if not vd.get("key_risk"):
        errs.append("schema:verdict.key_risk空（前端⚠️风险轨渲染'--'，看板渲染契约）")
    if not vd.get("tracking"):
        errs.append("schema:verdict.tracking空（前端📌跟踪轨渲染'--'，看板渲染契约）")
    tp = d.get("pricing", {}).get("target_price", {})
    if tp and tp.get("sources") and not tp.get("confidence"):
        errs.append("schema:pricing.target_price.confidence空（前端重叠区'置信度：--'，看板渲染契约）")


def check_consistency(d, errs):
    """⭐状态一致性（11-05 view_state漏同步事故防线）——同一状态多字段必须相等"""
    z_grid = d["matrix_grid"]["current"]["z"]
    g_grid = d["matrix_grid"]["current"]["g"]
    vs = d.get("view_state", {})
    if isinstance(vs.get("current_idx"), int) and vs["current_idx"] != z_grid:
        errs.append(
            f"⭐一致性:view_state.current_idx({vs['current_idx']}) ≠ matrix_grid.z({z_grid})"
            " ——区间蓝框与矩阵坐标撕裂（18:47事故同款）"
        )
    direction = d.get("fusion", {}).get("direction")
    if direction and isinstance(g_grid, int) and g_grid < len(GRADES):
        expect = GRADES[g_grid]
        if direction != expect:
            errs.append(f"⭐一致性:fusion.direction({direction}) ≠ grades[g]({expect})")
    # zones[current_idx] 的 name 应与 matrix_grid.current.label 的区间名对应（宽松校验：横盘整理↔横盘整理区）
    label = d["matrix_grid"]["current"].get("label", "")
    zones = vs.get("zones", [])
    if zones and isinstance(vs.get("current_idx"), int) and vs["current_idx"] < len(zones):
        zone_name = zones[vs["current_idx"]].get("name", "")
        core = zone_name.replace("区", "")
        if core and core not in label:
            errs.append(f"⭐一致性:matrix_grid.label({label})不含当前区名({zone_name})")


def check_judgment_fresh(d, code, date, errs):
    """judgment 不允许残留任何历史快照价（18:47 view_state旧值事故防线——锚点=全历史快照价集合）"""
    import re
    hist_prices = set()
    for fn in os.listdir(DATA):
        m = re.match(rf"diagnose_{re.escape(code)}_(\d{{8}})\.json", fn)
        if m and m.group(1) != date.replace("-", ""):
            try:
                p2 = json.load(open(os.path.join(DATA, fn), encoding="utf-8"))
                sp = p2.get("diagnose_meta", {}).get("snapshot_price")
                if sp is not None:
                    hist_prices.add(str(sp))
            except Exception:
                pass
    if not hist_prices:
        return
    meta = d.get("diagnose_meta", {})
    new_price = str(meta.get("snapshot_price"))
    for j in d.get("view_state", {}).get("judgment", []):
        v = str(j.get("value", ""))
        hits = [hp for hp in hist_prices if hp in v and new_price not in v]
        if hits:
            errs.append(
                f"⭐新鲜度:judgment[{j.get('dim')}]含历史快照价{hits}——疑似旧数据残留"
            )


def check_index_sync(code, errs):
    """⭐索引同步断言（11-23 300541页面缺失事故防线）——diagnoses_index.json必须含该code"""
    idx_file = os.path.join(DATA, "diagnoses_index.json")
    if not os.path.exists(idx_file):
        errs.append("⭐索引:diagnoses_index.json不存在")
        return
    try:
        idx = json.load(open(idx_file))
        codes = [s.get("code") for s in idx.get("stocks", [])]
        if code not in codes:
            errs.append(
                f"⭐索引:diagnoses_index.json不含{code}——档案列表不显示该票"
                "（11-23事故：诊断JSON合格但索引未写，页面静默缺失）"
            )
        else:
            # ⭐12-21日期格式断言（老师"最新诊断难找"事故：ISO/YYYYMMDD混排致last_date排序乱）
            row = next(s for s in idx.get("stocks", []) if s.get("code") == code)
            if not re.match(r"^\d{8}$", str(row.get("last_date", ""))):
                errs.append(
                    f"⭐索引:last_date格式非法({row.get('last_date')})——须YYYYMMDD"
                    "（12-21实锤：ISO格式'2026-12-21'与历史'20261218'混排,字符串排序把新诊断压底）"
                )
    except Exception as e:
        errs.append(f"⭐索引:diagnoses_index.json解析失败:{e}")


def check_git(code, errs):
    r = subprocess.run(
        ["git", "-C", ROOT, "log", "origin/gh-pages..gh-pages", "--oneline",
         "--", f"data/diagnose_{code}"],
        capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip():
        n = len(r.stdout.strip().splitlines())
        errs.append(f"⭐git:{code}诊断数据有{n}个commit未push——线上还是旧数据（18:37事故同款）")


def main():
    if len(sys.argv) < 3:
        print("用法: verify_diagnose.py <code> <YYYY-MM-DD>")
        sys.exit(2)
    code, date = sys.argv[1], sys.argv[2]
    # 12-31修复:入参格式归一化——step_check断点7按YYYYMMDD无横线调本脚本,原样比对致4项日期拦截=断点7永远失败(格式互斥);
    # 此处统一转YYYY-MM-DD,两种入参均可(任务书/工作流两种写法并存)
    if len(date) == 8 and date.isdigit():
        date = f"{date[:4]}-{date[4:6]}-{date[6:]}"
    errs = []
    d = check_files(code, date, errs)
    if d:
        check_dates(d, date, errs)
        check_gate(d, errs)
        check_schema(d, errs)
        check_schema_contract(d, errs)
        check_consistency(d, errs)
        check_index_sync(code, errs)
        check_judgment_fresh(d, code, date, errs)
    check_git(code, errs)
    if errs:
        print(f"❌ verify_diagnose 拦截 {len(errs)} 项：")
        for e in errs:
            print(f"  ✗ {e}")
        print("\n全部修复后重跑本脚本，exit 0 才可 push。")
        sys.exit(1)
    print(f"✅ verify_diagnose 全过（{code} {date}）——可 push")
    sys.exit(0)


if __name__ == "__main__":
    main()
