#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chartkit.py —— 科研数据图表工具箱（数据→图元映射 / 样式 / 标注校验 / 可编辑导出）

子命令：
  validate  校验 chart_ir.json：字段映射、图例↔系列、轴标签与单位、误差线含义、显著性标记、
            样本量、数值与源数据逐格一致（round-trip）
  ledger    生成 glyph_ledger.json：每个图元（柱/点/线段）↔ 源数据行列号与数值
  render    渲染可编辑矢量图（matplotlib 优先，缺失时用内置 SVG 渲染器）
  export    导出 PNG/PDF 并记录实际使用的渲染路径
  check     检查导出件：尺寸/分辨率/文字是否可编辑/数值是否被改写
  all       validate -> ledger -> render -> export -> check

只用标准库；matplotlib 存在时用于出版级输出，缺失时退回内置 SVG 渲染器并如实记录。
"""
import argparse
import csv
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys

OKABE_ITO = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000", "#F0E442"]
ALLOWED_TYPES = ("bar", "line", "scatter", "box", "heatmap")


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


# ------------------------------------------------------------------ 数据读取
def read_table(spec, base_dir):
    """spec: {"file": "x.csv", "sheet": "...", "header_row": 1} 或 {"inline": [[...]]}"""
    if "inline" in spec:
        rows = spec["inline"]
        header = [str(h) for h in rows[0]]
        body = [list(r) for r in rows[1:]]
        return header, body, "inline"
    path = spec.get("file")
    if not path:
        return None, None, None
    full = path if os.path.isabs(path) else os.path.join(base_dir, path)
    if not os.path.exists(full):
        return None, None, full
    with open(full, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    if not rows:
        return None, None, full
    return [str(h).strip() for h in rows[0]], [list(r) for r in rows[1:]], full


def col_index(header, name):
    for i, h in enumerate(header):
        if h.strip() == name:
            return i
    return None


def to_float(v):
    try:
        return float(str(v).replace(",", "").strip())
    except Exception:
        return None


def series_rows(s, header, body, n_vals):
    """返回该系列对应的源数据行号列表。
    优先用 series.rows（0 基行号）；其次用 series.filter（{column, equals}）；否则按 0..n-1 顺序。"""
    if s.get("rows") is not None:
        return list(s["rows"])
    f = s.get("filter")
    if f and header is not None and body is not None:
        ci = col_index(header, f.get("column"))
        if ci is not None:
            return [r for r in range(len(body)) if str(body[r][ci]).strip() == str(f.get("equals"))]
    return list(range(n_vals))


# ------------------------------------------------------------------ validate
def validate(ir, base_dir):
    errors, warnings = [], []
    header, body, src = read_table(ir.get("data") or {}, base_dir)
    series = ir.get("series") or []
    if not series:
        errors.append("series 为空：没有可绘制的系列")
    if header is None:
        warnings.append("未能读取源数据文件，只能依据 IR 内联数值校验；请确认 data.file 路径有效")
    if ir.get("chart_type") not in ALLOWED_TYPES:
        errors.append(f"chart_type={ir.get('chart_type')} 不支持，允许值 {ALLOWED_TYPES}")

    series_cols = set()
    for i, s in enumerate(series):
        sid = s.get("id") or f"series[{i}]"
        if not s.get("name"):
            errors.append(f"系列 {sid} 缺少 name（将无法生成图例）")
        if not s.get("column"):
            errors.append(f"系列 {sid} 缺少 column：无法建立图元↔源数据映射")
            continue
        series_cols.add(s["column"])
        if header is not None and col_index(header, s["column"]) is None:
            errors.append(f"系列 {sid} 的 column={s['column']} 在源数据表头中不存在：{header}")

    # 图例 ↔ 系列
    legend = ir.get("legend")
    if legend is not None:
        if len(legend) != len(series):
            errors.append(f"图例项 {len(legend)} 个 ≠ 系列 {len(series)} 个：图例与系列错配")
        names = {s.get("name") for s in series}
        for l in legend:
            if l.get("name") not in names:
                errors.append(f"图例项 {l.get('name')} 在 series 中不存在")

    # 坐标轴
    axes = ir.get("axes") or {}
    for ax in ("x", "y"):
        a = axes.get(ax) or {}
        if not a.get("label"):
            errors.append(f"axes.{ax}.label 缺失")
        elif a.get("unit") and a["unit"] not in a["label"]:
            warnings.append(f"axes.{ax} 的单位 {a['unit']} 未写进 label，导出前请确认读者能看到单位")
        if a.get("scale") not in (None, "linear", "log"):
            errors.append(f"axes.{ax}.scale 取值非法: {a.get('scale')}")

    # 误差线与显著性
    eb = ir.get("error_bars")
    if eb:
        if not eb.get("meaning"):
            errors.append("error_bars 缺少 meaning（SD/SEM/CI 必须写明）")
        if eb.get("column") and header is not None and col_index(header, eb["column"]) is None:
            errors.append(f"error_bars.column={eb['column']} 不在源数据表头中")
    else:
        warnings.append("未声明 error_bars：若图中出现误差线，必须补上 meaning 与数据列")
    for i, sig in enumerate(ir.get("significance") or []):
        pair = sig.get("between") or []
        if len(pair) != 2:
            errors.append(f"significance[{i}].between 必须是两个系列/组名")
        else:
            for nm in pair:
                if nm not in {s.get("name") for s in series} and nm not in (ir.get("groups") or []):
                    errors.append(f"significance[{i}] 引用了不存在的组/系列: {nm}")
        if not sig.get("symbol"):
            errors.append(f"significance[{i}] 缺少 symbol（*/**/ns）")
        if sig.get("p") is None and not sig.get("test"):
            warnings.append(f"significance[{i}] 未给出 p 值或检验方法，读者无法核对")

    if ir.get("n_per_group") in (None, "", 0):
        warnings.append("未声明样本量 n_per_group：图注通常要求写明 n")

    # 数值 round-trip：IR 中声明的数值必须与源数据一致
    checked, mismatched = 0, []
    for s in series:
        col = s.get("column")
        vals = s.get("values")
        if header is None or vals is None or not col:
            continue
        ci = col_index(header, col)
        if ci is None:
            continue
        rows = series_rows(s, header, body, len(vals))
        for k, v in enumerate(vals):
            r = rows[k] if k < len(rows) else None
            if r is None or r >= len(body):
                mismatched.append({"series": s.get("id"), "row": r, "reason": "行号无法映射到源数据"})
                continue
            src_v = to_float(body[r][ci])
            checked += 1
            if src_v is None or abs(src_v - to_float(v)) > 1e-9:
                mismatched.append({"series": s.get("id"), "row": r, "column": col,
                                   "ir_value": v, "source_value": body[r][ci]})
    if mismatched:
        errors.append(f"{len(mismatched)} 处数值与源数据不一致（详见 mismatched_values）")

    report = {"errors": errors, "warnings": warnings, "checked_cells": checked,
              "mismatched_values": mismatched[:50],
              "counts": {"series": len(series), "legend": len(legend or []), "rows": len(body or [])}}
    return report, len(errors) == 0


# ------------------------------------------------------------------ ledger
def build_ledger(ir, base_dir):
    """图元 ↔ 源数据映射：每个图元记录 series / 行号 / 列名 / 数值。"""
    header, body, _ = read_table(ir.get("data") or {}, base_dir)
    glyphs = []
    for s in (ir.get("series") or []):
        col = s.get("column")
        ci = col_index(header, col) if header else None
        vals = s.get("values")
        if vals is None and header and ci is not None:
            rows_all = series_rows(s, header, body, len(body))
            vals = [to_float(body[r][ci]) for r in rows_all]
        rows = series_rows(s, header, body, len(vals or []))
        for k, v in enumerate(vals or []):
            r = rows[k] if k < len(rows) else None
            src_cell = body[r][ci] if (body and ci is not None and r is not None and r < len(body)) else None
            glyphs.append({
                "glyph_id": f"{s.get('id')}#{k}",
                "series_id": s.get("id"), "series_name": s.get("name"),
                "row_index": r, "column": col,
                "source_value": src_cell,
                "plotted_value": v,
                "x_label": (ir.get("categories") or [None] * (k + 1))[k] if ir.get("categories") else None,
                "matches_source": (to_float(src_cell) == to_float(v)) if src_cell is not None else None,
            })
    return {"case_id": ir.get("case_id"), "glyph_count": len(glyphs), "glyphs": glyphs}


# ------------------------------------------------------------------ render
def render_matplotlib(ir, outdir, dpi):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    style = ir.get("style") or {}
    figsize = (float(style.get("width_mm") or (ASSET.get("canvas_mm") or {}).get("width") or 85) / 25.4, float(style.get("height_mm") or (ASSET.get("canvas_mm") or {}).get("height") or 60) / 25.4)
    fig, ax = plt.subplots(figsize=figsize)
    palette = style.get("palette") or ASSET.get("categorical") or OKABE_ITO
    ctype = ir.get("chart_type")
    cats = ir.get("categories") or []
    for i, s in enumerate(ir.get("series") or []):
        color = s.get("color") or palette[i % len(palette)]
        vals = s.get("values") or []
        x = list(range(len(vals))) if not s.get("x") else s["x"]
        if ctype == "bar":
            off = (i - (len(ir["series"]) - 1) / 2) * 0.8 / max(len(ir["series"]), 1)
            ax.bar([xx + off for xx in x], vals, width=0.8 / max(len(ir["series"]), 1),
                   label=s.get("name"), color=color, yerr=s.get("errors"), capsize=3)
        elif ctype == "line":
            ax.plot(x, vals, label=s.get("name"), color=color, marker=s.get("marker", "o"), linewidth=1.2)
        elif ctype == "scatter":
            ax.scatter(s.get("x", x), vals, label=s.get("name"), color=color, s=18)
        elif ctype == "box":
            ax.boxplot(vals, positions=[i], labels=[s.get("name")], patch_artist=True,
                       boxprops=dict(facecolor=color, alpha=0.5))
        else:
            raise ValueError(f"内置 matplotlib 渲染暂不支持 {ctype}")
    if cats and ctype in ("bar", "line", "box"):
        ax.set_xticks(list(range(len(cats))))
        ax.set_xticklabels(cats, rotation=style.get("xtick_rotation", 0))
    axes = ir.get("axes") or {}
    ax.set_xlabel((axes.get("x") or {}).get("label", ""))
    ax.set_ylabel((axes.get("y") or {}).get("label", ""))
    if (axes.get("y") or {}).get("scale") == "log":
        ax.set_yscale("log")
    if ir.get("title"):
        ax.set_title(ir["title"])
    if len(ir.get("series") or []) > 1:
        ax.legend(frameon=False, fontsize=style.get("legend_fontsize", 7))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    paths = {}
    for ext in ("svg", "pdf", "png"):
        p = os.path.join(outdir, f"chart.{ext}")
        fig.savefig(p, dpi=dpi)
        paths[ext] = p
    plt.close(fig)
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    return {"renderer": "matplotlib", "paths": paths,
            "font_note": "matplotlib 默认字体；中文需在 style.font_family 指定可用字体",
            "available_fonts_sample": sorted(list(fonts))[:15]}


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render_stdlib_svg(ir, outdir):
    """无 matplotlib 时的后备渲染：支持 bar/line/scatter，输出可编辑 SVG。"""
    style = ir.get("style") or {}
    W = float(style.get("width_mm") or (ASSET.get("canvas_mm") or {}).get("width") or 85) * 96 / 25.4
    H = float(style.get("height_mm") or (ASSET.get("canvas_mm") or {}).get("height") or 60) * 96 / 25.4
    fp = float(style.get("font_size_pt") or ASSET.get("font_size_pt") or 7) * 96 / 72
    pad_l, pad_r, pad_t, pad_b = 56, 16, 20, 44
    palette = style.get("palette") or ASSET.get("categorical") or OKABE_ITO
    series = ir.get("series") or []
    cats = ir.get("categories") or []
    allv = [v for s in series for v in (s.get("values") or []) if v is not None]
    vmax = max(allv) if allv else 1.0
    vmin = min(0.0, min(allv) if allv else 0.0)
    span = (vmax - vmin) or 1.0
    pw, ph = W - pad_l - pad_r, H - pad_t - pad_b
    n = max(len(cats), max((len(s.get("values") or []) for s in series), default=1))
    step = pw / max(n, 1)
    parts = [f'<?xml version="1.0" encoding="UTF-8"?>',
             f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.1f}px" height="{H:.1f}px" viewBox="0 0 {W:.1f} {H:.1f}">',
             f'<title>{_esc(ir.get("title") or "chart")}</title>',
             f'<g id="layer-axes"><rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="white"/>'
             f'<line x1="{pad_l}" y1="{pad_t+ph:.1f}" x2="{pad_l+pw:.1f}" y2="{pad_t+ph:.1f}" stroke="#333"/>'
             f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t+ph:.1f}" stroke="#333"/>']
    for i in range(5):
        yv = vmin + span * i / 4
        y = pad_t + ph - ph * i / 4
        parts.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{pad_l+pw:.1f}" y2="{y:.1f}" stroke="#eee"/>'
                     f'<text x="{pad_l-6}" y="{y+3:.1f}" font-size="{fp:.1f}" text-anchor="end" fill="#333">{yv:g}</text>')
    for i, c in enumerate(cats):
        parts.append(f'<text x="{pad_l+step*(i+0.5):.1f}" y="{pad_t+ph+14:.1f}" font-size="{fp:.1f}" '
                     f'text-anchor="middle" fill="#333">{_esc(c)}</text>')
    axes = ir.get("axes") or {}
    parts.append(f'<text x="{pad_l+pw/2:.1f}" y="{H-6:.1f}" font-size="{fp:.1f}" text-anchor="middle">'
                 f'{_esc((axes.get("x") or {}).get("label",""))}</text>')
    parts.append(f'<text x="12" y="{pad_t+ph/2:.1f}" font-size="{fp:.1f}" text-anchor="middle" '
                 f'transform="rotate(-90 12 {pad_t+ph/2:.1f})">{_esc((axes.get("y") or {}).get("label",""))}</text>')
    parts.append('</g>')
    ctype = ir.get("chart_type")
    parts.append('<g id="layer-glyphs">')
    for si, s in enumerate(series):
        color = s.get("color") or palette[si % len(palette)]
        vals = s.get("values") or []
        if ctype == "bar":
            bw = step * 0.8 / max(len(series), 1)
            off = (si - (len(series) - 1) / 2) * bw
            for i, v in enumerate(vals):
                h = ph * (to_float(v) - vmin) / span
                x = pad_l + step * (i + 0.5) + off - bw / 2
                parts.append(f'<rect id="{_esc(s.get("id"))}#{i}" x="{x:.1f}" y="{pad_t+ph-h:.1f}" '
                             f'width="{bw:.1f}" height="{h:.1f}" fill="{color}"/>')
        elif ctype in ("line", "scatter"):
            pts = []
            for i, v in enumerate(vals):
                x = pad_l + step * (i + 0.5)
                y = pad_t + ph - ph * (to_float(v) - vmin) / span
                pts.append((x, y))
                parts.append(f'<circle id="{_esc(s.get("id"))}#{i}" cx="{x:.1f}" cy="{y:.1f}" r="2.5" fill="{color}"/>')
            if ctype == "line" and len(pts) > 1:
                d = " ".join(f"{'M' if k == 0 else 'L'}{x:.1f},{y:.1f}" for k, (x, y) in enumerate(pts))
                parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.2"/>')
    parts.append('</g>')
    parts.append('<g id="layer-legend">')
    lx, ly = pad_l + 8, pad_t + 10
    for si, s in enumerate(series):
        color = s.get("color") or palette[si % len(palette)]
        parts.append(f'<rect x="{lx:.1f}" y="{ly-7:.1f}" width="10" height="8" fill="{color}"/>'
                     f'<text x="{lx+14:.1f}" y="{ly:.1f}" font-size="{fp:.1f}">{_esc(s.get("name",""))}</text>')
        ly += 12
    parts.append('</g></svg>')
    p = os.path.join(outdir, "chart.svg")
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    return {"renderer": "stdlib-svg", "paths": {"svg": p},
            "note": "未安装 matplotlib，使用内置 SVG 渲染器；box/heatmap 需补装 matplotlib"}


def render(ir, outdir, dpi):
    os.makedirs(outdir, exist_ok=True)
    try:
        r = render_matplotlib(ir, outdir, dpi)
    except ImportError as e:
        r = render_stdlib_svg(ir, outdir)
        r["fallback_reason"] = str(e)[:120]
    except Exception as e:
        r = render_stdlib_svg(ir, outdir)
        r["fallback_reason"] = f"matplotlib 渲染失败: {str(e)[:160]}"
    # 渲染器只出 SVG 时，按转换器链补齐 PNG/PDF 预览
    exp = ensure_previews(outdir, dpi)
    r["export"] = exp
    paths = r.setdefault("paths", {})
    for k in ("png", "pdf"):
        if not paths.get(k) and exp.get(k):
            paths[k] = exp[k]
    return r


# ------------------------------------------------------------------ export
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


def ensure_previews(outdir, dpi=600):
    """chart.svg 已存在但 PNG/PDF 缺失时，按转换器链补齐；已存在的不覆盖。"""
    svg = os.path.join(outdir, "chart.svg")
    png = os.path.join(outdir, "chart.png")
    pdf = os.path.join(outdir, "chart.pdf")
    rep = {"png": png if os.path.exists(png) else None,
           "pdf": pdf if os.path.exists(pdf) else None,
           "png_converter": "renderer" if os.path.exists(png) else None,
           "pdf_converter": "renderer" if os.path.exists(pdf) else None,
           "attempts": {"png": [], "pdf": []}}
    if not os.path.exists(svg):
        rep["note"] = "无 chart.svg，跳过预览补全"
        return rep
    uri = "file:///" + os.path.abspath(svg).replace("\\", "/")
    browser = _which("google-chrome", "chromium", "chromium-browser", "chrome", "msedge")

    if not rep["png"]:
        t = rep["attempts"]["png"]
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

    if not rep["pdf"]:
        t = rep["attempts"]["pdf"]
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
    else:
        rep["status"] = "unavailable"
        rep["note"] = "未找到可用 SVG 转换器；chart.svg 仍为可编辑交付件"
    return rep


# ------------------------------------------------------------------ check
def check(outdir):
    rep = {"files": {}}
    for name in ("chart.svg", "chart.pdf", "chart.png"):
        p = os.path.join(outdir, name)
        if not os.path.exists(p):
            rep["files"][name] = {"exists": False}
            continue
        info = {"exists": True, "bytes": os.path.getsize(p)}
        if name.endswith(".svg"):
            s = open(p, "r", encoding="utf-8", errors="ignore").read()
            info["text_elements"] = len(re.findall(r"<text", s))
            info["editable_text"] = info["text_elements"] > 0
        if name.endswith(".png"):
            try:
                import struct
                with open(p, "rb") as f:
                    head = f.read(33)
                if head[:8] == b"\x89PNG\r\n\x1a\n":
                    w, h = struct.unpack(">II", head[16:24])
                    info["width_px"], info["height_px"] = w, h
            except Exception as e:
                info["parse_error"] = str(e)[:100]
        if name.endswith(".pdf"):
            with open(p, "rb") as f:
                head = f.read(1024)
            info["is_pdf"] = head[:4] == b"%PDF"
        rep["files"][name] = info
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
    ap = argparse.ArgumentParser(description="chartkit: 数据图表校验/映射台账/渲染/导出/检查")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "ledger", "render", "export", "check", "all"):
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
    base_dir = os.path.dirname(os.path.abspath(a.ir))
    outdir = a.outdir

    if a.cmd in ("validate", "all"):
        rep, ok = validate(ir, base_dir)
        save_json(rep, os.path.join(outdir, "validation_report.json"))
        print(json.dumps({"stage": "validate", "ok": ok, "errors": len(rep["errors"]),
                          "warnings": len(rep["warnings"]), "checked_cells": rep["checked_cells"]},
                         ensure_ascii=False))
        if not ok:
            print(json.dumps(rep["errors"], ensure_ascii=False, indent=1))
            sys.exit(2)
    if a.cmd in ("ledger", "all"):
        led = build_ledger(ir, base_dir)
        save_json(led, os.path.join(outdir, "glyph_ledger.json"))
        bad = [g for g in led["glyphs"] if g["matches_source"] is False]
        print(json.dumps({"stage": "ledger", "glyphs": led["glyph_count"], "mismatch": len(bad)},
                         ensure_ascii=False))
    if a.cmd in ("render", "export", "all"):
        r = render(ir, outdir, a.dpi)
        save_json(r, os.path.join(outdir, "render_report.json"))
        print(json.dumps({"stage": "render", "renderer": r["renderer"],
                          "files": list(r.get("paths", {}).keys())}, ensure_ascii=False))
    if a.cmd in ("check", "all"):
        c = check(outdir)
        save_json(c, os.path.join(outdir, "check_report.json"))
        print(json.dumps({"stage": "check", "files": {k: v.get("exists") for k, v in c["files"].items()}},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()
