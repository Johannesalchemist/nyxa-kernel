# Pantheon-Techniktest (KEIN Kanon): Säulenring, Kuppel mit Oculus, fallende Trümmer, Kamerafahrt.
# Deterministisch (seed 7). Pipeline-Schnittstelle: VFX_FRAME_START/VFX_FRAME_END/VFX_OUT/VFX_SAVE_BLEND.
import bpy, bmesh, math, os, random
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 16
sc.render.resolution_x, sc.render.resolution_y = 640, 360
sc.frame_start = int(os.environ.get('VFX_FRAME_START', 1)); sc.frame_end = int(os.environ.get('VFX_FRAME_END', 48)); sc.render.fps = 24
sc.render.image_settings.file_format = 'PNG'
sc.render.filepath = os.environ.get('VFX_OUT', '//frames/')
stone = bpy.data.materials.new('stone'); stone.use_nodes = True
stone.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.75, 0.7, 0.6, 1)
def add(o): o.data.materials.append(stone)
bpy.ops.mesh.primitive_plane_add(size=40); add(bpy.context.object)
for i in range(12):
    a = i / 12 * 2 * math.pi
    bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=8, location=(8*math.cos(a), 8*math.sin(a), 4)); add(bpy.context.object)
bpy.ops.mesh.primitive_uv_sphere_add(radius=9, location=(0, 0, 8)); dome = bpy.context.object; add(dome)
bm = bmesh.new(); bm.from_mesh(dome.data)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0 or v.co.z > 8.6], context='VERTS')
bm.to_mesh(dome.data); bm.free()
for i in range(40):
    x, y = random.uniform(-4, 4), random.uniform(-4, 4)
    bpy.ops.mesh.primitive_cube_add(size=random.uniform(0.2, 0.6), location=(x, y, 16)); c = bpy.context.object; add(c)
    t0 = random.randint(1, 30)
    c.keyframe_insert('location', frame=t0); c.keyframe_insert('rotation_euler', frame=t0)
    c.location.z = 0.3; c.rotation_euler = (random.random()*3, random.random()*3, 0)
    c.keyframe_insert('location', frame=t0 + 14); c.keyframe_insert('rotation_euler', frame=t0 + 14)
bpy.ops.object.light_add(type='SUN', location=(0, 0, 30)); bpy.context.object.data.energy = 4
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.3
bpy.ops.object.camera_add(location=(0, -20, 3)); cam = bpy.context.object; sc.camera = cam
cam.rotation_euler = (math.radians(85), 0, 0); cam.keyframe_insert('location', frame=1)
cam.location = (0, -12, 4); cam.keyframe_insert('location', frame=48)
if os.environ.get('VFX_SAVE_BLEND'):
    bpy.ops.wm.save_as_mainfile(filepath=os.environ['VFX_SAVE_BLEND'])
bpy.ops.render.render(animation=True)
