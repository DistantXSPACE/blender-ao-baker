"""Bake orchestration — image creation, render state snapshot/restore, disk save."""

import os
import bpy


# --- Auto-scaling defaults ---------------------------------------------------

_SAMPLE_PRESETS = {'512': 32, '1024': 64, '2048': 128, '4096': 256}
_AO_DISTANCE_PRESETS = {'512': 0.5, '1024': 1.0, '2048': 2.0, '4096': 4.0}
_THICKNESS_DISTANCE_PRESETS = {'512': 0.5, '1024': 1.0, '2048': 2.0, '4096': 4.0}


def auto_samples_for_resolution(res: str) -> int:
    return _SAMPLE_PRESETS.get(res, 64)


def auto_ao_distance_for_resolution(res: str) -> float:
    """Assumes ~1m-scale geometry. User can override in the panel."""
    return _AO_DISTANCE_PRESETS.get(res, 1.0)


def auto_thickness_distance_for_resolution(res: str) -> float:
    """Assumes ~1m-scale geometry. User can override in the panel."""
    return _THICKNESS_DISTANCE_PRESETS.get(res, 1.0)


# --- Image creation ----------------------------------------------------------

def create_bake_image(name: str, resolution: int) -> bpy.types.Image:
    """Create (or replace) a bake target image. Masks live in Non-Color space."""
    existing = bpy.data.images.get(name)
    if existing:
        bpy.data.images.remove(existing)

    image = bpy.data.images.new(
        name=name,
        width=resolution,
        height=resolution,
        alpha=False,
        float_buffer=False,
    )
    image.colorspace_settings.name = 'Non-Color'
    return image


# --- Render state save / restore --------------------------------------------

def save_render_state(scene) -> dict:
    """Snapshot every render and bake setting we're going to mutate."""
    state = {
        'engine': scene.render.engine,
    }
    if hasattr(scene, 'cycles'):
        state['cycles_samples'] = scene.cycles.samples
        state['cycles_device'] = scene.cycles.device

    bake = scene.render.bake
    state['bake_use_selected_to_active'] = bake.use_selected_to_active
    state['bake_margin'] = bake.margin
    state['bake_use_clear'] = bake.use_clear

    if scene.world and scene.world.light_settings:
        state['world_ao_distance'] = scene.world.light_settings.distance

    return state


def restore_render_state(scene, state: dict) -> None:
    scene.render.engine = state['engine']

    if 'cycles_samples' in state and hasattr(scene, 'cycles'):
        scene.cycles.samples = state['cycles_samples']
        scene.cycles.device = state['cycles_device']

    bake = scene.render.bake
    bake.use_selected_to_active = state['bake_use_selected_to_active']
    bake.margin = state['bake_margin']
    bake.use_clear = state['bake_use_clear']

    if 'world_ao_distance' in state and scene.world and scene.world.light_settings:
        scene.world.light_settings.distance = state['world_ao_distance']


def configure_for_ao_bake(scene, samples: int, ao_distance: float, margin: int) -> None:
    """Switch the scene to Cycles and dial in AO bake settings."""
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples

    bake = scene.render.bake
    bake.use_selected_to_active = False
    bake.margin = margin
    bake.use_clear = True

    # AO ray distance is taken from world light settings during AO bakes.
    if scene.world and scene.world.light_settings:
        scene.world.light_settings.distance = ao_distance


def configure_for_emit_bake(scene, samples: int, margin: int) -> None:
    """Switch the scene to Cycles for an emission (EMIT) bake.

    Curvature/thickness maps don't bake a dedicated pass — they emit a signal
    from the surface and we bake type='EMIT'. No world ray distance is involved,
    so this is just engine + samples + the shared bake settings.
    """
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples

    bake = scene.render.bake
    bake.use_selected_to_active = False
    bake.margin = margin
    bake.use_clear = True


# --- Disk save ---------------------------------------------------------------

def save_image_to_disk(image: bpy.types.Image, output_path: str) -> str:
    """Save image as 16-bit grayscale PNG. Returns the absolute path written."""
    abs_path = bpy.path.abspath(output_path)
    parent = os.path.dirname(abs_path)
    if parent and not os.path.exists(parent):
        os.makedirs(parent, exist_ok=True)

    settings = bpy.context.scene.render.image_settings
    prev = (settings.file_format, settings.color_depth, settings.color_mode)
    try:
        settings.file_format = 'PNG'
        settings.color_depth = '16'
        settings.color_mode = 'BW'
        image.save_render(abs_path, scene=bpy.context.scene)
    finally:
        settings.file_format = prev[0]
        settings.color_depth = prev[1]
        settings.color_mode = prev[2]

    return abs_path
