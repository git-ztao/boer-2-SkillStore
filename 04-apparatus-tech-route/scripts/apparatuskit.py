#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apparatuskit.py —— 实验装置图 / 步骤流程图 / 技术路线图工具箱

子命令：
  validate  校验 apparatus_ir.json：部件与接口、连接方向、流向类型、步骤编号与正文顺序、
            并行支路与循环回流、技术路线阶段的依赖关系（必须为 DAG）、图例覆盖、来源可追溯
  render    按阶段带 + 部件拓扑排布，生成分层可编辑 SVG + layout_report.json
  export    SVG -> PNG（按可用转换器链尝试）
  check     检查 SVG 可编辑性与导出件
  all       validate -> render -> export -> check

仅使用 Python 标准库。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

STREAM_TYPES = {
    "material": ("物料", "#0072B2", "solid"),
    "energy": ("能量", "#D55E00", "dashed"),
    "information": ("信息/信号", "#009E73", "dotted"),
    "waste": ("废料/排出", "#666666", "dashed"),
    "control": ("控制", "#CC79A7", "dotted"),
}
LINE_STYLE = {"solid": "", "dashed": ' stroke-dasharray="6,4"', "dotted": ' stroke-dasharray="2,3"'}
MARKER = '<marker id="m-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="context-stroke"/></marker>'
OKABE_ITO = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"]


def load_json(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(o, p):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, indent=2)


def tw(t, px):
    return sum(px * (1.0 if ord(c) > 0x2E80 else 0.55) for c in str(t))


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------- validate
def validate(ir):
    errors, warnings = [], []
    units = ir.get("units") or []
    conns = ir.get("connections") or []
    steps = ir.get("steps") or []
    phases = ir.get("phases") or []
    legend = ir.get("legend") or []

    uids = set()
    ports = {}
    for i, u in enumerate(units):
        uid = u.get("id") or f"units[{i}]"
        if not u.get("id"):
            errors.append(f"units[{i}] 缺少 id")
        if uid in uids:
            errors.append(f"部件 id 重复: {uid}")
        uids.add(uid)
        if not u.get("name"):
            errors.append(f"部件 {uid} 缺少 name")
        if not (u.get("source") or {}).get("locator"):
            errors.append(f"部件 {uid} 缺少 source.locator")
        if u.get("phase") and u["phase"] not in {p.get("id") for p in phases}:
            errors.append(f"部件 {uid} 的 phase={u['phase']} 未在 phases 中声明")
        ports[uid] = {p.get("name") for p in (u.get("ports") or [])}
        if not u.get("params"):
            warnings.append(f"部件 {uid} 未给参数（材料中若有关键参数应写入 params）")

    names = {}
    for u in units:
        names.setdefault(u.get("name"), []).append(u.get("id"))
    for n, ids in names.items():
        if len(ids) > 1:
            warnings.append(f"同名部件 {n} 出现 {len(ids)} 次（{ids}）：同类部件请加编号或限定词区分")

    for i, c in enumerate(conns):
        cid = c.get("id") or f"connections[{i}]"
        if c.get("from") not in uids or c.get("to") not in uids:
            errors.append(f"连接 {cid} 的端点不存在（from={c.get('from')}, to={c.get('to')}）")
        if c.get("from") == c.get("to"):
            errors.append(f"连接 {cid} 自环：from 与 to 相同")
        if c.get("stream") not in STREAM_TYPES:
            errors.append(f"连接 {cid} 的 stream={c.get('stream')} 不在词表 {sorted(STREAM_TYPES)}")
        if not (c.get("source") or {}).get("locator"):
            errors.append(f"连接 {cid} 缺少 source.locator")
        for side, key in (("from", "from_port"), ("to", "to_port")):
            p = c.get(key)
            if p and ports.get(c.get(side)) and p not in ports[c[side]]:
                errors.append(f"连接 {cid} 的 {key}={p} 未在部件 {c[side]} 的 ports 中声明")
        if c.get("reverse_of"):
            warnings.append(f"连接 {cid} 声明了 reverse_of：确认材料中确实是反向流动，而不是画反")

    # 步骤
    nos = []
    for i, s in enumerate(steps):
        sid = s.get("id") or f"steps[{i}]"
        if s.get("no") is None:
            errors.append(f"步骤 {sid} 缺少编号 no")
        else:
            nos.append(s["no"])
        if not s.get("text"):
            errors.append(f"步骤 {sid} 缺少 text")
        if not (s.get("source") or {}).get("locator"):
            errors.append(f"步骤 {sid} 缺少 source.locator")
        if not (s.get("unit_ids") or s.get("phase")):
            warnings.append(f"步骤 {sid} 未关联任何部件或阶段（孤立步骤）")
        for u in (s.get("unit_ids") or []):
            if u not in uids:
                errors.append(f"步骤 {sid} 引用了不存在的部件 {u}")
        if s.get("loop_back_to") is not None:
            if s["loop_back_to"] not in {x.get("no") for x in steps}:
                errors.append(f"步骤 {sid} 的 loop_back_to={s['loop_back_to']} 不存在")
            elif s["loop_back_to"] >= s.get("no", 0):
                errors.append(f"步骤 {sid} 的回流目标必须早于自身编号")
        if s.get("terminal") and s.get("loop_back_to") is not None:
            errors.append(f"步骤 {sid} 同时是终止步骤又是回流步骤")
    if len(nos) != len(set(nos)):
        errors.append("步骤编号重复：主序列必须唯一编号；并行步骤请用 parallel_with 声明")
    # 正文顺序对照
    ordered = sorted([s for s in steps if s.get("text_order") is not None], key=lambda s: s["text_order"])
    seq = [s.get("no") for s in ordered]
    if seq != sorted(seq):
        errors.append(f"步骤编号与正文顺序不一致（按 text_order 排序后编号为 {seq}）：编号必须可与正文逐条对照")

    # 技术路线阶段依赖必须是 DAG
    pid = {p.get("id") for p in phases}
    adj = {}
    for p in phases:
        for d in (p.get("depends_on") or []):
            if d not in pid:
                errors.append(f"阶段 {p.get('id')} 的 depends_on={d} 不存在")
            else:
                adj.setdefault(p.get("id"), []).append(d)
    color, cycles = {}, []

    def dfs(u, stack):
        color[u] = 1
        stack.append(u)
        for v in adj.get(u, []):
            if color.get(v, 0) == 1:
                cycles.append(stack[stack.index(v):] + [v])
            elif color.get(v, 0) == 0:
                dfs(v, stack)
        stack.pop()
        color[u] = 2

    for n in pid:
        if color.get(n, 0) == 0:
            dfs(n, [])
    for c in cycles:
        errors.append(f"技术路线阶段存在循环依赖: {c}（阶段必须构成有向无环图）")
    for p in phases:
        if not p.get("goal"):
            warnings.append(f"阶段 {p.get('id')} 未写 goal（阶段目标）")
        if not (p.get("outputs") or []):
            warnings.append(f"阶段 {p.get('id')} 未写 outputs（阶段产出）")

    # 悬空部件
    linked = set()
    for c in conns:
        linked.update([c.get("from"), c.get("to")])
    for s in steps:
        linked.update(s.get("unit_ids") or [])
    for u in units:
        if u.get("id") not in linked:
            warnings.append(f"部件 {u.get('id')} 没有任何连接或步骤关联（孤立部件）")

    used_streams = {c.get("stream") for c in conns}
    declared = {(l.get("maps_to") or "").replace("stream=", "") for l in legend}
    for s in used_streams - declared:
        warnings.append(f"流向类型 {s} 未在图例中说明")
    for s in declared - used_streams:
        warnings.append(f"图例声明了 {s} 但图中没有该类流向")

    report = {"errors": errors, "warnings": warnings,
              "counts": {"units": len(units), "connections": len(conns), "steps": len(steps),
                         "phases": len(phases), "legend": len(legend), "phase_cycles": len(cycles)}}
    return report, len(errors) == 0


# ---------------------------------------------------------------- render
def layout(ir):
    style = ir.get("style") or {}
    W = float(style.get("width_mm", 180)) * 96 / 25.4
    H = float(style.get("height_mm", 130)) * 96 / 25.4
    fp = float(style.get("font_size_pt", 8)) * 96 / 72
    pad = 20
    phases = ir.get("phases") or []
    units = ir.get("units") or []
    conns = ir.get("connections") or []

    n_phase = max(len(phases), 1)
    band_h = (H - 2 * pad - 60) / n_phase
    bands = {}
    for i, p in enumerate(phases):
        bands[p["id"]] = {"y": pad + 22 + band_h * i, "h": band_h, "label": p.get("name", p["id"]),
                          "goal": p.get("goal", ""), "color": (style.get("palette") or OKABE_ITO)[i % len(OKABE_ITO)]}

    # 部件按连接拓扑秩排 x
    rank = {u["id"]: 0 for u in units}
    for _ in range(len(units)):
        for c in conns:
            a, b = c.get("from"), c.get("to")
            if a in rank and b in rank and rank[b] < rank[a] + 1:
                rank[b] = rank[a] + 1
    for u in units:
        if u.get("rank") is not None:
            rank[u["id"]] = int(u["rank"])

    boxes = {}
    by_phase = {}
    for u in units:
        by_phase.setdefault(u.get("phase"), []).append(u)
    for pid, members in by_phase.items():
        band = bands.get(pid) or {"y": pad + 22, "h": band_h}
        members = sorted(members, key=lambda u: (rank.get(u["id"], 0), u.get("id")))
        step = (W - 2 * pad - 20) / max(len(members), 1)
        for i, u in enumerate(members):
            label = u.get("name", u["id"])
            bw = min(max(tw(label, fp) + 20, 60), step * 0.9)
            bh = max(fp * 2.4, 32)
            cx = pad + 10 + step * (i + 0.5)
            cy = band["y"] + band["h"] * 0.5
            boxes[u["id"]] = {"x": cx - bw / 2, "y": cy - bh / 2, "w": bw, "h": bh, "cx": cx, "cy": cy,
                              "label": label, "phase": pid}
    overflow = [{"id": k, "label": b["label"], "need": round(tw(b["label"], fp), 1), "box": round(b["w"], 1)}
                for k, b in boxes.items() if tw(b["label"], fp) > b["w"] - 8]
    keys = list(boxes)
    overlaps = []
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = boxes[keys[i]], boxes[keys[j]]
            if not (a["x"] + a["w"] <= b["x"] or b["x"] + b["w"] <= a["x"] or
                    a["y"] + a["h"] <= b["y"] or b["y"] + b["h"] <= a["y"]):
                overlaps.append([keys[i], keys[j]])
    return {"W": W, "H": H, "fp": fp, "bands": bands, "boxes": boxes, "rank": rank,
            "overflow": overflow, "overlaps": overlaps}


def render_svg(ir, lay, path):
    W, H, fp = lay["W"], lay["H"], lay["fp"]
    style = ir.get("style") or {}
    lw = float(style.get("line_width_pt", 0.75)) * 96 / 72
    font = style.get("font_family", "Arial, Helvetica, sans-serif")
    boxes, bands = lay["boxes"], lay["bands"]
    parts = [f'<?xml version="1.0" encoding="UTF-8"?>',
             f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.1f}px" height="{H:.1f}px" viewBox="0 0 {W:.1f} {H:.1f}">',
             f'<title>{esc(ir.get("title") or "apparatus/route")}</title>',
             f'<defs>{MARKER}</defs>',
             f'<g id="layer-background"><rect width="{W:.1f}" height="{H:.1f}" fill="white"/></g>',
             '<g id="layer-phases">']
    for pid, b in bands.items():
        parts.append(f'<g id="phase-{esc(pid)}"><rect x="10" y="{b["y"]:.1f}" width="{W-20:.1f}" height="{b["h"]:.1f}" '
                     f'rx="8" fill="{b["color"]}" fill-opacity="0.05" stroke="{b["color"]}" stroke-width="{lw:.2f}" stroke-dasharray="4,3"/>'
                     f'<text x="16" y="{b["y"]+14:.1f}" font-family="{esc(font)}" font-size="{fp*0.9:.1f}" fill="{b["color"]}">'
                     f'{esc(b["label"])}{"：" + esc(b["goal"]) if b["goal"] else ""}</text></g>')
    parts.append('</g>')

    parts.append('<g id="layer-connections">')
    for c in (ir.get("connections") or []):
        a, b = boxes.get(c.get("from")), boxes.get(c.get("to"))
        if not a or not b:
            continue
        label, color, line = STREAM_TYPES.get(c.get("stream"), STREAM_TYPES["material"])
        dash = LINE_STYLE[line]
        both = ' marker-start="url(#m-arrow)"' if c.get("bidirectional") else ""
        parts.append(f'<g id="conn-{esc(c.get("id",""))}" data-stream="{esc(c.get("stream"))}">'
                     f'<line x1="{a["cx"]:.1f}" y1="{a["cy"]:.1f}" x2="{b["cx"]:.1f}" y2="{b["cy"]:.1f}" '
                     f'stroke="{color}" stroke-width="{lw*1.4:.2f}"{dash} marker-end="url(#m-arrow)"{both}/>')
        if c.get("label"):
            mx, my = (a["cx"] + b["cx"]) / 2, (a["cy"] + b["cy"]) / 2
            parts.append(f'<text x="{mx:.1f}" y="{my-4:.1f}" font-family="{esc(font)}" font-size="{fp*0.8:.1f}" '
                         f'text-anchor="middle" fill="{color}">{esc(c["label"])}</text>')
        parts.append('</g>')
    parts.append('</g>')

    parts.append('<g id="layer-units">')
    for u in (ir.get("units") or []):
        b = boxes.get(u["id"])
        if not b:
            continue
        color = bands.get(u.get("phase"), {}).get("color", "#333333")
        parts.append(f'<g id="unit-{esc(u["id"])}" data-kind="{esc(u.get("kind",""))}">'
                     f'<rect x="{b["x"]:.1f}" y="{b["y"]:.1f}" width="{b["w"]:.1f}" height="{b["h"]:.1f}" rx="4" '
                     f'fill="white" stroke="{color}" stroke-width="{lw:.2f}"/>'
                     f'<text x="{b["cx"]:.1f}" y="{b["cy"]+fp*0.35:.1f}" font-family="{esc(font)}" font-size="{fp:.1f}" '
                     f'text-anchor="middle" fill="#111">{esc(b["label"])}</text>')
        if u.get("params"):
            parts.append(f'<text x="{b["cx"]:.1f}" y="{b["y"]+b["h"]+10:.1f}" font-family="{esc(font)}" '
                         f'font-size="{fp*0.7:.1f}" text-anchor="middle" fill="#555">'
                         f'{esc("; ".join(f"{k}={v}" for k, v in list(u["params"].items())[:3]))}</text>')
        parts.append('</g>')
    parts.append('</g>')

    parts.append('<g id="layer-steps">')
    for s in (ir.get("steps") or []):
        target = (s.get("unit_ids") or [None])[0]
        b = boxes.get(target)
        if not b:
            continue
        parts.append(f'<g id="step-{esc(str(s.get("no")))}">'
                     f'<circle cx="{b["x"]-2:.1f}" cy="{b["y"]-2:.1f}" r="9" fill="#111"/>'
                     f'<text x="{b["x"]-2:.1f}" y="{b["y"]+1.5:.1f}" font-family="{esc(font)}" font-size="{fp*0.75:.1f}" '
                     f'text-anchor="middle" fill="white">{esc(str(s.get("no")))}</text>'
                     f'<title>{esc(s.get("text",""))}</title></g>')
    parts.append('</g>')

    parts.append('<g id="layer-legend">')
    ly, lx = H - 34, 24
    for l in (ir.get("legend") or []):
        st = (l.get("maps_to") or "").replace("stream=", "")
        label, color, line = STREAM_TYPES.get(st, STREAM_TYPES["material"])
        parts.append(f'<g id="legend-{esc(l.get("id", st))}">'
                     f'<line x1="{lx:.1f}" y1="{ly:.1f}" x2="{lx+30:.1f}" y2="{ly:.1f}" stroke="{color}" '
                     f'stroke-width="{lw*1.4:.2f}"{LINE_STYLE[line]} marker-end="url(#m-arrow)"/>'
                     f'<text x="{lx+36:.1f}" y="{ly+4:.1f}" font-family="{esc(font)}" font-size="{fp*0.85:.1f}">'
                     f'{esc(l.get("meaning", label))}</text></g>')
        lx += 36 + tw(l.get("meaning", label), fp * 0.85) + 24
    parts.append(f'<text x="24" y="{H-10:.1f}" font-family="{esc(font)}" font-size="{fp*0.75:.1f}" fill="#555">'
                 f'编号圆点 = 步骤序号（与正文逐条对应）；虚线框 = 阶段/单元边界</text>')
    parts.append('</g></svg>')
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))


def export(svg, outdir, dpi):
    os.makedirs(outdir, exist_ok=True)
    png = os.path.join(outdir, os.path.splitext(os.path.basename(svg))[0] + ".png")
    tried = []
    try:
        import cairosvg  # noqa: F401
        p = subprocess.run([sys.executable, "-c",
                            "import cairosvg,sys;cairosvg.svg2png(url=sys.argv[1],write_to=sys.argv[2],dpi=int(sys.argv[3]))",
                            svg, png, str(dpi)], capture_output=True, text=True, timeout=180)
        if p.returncode == 0 and os.path.exists(png):
            return {"status": "ok", "converter": "cairosvg", "png": png, "attempts": [{"converter": "cairosvg", "status": "ok"}]}
        tried.append({"converter": "cairosvg", "status": "failed", "stderr": (p.stderr or "")[:200]})
    except Exception as e:
        tried.append({"converter": "cairosvg", "status": "unavailable", "reason": str(e)[:120]})
    for exe, args in (("inkscape", ["--export-type=png", "--export-dpi={dpi}", "--export-filename={png}", "{svg}"]),
                      ("rsvg-convert", ["-d", "{dpi}", "-p", "{dpi}", "-o", "{png}", "{svg}"])):
        bin_ = shutil.which(exe) or shutil.which(exe + ".exe")
        if not bin_:
            tried.append({"converter": exe, "status": "unavailable", "reason": "not on PATH"})
            continue
        try:
            p = subprocess.run([bin_] + [a.format(dpi=dpi, png=png, svg=svg) for a in args],
                               capture_output=True, text=True, timeout=180)
            if p.returncode == 0 and os.path.exists(png):
                return {"status": "ok", "converter": exe, "png": png, "attempts": tried + [{"converter": exe, "status": "ok"}]}
            tried.append({"converter": exe, "status": "failed", "stderr": (p.stderr or "")[:200]})
        except Exception as e:
            tried.append({"converter": exe, "status": "failed", "reason": str(e)[:150]})
    return {"status": "unavailable", "converter": None, "png": None, "attempts": tried,
            "note": "无 SVG→PNG 转换器；SVG 仍为可编辑交付件"}


def check(svg, png):
    rep = {"svg": {"exists": os.path.exists(svg)}, "png": {"exists": bool(png and os.path.exists(png))}}
    if rep["svg"]["exists"]:
        s = open(svg, "r", encoding="utf-8").read()
        rep["svg"].update({"bytes": os.path.getsize(svg), "text_elements": len(re.findall(r"<text", s)),
                           "named_groups": len(re.findall(r'<g id="', s)),
                           "editable_text": len(re.findall(r"<text", s)) > 0})
    if rep["png"]["exists"]:
        try:
            import struct
            with open(png, "rb") as f:
                head = f.read(33)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                w, h = struct.unpack(">II", head[16:24])
                rep["png"].update({"width_px": w, "height_px": h, "bytes": os.path.getsize(png)})
        except Exception as e:
            rep["png"]["parse_error"] = str(e)[:100]
    return rep


def main():
    ap = argparse.ArgumentParser(description="apparatuskit: 装置图/流程图/技术路线图 校验/渲染/导出/检查")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "render", "export", "check", "all"):
        p = sub.add_parser(name)
        p.add_argument("--ir", required=True)
        p.add_argument("--outdir", default="output")
        p.add_argument("--dpi", type=int, default=600)
    a = ap.parse_args()
    ir = load_json(a.ir)
    outdir = a.outdir
    svg = os.path.join(outdir, "apparatus.svg")
    png = os.path.join(outdir, "apparatus.png")

    if a.cmd in ("validate", "all"):
        rep, ok = validate(ir)
        save_json(rep, os.path.join(outdir, "validation_report.json"))
        print(json.dumps({"stage": "validate", "ok": ok, "errors": len(rep["errors"]),
                          "warnings": len(rep["warnings"])}, ensure_ascii=False))
        if not ok:
            print(json.dumps(rep["errors"], ensure_ascii=False, indent=1))
            sys.exit(2)
    if a.cmd in ("render", "all"):
        lay = layout(ir)
        render_svg(ir, lay, svg)
        save_json({"phases": lay["bands"], "boxes": lay["boxes"], "rank": lay["rank"],
                   "overflow": lay["overflow"], "overlaps": lay["overlaps"]},
                  os.path.join(outdir, "layout_report.json"))
        print(json.dumps({"stage": "render", "svg": svg, "overflow": len(lay["overflow"]),
                          "overlaps": len(lay["overlaps"])}, ensure_ascii=False))
    if a.cmd in ("export", "all"):
        r = export(svg, outdir, a.dpi)
        save_json(r, os.path.join(outdir, "export_report.json"))
        print(json.dumps({"stage": "export", "status": r["status"], "converter": r["converter"]}, ensure_ascii=False))
    if a.cmd in ("check", "all"):
        c = check(svg, png)
        save_json(c, os.path.join(outdir, "check_report.json"))
        print(json.dumps({"stage": "check", "editable_text": c["svg"].get("editable_text"),
                          "png": c["png"].get("exists")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
