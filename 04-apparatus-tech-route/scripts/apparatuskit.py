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
import io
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


def _load_asset(name, default=None):
    """读取 ../assets/<name>；缺失或损坏时回退默认值，保证脚本可独立运行。"""
    try:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", name)
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {} if default is None else default


ASSET = _load_asset("palette.json")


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
    W = float(style.get("width_mm") or (ASSET.get("canvas_mm") or {}).get("width") or 180) * 96 / 25.4
    H = float(style.get("height_mm") or (ASSET.get("canvas_mm") or {}).get("height") or 130) * 96 / 25.4
    fp = float(style.get("font_size_pt") or ASSET.get("font_size_pt") or 8) * 96 / 72
    pad = 20
    phases = ir.get("phases") or []
    units = ir.get("units") or []
    conns = ir.get("connections") or []

    n_phase = max(len(phases), 1)
    band_h = (H - 2 * pad - 60) / n_phase
    bands = {}
    for i, p in enumerate(phases):
        bands[p["id"]] = {"y": pad + 22 + band_h * i, "h": band_h, "label": p.get("name", p["id"]),
                          "goal": p.get("goal", ""), "color": (style.get("palette") or ASSET.get("categorical") or OKABE_ITO)[i % len(OKABE_ITO)]}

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
    lw = float(style.get("line_width_pt") or ASSET.get("line_width_pt") or 0.75) * 96 / 72
    font = style.get("font_family") or ASSET.get("font_family") or "Arial, Helvetica, sans-serif"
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


# ---------------------------------------------------------------- export
_EXTRA_PATHS = {
    "msedge": [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
               r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"],
    "chrome": [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
               r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
               os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
               "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"],
    "google-chrome": ["/usr/bin/google-chrome", "/usr/local/bin/google-chrome"],
    "chromium": ["/usr/bin/chromium", "/usr/bin/chromium-browser", "/snap/bin/chromium"],
    "soffice": [r"C:\Program Files\LibreOffice\program\soffice.exe",
                r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
                "/usr/bin/soffice", "/usr/local/bin/soffice"],
    "libreoffice": ["/usr/bin/libreoffice", "/usr/local/bin/libreoffice"],
    "inkscape": [r"C:\Program Files\Inkscape\bin\inkscape.exe",
                 r"C:\Program Files\Inkscape\inkscape.exe",
                 "/usr/bin/inkscape", "/usr/local/bin/inkscape"],
    "rsvg-convert": ["/usr/bin/rsvg-convert", "/usr/local/bin/rsvg-convert"],
}


def _which(*names):
    """按 PATH 查找，找不到时回退到常见安装路径。"""
    for n in names:
        p = shutil.which(n) or shutil.which(n + ".exe")
        if p:
            return p
        for cand in _EXTRA_PATHS.get(n, []):
            if cand and os.path.exists(cand):
                return cand
    return None


def _has_cairosvg():
    try:
        import cairosvg  # noqa: F401
        return True
    except Exception:
        return False


def _svg_size(svg):
    """从 SVG 根元素读取像素尺寸；读不到时回退 1600x1200。"""
    try:
        s = io.open(svg, "r", encoding="utf-8").read(4000)
        w = re.search(r'<svg[^>]*\swidth="([0-9.]+)', s)
        h = re.search(r'<svg[^>]*\sheight="([0-9.]+)', s)
        if w and h:
            return max(200, int(float(w.group(1)))), max(200, int(float(h.group(1))))
        vb = re.search(r'viewBox="\s*[-0-9.]+[ ,]+[-0-9.]+[ ,]+([0-9.]+)[ ,]+([0-9.]+)', s)
        if vb:
            return max(200, int(float(vb.group(1)))), max(200, int(float(vb.group(2))))
    except Exception:
        pass
    return 1600, 1200


def _scale(dpi):
    """把目标 DPI 换算成浏览器设备缩放倍数（96dpi 为 1.0），限制在 1~4。"""
    try:
        return max(1.0, min(4.0, float(dpi) / 96.0))
    except Exception:
        return 1.0


def _run(cmd, expect, tried, name, timeout=240):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if p.returncode == 0 and os.path.exists(expect) and os.path.getsize(expect) > 0:
            tried.append({"converter": name, "status": "ok"})
            return True
        tried.append({"converter": name, "status": "failed", "stderr": (p.stderr or "")[:300]})
    except Exception as e:
        tried.append({"converter": name, "status": "failed", "reason": str(e)[:200]})
    return False


def export(svg, outdir, dpi=600):
    """SVG -> PNG + PDF（真实渲染预览）。

    转换器链：cairosvg -> inkscape -> rsvg-convert -> soffice -> 无头浏览器。
    任一格式缺失都如实记录，不伪造产物。
    """
    os.makedirs(outdir, exist_ok=True)
    base = os.path.splitext(os.path.basename(svg))[0]
    png = os.path.join(outdir, base + ".png")
    pdf = os.path.join(outdir, base + ".pdf")
    for f in (png, pdf):
        if os.path.exists(f):
            os.remove(f)
    attempts = {"png": [], "pdf": []}
    rep = {"status": "unavailable", "dpi": dpi, "png": None, "pdf": None,
           "png_converter": None, "pdf_converter": None, "attempts": attempts}
    uri = "file:///" + os.path.abspath(svg).replace("\\", "/")
    browser = _which("google-chrome", "chromium", "chromium-browser", "chrome", "msedge")

    # ---- PNG
    t = attempts["png"]
    if _has_cairosvg():
        if _run([sys.executable, "-c",
                 "import cairosvg,sys;cairosvg.svg2png(url=sys.argv[1],write_to=sys.argv[2],dpi=int(sys.argv[3]))",
                 svg, png, str(dpi)], png, t, "cairosvg"):
            rep["png"], rep["png_converter"] = png, "cairosvg"
    else:
        t.append({"converter": "cairosvg", "status": "unavailable", "reason": "module not importable"})
    if not rep["png"]:
        exe = _which("inkscape")
        if not exe:
            t.append({"converter": "inkscape", "status": "unavailable", "reason": "not on PATH"})
        elif _run([exe, svg, "--export-type=png", "--export-dpi=%d" % dpi,
                   "--export-filename=" + png], png, t, "inkscape"):
            rep["png"], rep["png_converter"] = png, "inkscape"
    if not rep["png"]:
        exe = _which("rsvg-convert")
        if not exe:
            t.append({"converter": "rsvg-convert", "status": "unavailable", "reason": "not on PATH"})
        elif _run([exe, "-d", str(dpi), "-p", str(dpi), svg, "-o", png], png, t, "rsvg-convert"):
            rep["png"], rep["png_converter"] = png, "rsvg-convert"
    if not rep["png"]:
        exe = _which("soffice", "libreoffice")
        if not exe:
            t.append({"converter": "soffice", "status": "unavailable", "reason": "not on PATH"})
        elif _run([exe, "--headless", "--convert-to", "png", svg, "--outdir", outdir], png, t, "soffice"):
            rep["png"], rep["png_converter"] = png, "soffice"
    if not rep["png"]:
        if not browser:
            t.append({"converter": "headless-browser", "status": "unavailable", "reason": "not on PATH"})
        elif _run([browser, "--headless", "--disable-gpu", "--hide-scrollbars",
                   "--force-device-scale-factor=%.2f" % _scale(dpi),
                   "--window-size=%d,%d" % _svg_size(svg),
                   "--screenshot=" + png, uri], png, t, "headless-browser"):
            rep["png"], rep["png_converter"] = png, "headless-browser"

    # ---- PDF
    t = attempts["pdf"]
    if _has_cairosvg():
        if _run([sys.executable, "-c",
                 "import cairosvg,sys;cairosvg.svg2pdf(url=sys.argv[1],write_to=sys.argv[2])",
                 svg, pdf], pdf, t, "cairosvg"):
            rep["pdf"], rep["pdf_converter"] = pdf, "cairosvg"
    else:
        t.append({"converter": "cairosvg", "status": "unavailable", "reason": "module not importable"})
    if not rep["pdf"]:
        exe = _which("inkscape")
        if not exe:
            t.append({"converter": "inkscape", "status": "unavailable", "reason": "not on PATH"})
        elif _run([exe, svg, "--export-type=pdf", "--export-filename=" + pdf], pdf, t, "inkscape"):
            rep["pdf"], rep["pdf_converter"] = pdf, "inkscape"
    if not rep["pdf"]:
        exe = _which("rsvg-convert")
        if not exe:
            t.append({"converter": "rsvg-convert", "status": "unavailable", "reason": "not on PATH"})
        elif _run([exe, "-f", "pdf", svg, "-o", pdf], pdf, t, "rsvg-convert"):
            rep["pdf"], rep["pdf_converter"] = pdf, "rsvg-convert"
    if not rep["pdf"]:
        exe = _which("soffice", "libreoffice")
        if not exe:
            t.append({"converter": "soffice", "status": "unavailable", "reason": "not on PATH"})
        elif _run([exe, "--headless", "--convert-to", "pdf", svg, "--outdir", outdir], pdf, t, "soffice"):
            rep["pdf"], rep["pdf_converter"] = pdf, "soffice"
    if not rep["pdf"]:
        if not browser:
            t.append({"converter": "headless-browser", "status": "unavailable", "reason": "not on PATH"})
        elif _run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                   "--print-to-pdf=" + pdf, uri], pdf, t, "headless-browser"):
            rep["pdf"], rep["pdf_converter"] = pdf, "headless-browser"

    if rep["png"] and rep["pdf"]:
        rep["status"] = "ok"
    elif rep["png"] or rep["pdf"]:
        rep["status"] = "partial"
        rep["note"] = "仅导出部分格式；缺失项需在 result.json 中如实说明"
    else:
        rep["note"] = ("未找到可用 SVG 转换器（cairosvg / inkscape / rsvg-convert / soffice / 无头浏览器均不可用）；"
                       "SVG 源文件仍为可编辑交付件，PNG/PDF 预览缺失需在 result.json 中如实说明")
    return rep


def check(svg, png, pdf=None):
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
    rep["pdf"] = {"exists": bool(pdf and os.path.exists(pdf))}
    if rep["pdf"]["exists"]:
        try:
            with open(pdf, "rb") as f:
                head = f.read(5)
            rep["pdf"].update({"bytes": os.path.getsize(pdf), "is_pdf": head[:4] == b"%PDF"})
        except Exception as e:
            rep["pdf"]["parse_error"] = str(e)[:100]
    return rep
# ---------------------------------------------------------------- edit
def _esc(t):
    return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _locate(svg, el_id):
    """按 id 定位元素，返回起止位置、开标签与内部内容；找不到返回 None。"""
    if not el_id:
        return None
    m = re.search(r'<([A-Za-z][\w:-]*)\b[^>]*\bid="%s"' % re.escape(el_id), svg)
    if not m:
        return None
    tag = m.group(1)
    open_end = svg.index(">", m.start())
    open_tag = svg[m.start():open_end + 1]
    if open_tag.endswith("/>"):
        return {"start": m.start(), "end": open_end + 1, "tag": tag,
                "open_tag": open_tag, "inner": None}
    close = svg.index("</%s>" % tag, open_end)
    return {"start": m.start(), "end": close + len(tag) + 3, "tag": tag,
            "open_tag": open_tag, "inner": svg[open_end + 1:close]}


def edit_svg(src, ops, out_svg):
    """在既有 SVG 上做局部改写，其余内容逐字节保留（源保留式编辑）。

    支持 op：set_text / set_attr / delete / replace_text / append
    """
    svg = io.open(src, "r", encoding="utf-8").read()
    log, skipped = [], []
    for op in (ops or []):
        kind = op.get("op")
        try:
            if kind == "set_text":
                loc = _locate(svg, op.get("id"))
                if loc is None or loc["inner"] is None:
                    skipped.append({"op": kind, "id": op.get("id"), "reason": "未找到可改写的元素"})
                    continue
                inner = loc["inner"]
                texts = list(re.finditer(r'(<text\b[^>]*>)(.*?)(</text>)', inner, re.S))
                ti = int(op.get("text_index", 0))
                if texts:
                    tm = texts[ti] if 0 <= ti < len(texts) else texts[0]
                    before = tm.group(2)
                    new_inner = inner[:tm.start(2)] + _esc(op.get("text", "")) + inner[tm.end(2):]
                    new = _esc(op.get("text", ""))
                else:
                    before = inner
                    new = _esc(op.get("text", ""))
                    new_inner = new
                svg = (svg[:loc["start"]] + loc["open_tag"] + new_inner
                       + "</%s>" % loc["tag"] + svg[loc["end"]:])
                log.append({"op": kind, "id": op.get("id"), "before": before, "after": new,
                            "text_index": ti, "status": "ok"})
            elif kind == "set_attr":
                loc = _locate(svg, op.get("id"))
                if loc is None:
                    skipped.append({"op": kind, "id": op.get("id"), "reason": "未找到元素"})
                    continue
                ot = loc["open_tag"]
                attr, val = op.get("attr"), _esc(op.get("value", ""))
                pat = r'\b%s="[^"]*"' % re.escape(attr)
                if re.search(pat, ot):
                    new_ot = re.sub(pat, '%s="%s"' % (attr, val), ot, count=1)
                elif ot.endswith("/>"):
                    new_ot = ot[:-2] + ' %s="%s"/>' % (attr, val)
                else:
                    new_ot = ot[:-1] + ' %s="%s">' % (attr, val)
                svg = svg[:loc["start"]] + new_ot + svg[loc["start"] + len(ot):]
                log.append({"op": kind, "id": op.get("id"), "attr": attr, "value": val, "status": "ok"})
            elif kind == "delete":
                loc = _locate(svg, op.get("id"))
                if loc is None:
                    skipped.append({"op": kind, "id": op.get("id"), "reason": "未找到元素"})
                    continue
                removed = svg[loc["start"]:loc["end"]]
                svg = svg[:loc["start"]] + svg[loc["end"]:]
                log.append({"op": kind, "id": op.get("id"), "removed_bytes": len(removed), "status": "ok"})
            elif kind == "replace_text":
                find, repl = _esc(op.get("find", "")), _esc(op.get("text", ""))
                n = svg.count(find) if find else 0
                if not n:
                    skipped.append({"op": kind, "find": op.get("find"), "reason": "未找到该文本"})
                    continue
                svg = svg.replace(find, repl)
                log.append({"op": kind, "find": op.get("find"), "after": op.get("text"),
                            "hits": n, "status": "ok"})
            elif kind == "append":
                frag = op.get("xml", "")
                pid = op.get("parent_id")
                if pid:
                    loc = _locate(svg, pid)
                    if loc is None or loc["inner"] is None:
                        skipped.append({"op": kind, "parent_id": pid, "reason": "未找到父元素"})
                        continue
                    ins = loc["start"] + len(loc["open_tag"])
                else:
                    ins = svg.rfind("</svg>")
                    if ins < 0:
                        skipped.append({"op": kind, "reason": "未找到 </svg>"})
                        continue
                svg = svg[:ins] + frag + svg[ins:]
                log.append({"op": kind, "parent_id": pid, "status": "ok"})
            else:
                skipped.append({"op": kind, "reason": "不支持的 op"})
        except Exception as e:
            skipped.append({"op": kind, "id": op.get("id"), "reason": str(e)[:160]})

    os.makedirs(os.path.dirname(os.path.abspath(out_svg)), exist_ok=True)
    with open(out_svg, "w", encoding="utf-8") as f:
        f.write(svg)
    return {"source": src, "edited": out_svg, "ops_total": len(ops or []),
            "ops_applied": len(log), "ops_skipped": skipped, "log": log,
            "note": "未触及的元素、样式与坐标逐字节保留；每次编辑另存新文件以便回退"}


def main():
    ap = argparse.ArgumentParser(description="apparatuskit: 装置图/流程图/技术路线图 校验/渲染/导出/检查")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "render", "export", "check", "all"):
        p = sub.add_parser(name)
        p.add_argument("--ir", required=True)
        p.add_argument("--outdir", default="output")
        p.add_argument("--dpi", type=int, default=600)
    pe = sub.add_parser("edit", help="源保留式编辑已有 SVG")
    pe.add_argument("--svg", required=True, help="起始 SVG")
    pe.add_argument("--ops", required=True, help="编辑操作 JSON")
    pe.add_argument("--out", required=True, help="另存的 SVG 路径")
    pe.add_argument("--outdir", default="output")
    a = ap.parse_args()
    if a.cmd == "edit":
        ops = load_json(a.ops)
        if isinstance(ops, dict):
            ops = ops.get("ops") or []
        r = edit_svg(a.svg, ops, a.out)
        save_json(r, os.path.join(a.outdir, "edit_report.json"))
        print(json.dumps({"stage": "edit", "applied": r["ops_applied"],
                          "skipped": len(r["ops_skipped"]), "out": r["edited"]}, ensure_ascii=False))
        return
    ir = load_json(a.ir)
    outdir = a.outdir
    svg = os.path.join(outdir, "apparatus.svg")
    png = os.path.join(outdir, "apparatus.png")
    pdf = os.path.join(outdir, "apparatus.pdf")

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
        print(json.dumps({"stage": "export", "status": r["status"], "png_converter": r.get("png_converter"), "pdf_converter": r.get("pdf_converter")}, ensure_ascii=False))
    if a.cmd in ("check", "all"):
        c = check(svg, png, pdf)
        save_json(c, os.path.join(outdir, "check_report.json"))
        print(json.dumps({"stage": "check", "editable_text": c["svg"].get("editable_text"),
                          "png": c["png"].get("exists"), "pdf": c["pdf"].get("exists")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
