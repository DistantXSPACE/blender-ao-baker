"""Release-candidate smoke test for AO Baker inside real Blender.

Run with:
    blender --background --factory-startup --python tools/release_candidate_smoke.py

The script loads the addon from the source checkout, creates fresh test meshes,
runs the three bake operators through their synchronous `execute()` path, and
asserts that selection/render/material state is restored after success and
after a validation failure.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import bpy


REPO_DIR = Path(__file__).resolve().parents[1]
PACKAGE_PARENT = REPO_DIR.parent
PACKAGE_NAME = REPO_DIR.name
OUTPUT_DIR = Path(tempfile.gettempdir()) / "ao_baker_rc_smoke"
PAYLOAD_PATHS = [
    "__init__.py",
    "blender_manifest.toml",
    "properties.py",
    "preferences.py",
    "core",
    "operators",
    "ui",
]


def fail(message: str) -> None:
    raise AssertionError(message)


def ensure(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def load_addon():
    addons_dir = Path(bpy.utils.user_resource('SCRIPTS', path="addons", create=True))
    installed_dir = addons_dir / PACKAGE_NAME
    if installed_dir.exists():
        shutil.rmtree(installed_dir)

    zip_path = Path(tempfile.gettempdir()) / "ao_baker_rc_install.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for payload in PAYLOAD_PATHS:
            source = REPO_DIR / payload
            if source.is_dir():
                for file_path in source.rglob("*"):
                    if file_path.is_file() and "__pycache__" not in file_path.parts:
                        archive.write(file_path, Path(PACKAGE_NAME) / file_path.relative_to(REPO_DIR))
            else:
                archive.write(source, Path(PACKAGE_NAME) / source.relative_to(REPO_DIR))
    sys.modules.pop(PACKAGE_NAME, None)

    install_result = bpy.ops.preferences.addon_install(
        filepath=str(zip_path),
        overwrite=True,
    )
    ensure({'FINISHED'} == install_result, f"addon_install returned {install_result!r}")

    enable_result = bpy.ops.preferences.addon_enable(module=PACKAGE_NAME)
    ensure({'FINISHED'} == enable_result, f"addon_enable returned {enable_result!r}")
    ensure(
        PACKAGE_NAME in bpy.context.preferences.addons,
        f"{PACKAGE_NAME} did not create an AddonPreferences entry",
    )
    return sys.modules[PACKAGE_NAME]


def clean_scene() -> None:
    bpy.ops.object.mode_set(mode='OBJECT') if bpy.ops.object.mode_set.poll() else None
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()


def make_test_mesh(name: str, degenerate_uv: bool = False):
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
    obj = bpy.context.object
    obj.name = name
    obj.data.name = f"{name}_Mesh"

    uv = obj.data.uv_layers.new(name="UV_Main", do_init=False)
    square = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    flat = [(0.0, 0.0)] * 4
    for poly in obj.data.polygons:
        coords = flat if degenerate_uv else square
        for offset, loop_index in enumerate(poly.loop_indices):
            uv.data[loop_index].uv = coords[offset % len(coords)]
    uv.active_render = True
    obj.data.uv_layers.active = uv

    mat = bpy.data.materials.new(name=f"{name}_Material")
    mat.use_nodes = True
    obj.data.materials.append(mat)
    nodes = mat.node_tree.nodes
    principled = nodes.get("Principled BSDF")
    nodes.active = principled

    return obj, mat


def snapshot_scene_state(obj, mat):
    scene = bpy.context.scene
    bake = scene.render.bake
    return {
        "engine": scene.render.engine,
        "samples": scene.cycles.samples if hasattr(scene, "cycles") else None,
        "device": scene.cycles.device if hasattr(scene, "cycles") else None,
        "use_selected_to_active": bake.use_selected_to_active,
        "margin": bake.margin,
        "use_clear": bake.use_clear,
        "active_object": bpy.context.view_layer.objects.active.name,
        "selection": sorted(o.name for o in bpy.context.selected_objects),
        "material_count": len(obj.data.materials),
        "node_names": sorted(n.name for n in mat.node_tree.nodes),
        "active_node": mat.node_tree.nodes.active.name if mat.node_tree.nodes.active else None,
        "active_render_uv": next(
            (layer.name for layer in obj.data.uv_layers if layer.active_render),
            None,
        ),
    }


def assert_scene_state_restored(expected, obj, mat):
    actual = snapshot_scene_state(obj, mat)
    for key, expected_value in expected.items():
        ensure(
            actual[key] == expected_value,
            f"state mismatch for {key}: expected {expected_value!r}, got {actual[key]!r}",
        )
    for node in mat.node_tree.nodes:
        ensure(
            not node.get("_ao_baker_temp_node"),
            f"temporary node left behind after bake: {node.name}",
        )


def configure_settings():
    settings = bpy.context.scene.ao_baker
    settings.resolution = '512'
    settings.output_dir = str(OUTPUT_DIR)
    settings.samples = 1
    settings.margin = 2
    settings.ao_distance = 0.25
    settings.curvature_contrast = 0.8
    settings.thickness_distance = 0.25


def select_only(obj) -> None:
    for selected in list(bpy.context.selected_objects):
        selected.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def run_operator(op_name: str, output_name: str, obj, mat) -> None:
    select_only(obj)
    expected = snapshot_scene_state(obj, mat)
    result = getattr(bpy.ops.aobaker, op_name)()
    ensure({'FINISHED'} == result, f"{op_name} returned {result!r}")
    expected_path = OUTPUT_DIR / output_name
    ensure(expected_path.exists(), f"{op_name} did not write {expected_path}")
    ensure(expected_path.stat().st_size > 0, f"{op_name} wrote an empty file")
    assert_scene_state_restored(expected, obj, mat)
    print(f"RC_SMOKE_OK {op_name} {expected_path}")


def run_failure_restoration_check(obj, mat) -> None:
    select_only(obj)
    expected = snapshot_scene_state(obj, mat)
    result = bpy.ops.aobaker.bake_ao()
    ensure({'CANCELLED'} == result, f"bad UV bake returned {result!r}")
    assert_scene_state_restored(expected, obj, mat)
    print("RC_SMOKE_OK failure restoration")


def main() -> None:
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    OUTPUT_DIR.mkdir(parents=True)

    clean_scene()
    load_addon()
    configure_settings()

    obj, mat = make_test_mesh("RC_Cube")
    run_operator("bake_ao", "RC_Cube_AO.png", obj, mat)
    run_operator("bake_curvature", "RC_Cube_Curvature.png", obj, mat)
    run_operator("bake_thickness", "RC_Cube_Thickness.png", obj, mat)

    bad_obj, bad_mat = make_test_mesh("RC_BadUV", degenerate_uv=True)
    run_failure_restoration_check(bad_obj, bad_mat)

    print(f"RC_SMOKE_DONE output_dir={OUTPUT_DIR}")


if __name__ == "__main__":
    main()
