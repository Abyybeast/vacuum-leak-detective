"""Technical drawing of the chamber with FreeCAD TechDraw (A3, ISO first-angle projection).

TechDraw only exports pages from the FreeCAD GUI, so this runs in GUI mode (laptop only):
    uv run vld drawing
or by hand:  & $env:VLD_FREECAD_GUI cad\\make_drawing.py
FreeCAD opens, the script builds the page from cad/out/chamber.FCStd and cad/geometry.json,
exports cad/out/chamber_drawing.pdf and .svg plus drawing_report.json, and closes FreeCAD.
Run `uv run vld cad` first. Every dimension is measured on the model and checked against
geometry.json in drawing_report.json; no dimension is typed in by hand.

Sheet layout (page mm, origin bottom left): projection group top left (right view, front view,
top view below it), sections A-A and B-B top right, isometric view and parts list in the
middle, title block bottom right (template ISO 5457 / ISO 7200).
"""

import datetime
import json
import math
import os
import traceback

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("VLD_DRAWING_OUT", os.path.join(HERE, "out"))
GEOMETRY = os.environ.get("VLD_DRAWING_GEOMETRY", os.path.join(HERE, "geometry.json"))
FCSTD = os.path.join(OUT, "chamber.FCStd")
TEMPLATE = App.getResourceDir() + "Mod/TechDraw/Templates/A3_Landscape_ISO5457_advanced.svg"
SCALE = 0.1  # 1:10, ISO 5455 reduction scale; the largest standard scale that fits on A3
WAIT_MS = 5000  # TechDraw computes view geometry in background threads
AUTHOR = "Afif Cahya Kautsar"
TITLE = "Vacuum chamber 50 L"
DRAWING_NUMBER = "VLD-CH-001"

state = {"log": []}


def log(msg):
    state["log"].append(str(msg))


def finish(ok):
    with open(os.path.join(OUT, "drawing_log.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(state["log"]) + ("\nVLD_DRAWING_OK\n" if ok else "\nVLD_DRAWING_FAILED\n"))
    doc = state.get("doc")
    if doc is not None:
        App.closeDocument(doc.Name)  # never save: the FCStd stays as `vld cad` wrote it
    QtCore.QTimer.singleShot(300, Gui.getMainWindow().close)


def guarded(fn):
    def run():
        try:
            fn()
        except Exception:  # noqa: BLE001 - report any FreeCAD error, then close
            log(traceback.format_exc())
            finish(False)
    return run


def prefs():
    """White faces (no fill) and black hatch, as on a printed drawing."""
    colors = App.ParamGet("User parameter:BaseApp/Preferences/Mod/TechDraw/Colors")
    colors.SetBool("ClearFace", True)
    general = App.ParamGet("User parameter:BaseApp/Preferences/Mod/TechDraw/General")
    general.SetBool("KeepPagesUpToDate", True)


# ---- view coordinates ---------------------------------------------------------------------------
# TechDraw places a view's geometry around the centre of the source's bounding box. For a view
# with direction d and x-direction u, a model point P maps to (u.(P - C), v.(P - C)), v = d x u
# turned so that page y points up. Points are in model mm; dimensions are found by vertex.

def has_geometry(view):
    try:
        return view.getVertexByIndex(0) is not None
    except Exception:  # noqa: BLE001 - not computed yet
        return False


def when_ready(views, step, tries=40):
    """Run `step` once every view has computed geometry (TechDraw works in threads)."""
    def check():
        state["doc"].recompute()
        if all(has_geometry(v) for v in views()):
            step()
        elif check.left > 0:
            check.left -= 1
            QtCore.QTimer.singleShot(500, check)
        else:
            log("timeout waiting for view geometry: "
                + str([v.Label for v in views() if not has_geometry(v)]))
            finish(False)
    check.left = tries
    QtCore.QTimer.singleShot(500, check)


def to_view(view, p):
    d = view.Direction
    u = view.XDirection
    v = d.cross(u)
    c = state["center"]
    q = App.Vector(*p) - c
    x, y = q.dot(u), q.dot(v)
    if view.TypeId == "TechDraw::DrawViewDetail":  # a detail view is centred on its anchor
        x, y = x - view.AnchorPoint.x, y - view.AnchorPoint.y
    return (x, y)


def vertex_near(view, p, tol=0.6):
    """Name ('VertexN') of the view vertex at model point p."""
    x, y = to_view(view, p)
    best, best_d = None, tol
    seen = []
    i = 0
    while True:
        try:
            vert = view.getVertexByIndex(i)
        except Exception:  # noqa: BLE001 - index past the end
            break
        if vert is None:
            break
        dd = math.hypot(vert.Point.x - x, vert.Point.y - y)
        seen.append((dd, round(vert.Point.x, 2), round(vert.Point.y, 2)))
        if dd < best_d:
            best, best_d = f"Vertex{i}", dd
        i += 1
    if best is None:
        near = sorted(seen)[:6]
        raise RuntimeError(f"no vertex in {view.Label} near model point {p} "
                           f"(view {x:.2f}, {y:.2f}); nearest: {near}; all: {sorted(seen, key=lambda t: t[1:])}")
    return best


def dimension(name, view, kind, p1, p2, label_xy, fmt, expect):
    """Distance dimension between the vertices at model points p1, p2.
    kind: DistanceX / DistanceY (page axes). label_xy: label position in model mm, view frame.
    `expect` is the geometry.json value the dimension must show."""
    doc, page = state["doc"], state["page"]
    dim = doc.addObject("TechDraw::DrawViewDimension", name)
    dim.Type = kind
    dim.References2D = [(view, vertex_near(view, p1)), (view, vertex_near(view, p2))]
    dim.FormatSpec = fmt
    page.addView(dim)
    dim.X = label_xy[0] * view.Scale  # label position in page mm relative to the view centre
    dim.Y = label_xy[1] * view.Scale
    state["dims"].append((name, dim, expect, fmt))
    return dim


def set_enum(obj, prop, *wanted):
    """Set an enumeration property to the first available value containing one of `wanted`
    (case-insensitive); enumeration names differ between FreeCAD versions."""
    options = obj.getEnumerationsOfProperty(prop)
    for w in wanted:
        for o in options:
            if w.lower() in o.lower():
                setattr(obj, prop, o)
                return o
    log(f"{obj.Name}.{prop}: none of {wanted} in {options}; left at default")
    return None


def balloon(view, number, at, offset):
    doc, page = state["doc"], state["page"]
    b = doc.addObject("TechDraw::DrawViewBalloon", f"Balloon{number}")
    b.SourceView = view
    x, y = to_view(view, at)
    b.OriginX = x  # balloon coordinates are unscaled view mm; TechDraw applies the view scale
    b.OriginY = y
    b.Text = str(number)
    set_enum(b, "BubbleShape", "circular")
    set_enum(b, "EndType", "filled dot", "dot", "filled")
    if "ShapeScale" in b.PropertiesList:
        b.ShapeScale = 0.75
    vo = b.ViewObject
    if vo is not None and "Fontsize" in vo.PropertiesList:
        vo.Fontsize = 3.5
    page.addView(b)
    b.X = x + offset[0] / view.Scale  # offset given in page mm
    b.Y = y + offset[1] / view.Scale


def centerline(view, p1, p2):
    """Thin dash-dot centre line (ISO 128-2 type 04.1) between model points p1 and p2."""
    a, b = to_view(view, p1), to_view(view, p2)
    tag = view.makeCosmeticLine(App.Vector(a[0], a[1], 0), App.Vector(b[0], b[1], 0), 4, 0.18)
    state["centerlines"].append((view.Label, tag))


def symbol(name, svg, x, y):
    doc, page = state["doc"], state["page"]
    s = doc.addObject("TechDraw::DrawViewSymbol", name)
    s.Symbol = svg
    page.addView(s)
    s.X, s.Y = x, y
    return s


NOTES = [
    "Nominal dimensions of a simulation model. Not for manufacture.",
    "All dimensions in mm. Scale 1:10 unless stated (detail C 1:2).",
    "ISO first-angle projection (ISO 5456-2), sheet A3 (ISO 5457).",
    "Flanges: ISO-K per ISO 1609, ISO-KF per ISO 2861.",
    "Item 6 ends at the turbo pump inlet (pump not shown).",
]


def notes_svg(lines):
    w, h = 130, 6 + 5.5 * len(lines)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}">',
           '<g font-family="osifont, Arial, sans-serif" font-size="3.2" fill="#000">',
           '<text x="0" y="4" font-weight="bold">NOTES</text>']
    for i, line in enumerate(lines, start=1):
        out.append(f'<text x="0" y="{4 + 5.5 * i}">{i}. {line}</text>')
    out.append("</g></svg>")
    return "".join(out)


def parts_list_svg(rows):
    """Parts list as an SVG table (ISO 7573 order: item, name, nominal size, quantity)."""
    widths = [12, 30, 74, 12]
    h = 6.0
    total_w = sum(widths)
    total_h = h * (len(rows) + 1)
    out = [(f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}mm" height="{total_h}mm" '
            f'viewBox="0 0 {total_w} {total_h}">'),
           '<g fill="none" stroke="#000" stroke-width="0.25">',
           f'<rect x="0" y="0" width="{total_w}" height="{total_h}" stroke-width="0.5"/>']
    for r in range(1, len(rows) + 1):
        out.append(f'<line x1="0" y1="{r * h}" x2="{total_w}" y2="{r * h}"/>')
    x = 0
    for w in widths[:-1]:
        x += w
        out.append(f'<line x1="{x}" y1="0" x2="{x}" y2="{total_h}"/>')
    out.append('</g><g font-family="osifont, Arial, sans-serif" font-size="2.8" fill="#000">')
    header = ["Item", "Name", "Nominal size / standard", "Qty"]
    # Header at the bottom, as in an ISO parts list above a title block.
    table = [*rows[::-1], header]
    for r, row in enumerate(table):
        x = 0
        for c, (w, text) in enumerate(zip(widths, row)):
            weight = ' font-weight="bold"' if r == len(table) - 1 else ""
            anchor = "middle" if c in (0, 3) else "start"
            tx = x + w / 2 if anchor == "middle" else x + 1.2
            out.append(f'<text x="{tx}" y="{r * h + 4.2}" text-anchor="{anchor}"{weight}>{text}</text>')
            x += w
    out.append("</g></svg>")
    return "".join(out)


# ---- steps --------------------------------------------------------------------------------------
@guarded
def step_views():
    import Part
    import TechDraw  # noqa: F401 - registers the TechDraw document objects

    prefs()
    with open(GEOMETRY, encoding="utf-8") as f:
        state["g"] = json.load(f)
    doc = App.openDocument(FCSTD)
    state["doc"] = doc
    parts = [o for o in doc.Objects if o.Name != "cavity" and hasattr(o, "Shape")]
    state["parts"] = parts
    state["center"] = Part.makeCompound([o.Shape for o in parts]).BoundBox.Center
    state["dims"] = []
    state["centerlines"] = []

    page = doc.addObject("TechDraw::DrawPage", "Drawing")
    tpl = doc.addObject("TechDraw::DrawSVGTemplate", "Template")
    tpl.Template = TEMPLATE
    page.Template = tpl
    state["page"] = page

    grp = doc.addObject("TechDraw::DrawProjGroup", "Views")
    page.addView(grp)
    grp.Source = parts
    set_enum(grp, "ProjectionType", "first angle")
    grp.ScaleType = "Custom"
    grp.Scale = SCALE
    grp.AutoDistribute = False
    for name in ("Front", "Top", "Right"):
        grp.addProjection(name)
    grp.Anchor.Direction = App.Vector(0, -1, 0)
    grp.Anchor.XDirection = App.Vector(1, 0, 0)
    grp.X, grp.Y = 125, 212
    state["grp"] = grp

    iso = doc.addObject("TechDraw::DrawViewPart", "Isometric")
    page.addView(iso)
    iso.Source = parts
    iso.Direction = App.Vector(1, -1, 1)
    iso.XDirection = App.Vector(1, 1, 0)
    iso.ScaleType = "Custom"
    iso.Scale = SCALE
    iso.X, iso.Y = 228, 112
    doc.recompute()
    QtCore.QTimer.singleShot(WAIT_MS, step_sections)


@guarded
def step_sections():
    doc, page, grp, g = state["doc"], state["page"], state["grp"], state["g"]
    for item, (dx, dy) in {"Right": (-78, 0), "Top": (0, -76)}.items():
        v = grp.getItemByLabel(item)
        v.X, v.Y = dx, dy
    front = grp.getItemByLabel("Front")

    # A-A: vertical plane y = 0 through the chamber axis and the pump-port axis.
    sec_a = doc.addObject("TechDraw::DrawViewSection", "SectionA")
    page.addView(sec_a)
    sec_a.BaseView = grp.getItemByLabel("Top")
    sec_a.Source = state["parts"]
    sec_a.ScaleType = "Custom"
    sec_a.Scale = SCALE
    sec_a.SectionNormal = App.Vector(0, -1, 0)
    sec_a.Direction = App.Vector(0, -1, 0)
    sec_a.XDirection = App.Vector(1, 0, 0)
    sec_a.SectionOrigin = App.Vector(0, 0, g["pump_port_z"])
    sec_a.SectionSymbol = "A"
    sec_a.X, sec_a.Y = 268, 212

    # B-B: vertical plane x = 0 through the gauge-port axis, seen from +x.
    sec_b = doc.addObject("TechDraw::DrawViewSection", "SectionB")
    page.addView(sec_b)
    sec_b.BaseView = front
    sec_b.Source = state["parts"]
    sec_b.ScaleType = "Custom"
    sec_b.Scale = SCALE
    sec_b.SectionNormal = App.Vector(1, 0, 0)
    sec_b.Direction = App.Vector(1, 0, 0)
    sec_b.XDirection = App.Vector(0, 1, 0)
    sec_b.SectionOrigin = App.Vector(0, 0, g["gauge_port_z"])
    sec_b.SectionSymbol = "B"
    sec_b.X, sec_b.Y = 365, 212
    for s in (sec_a, sec_b):
        set_enum(s, "CutSurfaceDisplay", "pathatch", "hatch")
        for obj in (s, s.ViewObject):  # property owner differs between FreeCAD versions
            for prop, value in (("HatchColor", (0.0, 0.0, 0.0)), ("GeomHatchColor", (0.0, 0.0, 0.0)),
                                ("HatchScale", 4.0)):
                if prop in obj.PropertiesList:
                    setattr(obj, prop, value)
    state["sec_a"], state["sec_b"] = sec_a, sec_b
    doc.recompute()
    when_ready(lambda: [state["sec_a"], state["sec_b"]], step_detail)


@guarded
def step_detail():
    doc, page, g = state["doc"], state["page"], state["g"]
    sec_b = state["sec_b"]
    doc.recompute()
    R = g["inner_diameter"] / 2
    det = doc.addObject("TechDraw::DrawViewDetail", "DetailC")
    page.addView(det)
    det.BaseView = sec_b
    det.Source = state["parts"]
    det.Direction = sec_b.Direction
    det.XDirection = sec_b.XDirection
    ax, ay = to_view(sec_b, (0, -(R + g["gauge_port_length"] * 0.55), g["gauge_port_z"]))
    det.AnchorPoint = App.Vector(ax, ay, 0)
    det.Radius = 36
    det.ScaleType = "Custom"
    det.Scale = 0.5  # 1:2
    det.Reference = "C"
    det.X, det.Y = 378, 160
    state["detail"] = det
    doc.recompute()
    when_ready(lambda: [state["detail"], state["sec_a"], state["sec_b"]], step_annotate)


@guarded
def step_annotate():
    doc, g = state["doc"], state["g"]
    doc.recompute()
    grp, sec_a, sec_b = state["grp"], state["sec_a"], state["sec_b"]
    front = grp.getItemByLabel("Front")
    top = grp.getItemByLabel("Top")
    R = g["inner_diameter"] / 2
    w = g["wall_thickness"]
    H = g["inner_height"]
    zp, zg = g["pump_port_z"], g["gauge_port_z"]
    rp, rg = g["pump_port_d"] / 2, g["gauge_port_d"] / 2
    bottom = -g["bottom_thickness"] - g["foot_height"]
    lid_top = H + g["lid_thickness"]
    x_end = R + g["pump_port_length"] + g["gate_valve_length"] + g["pump_pipe_length"]
    lfo = g["lid_flange_od"] / 2
    phi = "⌀"
    y_gface = -(R + g["gauge_port_length"])  # gauge flange end face: the bore ends in vertices there

    # Section A-A: vessel, pump port and pump line. Label positions are model mm in the view
    # frame (origin at the centre of the bounding box): text kept off the outline and hatching.
    foot_edge = -g["foot_d"] / 2  # the foot on the y axis is cut by A-A; its edge is at x = -d/2
    dimension("D_inner", sec_a, "DistanceX", (-R, 0, H), (R, 0, H), (-90, 86), phi + "%.0f",
              g["inner_diameter"])
    dimension("D_height", sec_a, "DistanceY", (-R, 0, 0), (-R, 0, H), (-255, -40), "%.0f",
              g["inner_height"])
    dimension("D_wall", sec_a, "DistanceX", (-R - w, 0, H - g["lid_flange_thickness"]),
              (-R, 0, H - g["lid_flange_thickness"]), (-130, 150), "%.0f", g["wall_thickness"])
    dimension("D_overall", sec_a, "DistanceY", (-lfo, 0, lid_top), (foot_edge, 0, bottom),
              (-350, 0), "%.0f", lid_top - bottom)
    dimension("D_lid_flange", sec_a, "DistanceX", (-lfo, 0, lid_top), (lfo, 0, lid_top),
              (-90, 330), phi + "%.0f", g["lid_flange_od"])
    dimension("D_pump_port", sec_a, "DistanceY", (x_end, 0, zp - rp), (x_end, 0, zp + rp),
              (330, 10), phi + "%.1f", g["pump_port_d"])
    dimension("D_pump_flange", sec_a, "DistanceY", (x_end, 0, zp - g["pump_flange_od"] / 2),
              (x_end, 0, zp + g["pump_flange_od"] / 2), (425, 75), phi + "%.0f",
              g["pump_flange_od"])
    dimension("D_pump_line", sec_a, "DistanceX", (R, 0, zp - rp), (x_end, 0, zp - rp),
              (210, -125), "%.0f", g["pump_port_length"] + g["gate_valve_length"]
              + g["pump_pipe_length"])

    # Detail C (1:2) of the gauge port, taken from section B-B.
    det = state["detail"]
    dimension("D_gauge_port", det, "DistanceY", (0, y_gface, zg - rg), (0, y_gface, zg + rg),
              (-56, 0), phi + "%.0f", g["gauge_port_d"])
    dimension("D_gauge_flange", det, "DistanceY",
              (0, y_gface, zg - g["gauge_flange_od"] / 2), (0, y_gface, zg + g["gauge_flange_od"] / 2),
              (-76, 0), phi + "%.0f", g["gauge_flange_od"])

    # Centre lines: chamber axis, pump-port axis and gauge-port axis, 10 mm past the outline.
    over = 100  # model mm = 10 mm on the sheet at 1:10
    for view in (front, sec_a, sec_b):
        centerline(view, (0, 0, bottom - over / 2), (0, 0, lid_top + over / 2))
    centerline(sec_a, (R - over, 0, zp), (x_end + over / 2, 0, zp))
    centerline(front, (R - over, 0, zp), (x_end + over / 2, 0, zp))
    centerline(sec_b, (0, -(R - over), zg), (0, y_gface - over / 2, zg))
    centerline(top, (-lfo - over / 2, 0, 0), (lfo + over / 2, 0, 0))
    centerline(top, (0, -lfo - over / 2, 0), (0, lfo + over / 2, 0))
    for view in (front, top, sec_a, sec_b):  # centre marks on circles (a view-provider setting)
        if "ArcCenterMarks" in view.ViewObject.PropertiesList:
            view.ViewObject.ArcCenterMarks = True

    # Balloons on the front view (item numbers of the parts list).
    items = [
        ("body", (-R - w, 0, 120), (-22, -8)),
        ("lid", (-lfo * 0.6, 0, lid_top), (-4, 16)),
        ("lid_flange", (-lfo, 0, H - 8), (-22, 2)),
        ("pump_port", (R + 30, 0, zp + rp + g["pump_port_wall"]), (-12, 24)),
        ("gate_valve", (R + g["pump_port_length"] + g["gate_valve_length"] / 2, 0,
                        zp - 0.35 * g["gate_valve_height"] + g["gate_valve_height"]), (2, 10)),
        ("pump_pipe", (x_end - 20, 0, zp + rp + g["pump_port_wall"]), (14, 22)),
        ("gauge", (0, -R, zg + g["gauge_d"] / 2), (10, 26)),
        ("feet", (0.7 * R * math.cos(math.pi / 2 + 2 * math.pi / 3), 0, bottom), (-18, -8)),
    ]
    numbers = {}
    for n, (name, at, off) in enumerate(items, start=1):
        balloon(front, n, at, off)
        numbers[name] = n
    numbers["gauge_port"] = len(items) + 1
    balloon(det, numbers["gauge_port"], (0, -(R + g["gauge_port_length"] / 2), zg + rg
                                           + g["gauge_port_wall"]), (8, 12))

    nominal = {
        "body": f"{phi}{g['inner_diameter']:.0f} x {g['inner_height']:.0f}, t {g['wall_thickness']:.0f}, 1.4301",
        "lid": f"{phi}{g['lid_flange_od']:.0f} x {g['lid_thickness']:.0f}, 1.4301",
        "lid_flange": "DN400 ISO-K (ISO 1609)",
        "pump_port": "DN100 ISO-K (ISO 1609)",
        "gate_valve": f"DN100 ISO-K, {g['gate_valve_length']:.0f} face to face",
        "pump_pipe": f"DN100 ISO-K spool, L {g['pump_pipe_length']:.0f}",
        "gauge": "Combination gauge head",
        "feet": f"{phi}{g['foot_d']:.0f} x {g['foot_height']:.0f}",
        "gauge_port": "DN25 ISO-KF (ISO 2861)",
    }
    qty = {"feet": int(g["feet_count"])}
    rows = [[str(numbers[k]), k, nominal[k], str(qty.get(k, 1))]
            for k in sorted(numbers, key=numbers.get)]
    symbol("PartsList", parts_list_svg(rows), 323, 103)
    symbol("Notes", notes_svg(NOTES), 92, 34)

    tpl = state["page"].Template
    texts = dict(tpl.EditableTexts)
    texts.update({
        "title": TITLE,
        "supplementary_title_1": "Units: mm, first angle",
        "supplementary_title_2": "Simulation model",
        "creator": AUTHOR,
        "approval_person": "",
        "date_of_issue": datetime.date.today().isoformat(),
        "document_type": "Assembly drawing",
        "document_status": "Released for portfolio",
        "drawing_number": DRAWING_NUMBER,
        "scale": "1 : 10",
        "sheet_number": "1 / 1",
        "revision_index": "A",
        "responsible_department": "VLD project",
        "part_material": "Stainless steel 1.4301 (304)",
        "general_tolerances": "ISO 2768-m",
        "legal_owner_1": AUTHOR,
        "legal_owner_2": "Vacuum Leak Detective",
        "legal_owner_3": "",
        "legal_owner_4": "",
    })
    tpl.EditableTexts = {k: v for k, v in texts.items() if k in tpl.EditableTexts}
    state["numbers"] = numbers
    state["rows"] = rows
    doc.recompute()
    QtCore.QTimer.singleShot(WAIT_MS, step_export)


@guarded
def step_export():
    import TechDrawGui

    doc, page = state["doc"], state["page"]
    doc.recompute()
    page.ViewObject.doubleClicked()  # open the page, so that the template is drawn too
    QtCore.QTimer.singleShot(2000, lambda: guarded(lambda: export(TechDrawGui))())


def export(TechDrawGui):
    page = state["page"]
    TechDrawGui.exportPageAsPdf(page, os.path.join(OUT, "chamber_drawing.pdf"))
    TechDrawGui.exportPageAsSvg(page, os.path.join(OUT, "chamber_drawing.svg"))
    report = {
        "scale": "1:10",
        "projection": "first angle",
        "template": os.path.basename(TEMPLATE),
        "dimensions": [
            {"name": n, "measured_mm": round(d.getRawValue(), 3), "expected_mm": e,
             "text": fmt.replace("%.0f", f"{d.getRawValue():.0f}").replace("%.1f", f"{d.getRawValue():.1f}")}
            for n, d, e, fmt in state["dims"]
        ],
        "parts_list": state["rows"],
        "notes": NOTES,
        "title_block": dict(page.Template.EditableTexts),
    }
    with open(os.path.join(OUT, "drawing_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    bad = [d for d in report["dimensions"] if abs(d["measured_mm"] - d["expected_mm"]) > 0.01]
    if bad:
        log(f"dimension mismatch: {bad}")
        finish(False)
        return
    finish(True)


QtCore.QTimer.singleShot(1500, step_views)
