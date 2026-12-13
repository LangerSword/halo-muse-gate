"""The 42 doors, rendered in Blender (Cycles, CPU here).

A corridor of 42 door frames receding into fog. The orb flies forward; door i lights
when the orb reaches it. All motion is keyframed from an index table, so a frame is a
pure function of its number.

    bash run_blender.sh film/blender/doors.py -- --probe      # python home check
    bash run_blender.sh film/blender/doors.py -- --test 8     # 8 frames, prints s/frame
    bash run_blender.sh film/blender/doors.py -- --render     # every frame

Args: --res 1280x720 --samples 16 --frames 1350
"""
import math
import os
import sys
import time

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default):
    return argv[argv.index(name) + 1] if name in argv else default


PROBE = "--probe" in argv
TEST = int(arg("--test", "0"))
RENDER = "--render" in argv
RES = arg("--res", "1280x720").split("x")
W, H = int(RES[0]), int(RES[1])
SAMPLES = int(arg("--samples", "16"))
FRAMES = int(arg("--frames", "1350"))
FPS = 30
OUT = os.path.abspath(arg("--out", "film/out/blender"))

if PROBE:
    print("sys.prefix:", sys.prefix)
    print("import math:", math.pi)
    import numpy  # noqa: F401
    print("numpy ok")
    sys.exit(0)

# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.render.threads_mode = "FIXED"
scene.render.threads = 10          # leave headroom: this machine also runs the session
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, FRAMES
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = os.path.join(OUT, "frames", "")
for vt in ("Khronos PBR Neutral", "AgX", "Standard"):
    try:
        scene.view_settings.view_transform = vt
        break
    except TypeError:
        pass

world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.06, 0.08, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 2.0


def mat(name, color, emission=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*color, 1)
        bsdf.inputs["Emission Strength"].default_value = emission
    return m


ink = mat("ink", (0.12, 0.13, 0.15))
floor_m = mat("floor", (0.08, 0.085, 0.1))

# A dim fill so the corridor reads from the first frame (measured: without it every
# frame before the door wave was 0% lit, which is a black film, not a moody one).
fill_data = bpy.data.lights.new("fill", type="AREA")
fill_data.energy = 1500
fill_data.size = 20
fill_data.color = (0.55, 0.62, 0.8)
fill = bpy.data.objects.new("fill", fill_data)
fill.location = (0, 0, 6)
fill.rotation_euler = (math.radians(90), 0, 0)
bpy.context.scene.collection.objects.link(fill)

# floor
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -1.4))
bpy.context.object.data.materials.append(floor_m)

# ---------------------------------------------------------------- the 42 doors
# One frame mesh reused by 42 objects: 4 bars joined into a single mesh.
def door_mesh():
    verts, faces = [], []
    w, h, t = 1.05, 2.0, 0.07

    def bar(cx, cy, sx, sy):
        i = len(verts)
        verts.extend([(cx - sx / 2, cy - sy / 2, -t / 2), (cx + sx / 2, cy - sy / 2, -t / 2),
                      (cx + sx / 2, cy + sy / 2, -t / 2), (cx - sx / 2, cy + sy / 2, -t / 2),
                      (cx - sx / 2, cy - sy / 2, t / 2), (cx + sx / 2, cy - sy / 2, t / 2),
                      (cx + sx / 2, cy + sy / 2, t / 2), (cx - sx / 2, cy + sy / 2, t / 2)])
        faces.extend([(i, i + 1, i + 2, i + 3), (i + 4, i + 7, i + 6, i + 5),
                      (i, i + 4, i + 5, i + 1), (i + 1, i + 5, i + 6, i + 2),
                      (i + 2, i + 6, i + 7, i + 3), (i + 3, i + 7, i + 4, i)])

    bar(0, h / 2, w, 0.08)
    bar(0, -h / 2, w, 0.08)
    bar(-w / 2, 0, 0.08, h)
    bar(w / 2, 0, 0.08, h)
    me = bpy.data.meshes.new("door")
    me.from_pydata(verts, [], faces)
    me.update()
    return me


frame_me = door_mesh()
frame_me.materials.append(ink)
panel_me = bpy.data.meshes.new("panel")
panel_me.from_pydata([(-0.47, -0.94, 0), (0.47, -0.94, 0), (0.47, 0.94, 0), (-0.47, 0.94, 0)],
                     [], [(0, 1, 2, 3)])
panel_me.update()

doors = []
N_SIDE = 21
for i in range(42):
    side = -1 if i < N_SIDE else 1
    k = i if i < N_SIDE else i - N_SIDE
    z = -k * 2.4
    x = side * 2.7
    ob = bpy.data.objects.new(f"door{i:02d}", frame_me)
    ob.location = (x, 0.0, z)
    ob.rotation_euler = (0, 0, math.radians(90))
    scene.collection.objects.link(ob)

    pm = bpy.data.materials.new(f"panel{i:02d}")
    pm.use_nodes = True
    b = pm.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.01, 0.012, 0.014, 1)
    b.inputs["Emission Color"].default_value = (0.27, 0.82, 0.6, 1)
    b.inputs["Emission Strength"].default_value = 1.2
    p = bpy.data.objects.new(f"panel{i:02d}", panel_me)
    p.data = panel_me.copy()
    p.data.materials.append(pm)
    p.location = (x - side * 0.06, 0.0, z)
    p.rotation_euler = (0, 0, math.radians(90))
    scene.collection.objects.link(p)
    doors.append((p, pm))

# ---------------------------------------------------------------- the orb
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.09, location=(0, 0, 0))
orb = bpy.context.object
orb_m = bpy.data.materials.new("orb")
orb_m.use_nodes = True
ob = orb_m.node_tree.nodes["Principled BSDF"]
ob.inputs["Emission Color"].default_value = (1.0, 0.48, 0.27, 1)
ob.inputs["Emission Strength"].default_value = 12.0
orb.data.materials.append(orb_m)

# a soft light that travels with it
light_data = bpy.data.lights.new("orb_light", type="POINT")
light_data.energy = 800
light_data.color = (1.0, 0.55, 0.3)
light_data.shadow_soft_size = 0.35
light = bpy.data.objects.new("orb_light", light_data)
scene.collection.objects.link(light)

# ---------------------------------------------------------------- camera + motion
cam_data = bpy.data.cameras.new("cam")
cam_data.lens = 28
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
cam.location = (0, 0, 8)
cam.rotation_euler = (math.radians(90), 0, 0)   # look down -Z

OPEN0, STAGGER = 570, 10      # door i lights at frame OPEN0 + i*STAGGER
SPEED = 9.0                  # frames per unit of z


def orb_z(f):
    return 8.0 - f / SPEED


for f in range(1, FRAMES + 1, 6):
    z = orb_z(f)
    orb.location = (0, 0, z)
    light.location = (0, 0, z)
    orb.keyframe_insert("location", frame=f)
    light.keyframe_insert("location", frame=f)

for i, (p, pm) in enumerate(doors):
    at = OPEN0 + i * STAGGER
    node = pm.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    node.default_value = 1.2
    node.keyframe_insert("default_value", frame=max(1, at))
    node.default_value = 9.0
    node.keyframe_insert("default_value", frame=at + 14)

for f in range(1, FRAMES + 1, 10):
    cam.location = (0, 0, 8.0 - f / SPEED + 0.6)
    cam.keyframe_insert("location", frame=f)

os.makedirs(os.path.join(OUT, "frames"), exist_ok=True)

if TEST:
    scene.frame_end = TEST
    t0 = time.time()
    bpy.ops.render.render(animation=True)
    dt = time.time() - t0
    print(f"TEST {TEST} frames in {dt:.1f}s = {dt / TEST:.2f}s/frame at {W}x{H}, {SAMPLES} samples")
elif RENDER:
    t0 = time.time()
    bpy.ops.render.render(animation=True)
    print(f"RENDERED {FRAMES} frames in {(time.time() - t0) / 60:.1f} min")
else:
    print("built the scene; pass --test N or --render")
