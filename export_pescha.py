"""Run from Blender's Text Editor with pescha.blend open."""
import json
from pathlib import Path
import tempfile

import bpy
from mathutils import Matrix


def export():
    context = bpy.context
    if Path(bpy.data.filepath).name != "pescha.blend":
        raise ValueError("Open pescha.blend first")
    if context.mode != "OBJECT":
        raise ValueError("Switch to Object Mode first")

    target = Path(bpy.data.filepath).with_suffix(".glb")
    selected = list(context.selected_objects)
    active = context.view_layer.objects.active
    depsgraph = context.evaluated_depsgraph_get()
    sources = [obj for obj in context.scene.objects
               if obj.type in {"MESH", "CURVE"} and obj.visible_get() and not obj.hide_render]
    if not sources:
        raise ValueError("No visible geometry")
    meshes = []
    objects = []
    expected = {}
    try:
        bpy.ops.object.select_all(action="DESELECT")
        for source in sources:
            evaluated = source.evaluated_get(depsgraph)
            mesh = bpy.data.meshes.new_from_object(evaluated)
            meshes.append(mesh)
            mesh.transform(Matrix.Scale(0.56, 4) @ evaluated.matrix_world)
            obj = bpy.data.objects.new(source.name + " export", mesh)
            objects.append(obj)
            context.scene.collection.objects.link(obj)
            obj.select_set(True)
            expected[obj.name] = len(mesh.loop_triangles)

        with tempfile.TemporaryDirectory(dir=target.parent) as folder:
            path = Path(folder) / target.name
            bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB",
                                      use_selection=True, export_animations=False,
                                      export_skins=False, export_yup=True)
            data = path.read_bytes()
            size = int.from_bytes(data[12:16], "little")
            model = json.loads(data[20:20 + size])
            counts = {}
            for node in model["nodes"]:
                primitives = model["meshes"][node["mesh"]]["primitives"]
                counts[node["name"]] = sum(
                    model["accessors"][part["indices"]]["count"] // 3 for part in primitives)
            if counts != expected:
                raise ValueError("Export geometry differs from the evaluated scene")
            path.replace(target)
            print(f"Exported {len(counts)} objects to {target}")
    finally:
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        for mesh in meshes:
            bpy.data.meshes.remove(mesh)
        for obj in selected:
            obj.select_set(True)
        context.view_layer.objects.active = active


export()
