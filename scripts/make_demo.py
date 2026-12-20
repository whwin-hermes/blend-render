"""Build a small Cycles test scene and save it as a .blend.

blender -b --factory-startup -P make_demo.py -- test.blend
"""
import sys

import bpy

path = sys.argv[sys.argv.index("--") + 1]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 32
scene.cycles.device = "CPU"
scene.render.resolution_x = 640
scene.render.resolution_y = 360
scene.render.resolution_percentage = 100

# Camera
cam_data = bpy.data.cameras.new("Camera")
cam = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam)
cam.location = (4.2, -4.2, 3.0)
cam.rotation_euler = (1.15, 0.0, 0.78)
scene.camera = cam

# Ground plane
bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
plane = bpy.context.active_object
mat = bpy.data.materials.new("Ground")
mat.use_nodes = True
mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.08, 0.09, 0.12, 1)
plane.data.materials.append(mat)

# Cube + emissive sphere
bpy.ops.mesh.primitive_cube_add(size=1.6, location=(-1.0, 0.0, 0.8))
cube = bpy.context.active_object
cube.rotation_euler = (0.0, 0.0, 0.5)
m2 = bpy.data.materials.new("Cube")
m2.use_nodes = True
m2.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.9, 0.35, 0.12, 1)
m2.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.35
cube.data.materials.append(m2)

bpy.ops.mesh.primitive_uv_sphere_add(radius=0.7, location=(1.1, 0.3, 0.7))
sphere = bpy.context.active_object
m3 = bpy.data.materials.new("Glow")
m3.use_nodes = True
bsdf = m3.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.1, 0.5, 0.9, 1)
bsdf.inputs["Emission Color"].default_value = (0.1, 0.5, 0.9, 1)
bsdf.inputs["Emission Strength"].default_value = 2.0
sphere.data.materials.append(m3)

# Light
light_data = bpy.data.lights.new("Sun", type="SUN")
light_data.energy = 4.0
light = bpy.data.objects.new("Sun", light_data)
light.location = (3, -3, 6)
light.rotation_euler = (0.6, 0.2, 0.4)
scene.collection.objects.link(light)

# World
world = bpy.data.worlds.new("World")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.05, 0.06, 0.08, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.5
scene.world = world

bpy.ops.wm.save_as_mainfile(filepath=path)
print(f"[make_demo] saved {path}")
