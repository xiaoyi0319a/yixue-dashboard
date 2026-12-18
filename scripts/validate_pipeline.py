#!/usr/bin/env python3
"""预测管线看板数据契约校验器（schema2.0 验收基准）
用法: python3 scripts/validate_pipeline.py <json文件> [--quiet]
exit 0=通过, exit 1=失败（错误报告打印到stdout）
"""
import sys, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA_PATH = os.path.join(ROOT, "data", "schema", "pipeline.schema.json")

def main():
    if len(sys.argv) < 2:
        print("用法: validate_pipeline.py <json文件> [--quiet]")
        sys.exit(2)
    target = sys.argv[1]
    quiet = "--quiet" in sys.argv

    try:
        import jsonschema
        from jsonschema import Draft7Validator
    except ImportError:
        print("❌ 缺少 jsonschema 库：pip3 install jsonschema")
        sys.exit(2)

    schema = json.load(open(SCHEMA_PATH, encoding="utf-8"))
    try:
        data = json.load(open(target, encoding="utf-8"))
    except Exception as e:
        print(f"❌ JSON 解析失败：{e}")
        sys.exit(1)

    v = Draft7Validator(schema)
    errors = sorted(v.iter_errors(data), key=lambda e: list(e.absolute_path))

    if not errors:
        md = data.get("matrix_drop", [])
        fg = (data.get("fusion") or {}).get("final_grade")
        slots = [s.get("grade") for s in data.get("four_slots", []) if isinstance(s, dict)]
        if not quiet:
            print(f"✅ schema 校验通过 ｜ matrix_drop {len(md)}格 ｜ final_grade={fg} ｜ 四时段={'/'.join(str(s) for s in slots)}")
        # ⭐11-26 warn（patch46）：shape实体/振幅档幅度标注检查——不fail仅日志暴露（11-23起生产端文本退化两档）
        shape = data.get("shape") or {}
        for k, label in (("body_grade", "实体档"), ("amplitude_grade", "振幅档")):
            v = shape.get(k)
            if v and "%" not in str(v):
                print(f"  ⚠️ warn: shape.{k}（{label}）缺幅度标注（patch46红线）: {v}")
        # ⭐12-02 warn（patch12/C-031）：actual_curve门控键检查——非null必带date，缺=前端宁缺毋假不画线
        ac = data.get("actual_curve")
        if ac and not ac.get("date"):
            print(f"  ⚠️ warn: actual_curve缺date门控键（前端按date===d.date门控，缺=不画实际线）: note={str(ac.get('note',''))[:40]}")
        # ⭐12-18 fail（12-18实锤）：accel块字段名漂移拦截——生产端把报告内部叫法'pred'/'预测档位'当schema字段直写，
        # 前端渲染forecast||grade双空→'预测:undefined'上板（老师13:25截图实锤）；schema契约accel标准字段=grade+divergence_note，历史档用forecast
        a = data.get("accel")
        if a and not (a.get("grade") or a.get("forecast")):
            print(f"  ❌ fail: accel块缺grade/forecast——实测键={sorted(a.keys())}，渲染端将显示undefined（12-18事故同款）")
            sys.exit(1)
        # ⭐12-18 fail（九字段实锤）：nine_fields.cal_A/cal_B/cal_C断供拦截——11-26起生产端calibration改字符串格式后
        # 九字段三件套漏写，渲染端'cal_A: undefined/cal_B: undefined'上板（老师12-18第二处实锤）
        nf = data.get("nine_fields") or {}
        miss = [k for k in ("cal_A", "cal_B", "cal_C") if nf.get(k) in (None, "")]
        if miss:
            print(f"  ❌ fail: nine_fields缺{miss}——渲染端将显示undefined（12-18九字段事故同款）")
            sys.exit(1)
        sys.exit(0)

    # 错误分组报告
    print(f"❌ schema 校验失败：{len(errors)} 处错误\n")
    for e in errors:
        path = ".".join(str(p) for p in e.absolute_path) or "(根)"
        # 生产端偷懒/漂移的直白提示
        hint = ""
        if "matrix_drop" in path and "is not of type" in e.message:
            hint = " ← 11-05事故同款：matrix_drop 必须是结构化数组，禁止'见报告第N节'式偷懒"
        if "final_grade" in path and "is not of type" in e.message:
            hint = " ← 11-05事故同款：final_grade 必须是表4-A档名字符串（无方向/略偏多...），禁止数字编码"
        print(f"  ✗ {path}: {e.message}{hint}")
    print(f"\n文件：{target}")
    sys.exit(1)

if __name__ == "__main__":
    main()
