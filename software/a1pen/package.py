"""A sliced plate the A1 accepts: the same parts a file from Bambu Studio has, with our G-code and a picture of the page."""
import hashlib
import io
import json
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

from .check import check

SLICER = "02.08.02.61"  # the Bambu Studio whose layout this copies
MODEL = "N2S"           # Bambu's code for the full-size A1
TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="png" ContentType="image/png"/>
 <Default Extension="gcode" ContentType="text/x.gcode"/>
</Types>"""
ROOT = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
 <Relationship Target="/Metadata/plate_1.png" Id="rel-2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/>
 <Relationship Target="/Metadata/plate_1.png" Id="rel-4" Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-middle"/>
 <Relationship Target="/Metadata/plate_1_small.png" Id="rel-5" Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-small"/>
</Relationships>"""
SETTINGS_REL = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/Metadata/plate_1.gcode" Id="rel-1" Type="http://schemas.bambulab.com/package/2021/gcode"/>
</Relationships>"""
MODEL_FILE = f"""<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021">
 <metadata name="Application">BambuStudio-{SLICER}</metadata>
 <metadata name="BambuStudio:3mfVersion">1</metadata>
 <resources/>
 <build/>
</model>"""
PLATE = """<?xml version="1.0" encoding="UTF-8"?>
<config>
  <plate>
    <metadata key="plater_id" value="1"/>
    <metadata key="plater_name" value=""/>
    <metadata key="locked" value="false"/>
    <metadata key="gcode_file" value="Metadata/plate_1.gcode"/>
    <metadata key="thumbnail_file" value="Metadata/plate_1.png"/>
    <metadata key="thumbnail_no_light_file" value="Metadata/plate_no_light_1.png"/>
    <metadata key="top_file" value="Metadata/top_1.png"/>
    <metadata key="pick_file" value="Metadata/pick_1.png"/>
  </plate>
</config>"""


class Unsafe(Exception):
    def __init__(self, report):
        super().__init__(str(report))
        self.report = report


def package(program, path, setup=None):
    report = check(program, setup)
    if not report.ok:
        raise Unsafe(report)
    code = program.gcode.encode()
    box = [90.0, 90.0, 166.0, 166.0]
    waits = sum(s.waits for s in program.steps)
    info = f"""<?xml version="1.0" encoding="UTF-8"?>
<config>
  <header>
    <header_item key="X-BBL-Client-Type" value="slicer"/>
    <header_item key="X-BBL-Client-Version" value="{SLICER}"/>
  </header>
  <plate>
    <metadata key="index" value="1"/>
    <metadata key="printer_model_id" value="{MODEL}"/>
    <metadata key="nozzle_diameters" value="0.4"/>
    <metadata key="timelapse_type" value="0"/>
    <metadata key="prediction" value="{program.seconds:.0f}"/>
    <metadata key="weight" value="0.00"/>
    <metadata key="pause_count" value="{waits}"/>
    <metadata key="outside" value="false"/>
    <metadata key="support_used" value="false"/>
    <metadata key="label_object_enabled" value="false"/>
    <filament id="1" tray_info_idx="GFA00" type="PLA" color="#FFFFFF" used_m="0.00" used_g="0.00"/>
  </plate>
</config>"""
    about = {"bbox_all": box, "bbox_objects": [{"area": 100.0, "bbox": box, "id": 1, "layer_height": 0.2, "name": program.job.name}],
             "bed_type": "textured_plate", "filament_colors": ["#FFFFFF"], "filament_ids": [0], "first_extruder": 0,
             "is_seq_print": False, "nozzle_diameter": 0.4, "version": 2}
    big, small = picture(program.job, 512), picture(program.job, 128)
    files = {"[Content_Types].xml": TYPES, "_rels/.rels": ROOT, "3D/3dmodel.model": MODEL_FILE,
             "Metadata/plate_1.png": big, "Metadata/plate_1_small.png": small, "Metadata/plate_no_light_1.png": big,
             "Metadata/top_1.png": big, "Metadata/pick_1.png": big, "Metadata/plate_1.json": json.dumps(about),
             "Metadata/plate_1.gcode": code, "Metadata/plate_1.gcode.md5": hashlib.md5(code).hexdigest().upper(),
             "Metadata/_rels/model_settings.config.rels": SETTINGS_REL, "Metadata/model_settings.config": PLATE,
             "Metadata/slice_info.config": info}
    path = Path(path)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return path


def picture(job, size):
    """The page on a square, for the printer's screen."""
    k = 4
    w, h = job.sheet
    s = size * k * 0.94 / max(w, h)
    img = Image.new("RGBA", (size * k, size * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ox, oy = (size * k - w * s) / 2, (size * k - h * s) / 2
    d.rectangle([ox, oy, ox + w * s, oy + h * s], fill=(255, 255, 255, 255))
    for st in job.strokes:
        pen = job.pens[st.pen]
        d.line([(ox + x * s, oy + y * s) for x, y in st.points], fill=pen.color, width=max(1, round(max(pen.width_mm, 0.5) * s)))
    out = io.BytesIO()
    img.resize((size, size), Image.LANCZOS).save(out, "PNG")
    return out.getvalue()
