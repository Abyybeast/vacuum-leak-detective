"""Open cad/out/chamber.step in the FreeCAD GUI, list the imported parts, save an isometric
view and close FreeCAD. Checks that the STEP file opens with all named parts.

Run in GUI mode (laptop):  & $env:VLD_FREECAD_GUI cad\\snapshot_view.py
Writes cad/out/freecad_view.png and cad/out/step_parts.txt.
"""

import os

import FreeCAD as App
import FreeCADGui as Gui
import Import
from PySide import QtCore

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
COLORS = {  # RGB 0..1, for the snapshot only
    "body": (0.78, 0.80, 0.82), "lid": (0.70, 0.72, 0.75), "lid_flange": (0.66, 0.68, 0.71),
    "pump_port": (0.74, 0.76, 0.79), "pump_pipe": (0.74, 0.76, 0.79),
    "gate_valve": (0.18, 0.19, 0.21), "gauge_port": (0.74, 0.76, 0.79),
    "gauge": (0.10, 0.10, 0.10), "feet": (0.08, 0.08, 0.08),
}


def run():
    doc = App.newDocument("step_check")
    Import.insert(os.path.join(OUT, "chamber.step"), doc.Name)
    doc.recompute()
    labels = sorted(o.Label for o in doc.Objects if hasattr(o, "Shape") and not o.Shape.isNull())
    with open(os.path.join(OUT, "step_parts.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(labels) + "\n")
    for o in doc.Objects:
        vo = getattr(o, "ViewObject", None)
        if vo is not None and o.Label in COLORS:
            vo.ShapeColor = COLORS[o.Label]
    view = Gui.ActiveDocument.ActiveView
    view.viewIsometric()
    view.fitAll()
    view.saveImage(os.path.join(OUT, "freecad_view.png"), 1600, 1200, "White")
    App.closeDocument(doc.Name)  # never save the check document
    QtCore.QTimer.singleShot(500, Gui.getMainWindow().close)


QtCore.QTimer.singleShot(1500, run)
