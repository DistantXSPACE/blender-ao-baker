"""One-click AO bake operator.

All the batch/progress/ESC machinery lives in `AOBAKER_OT_bake_base`; this class
only supplies the AO-specific pieces: how the scene is configured for an AO pass,
the AO material wiring, and the bake pass type.
"""

import bpy

from ..core import bake_engine, material_setup
from .bake_base import AOBAKER_OT_bake_base


class AOBAKER_OT_bake_ao(AOBAKER_OT_bake_base):
    bl_idname = "aobaker.bake_ao"
    bl_label = "Bake AO"
    bl_description = "Bake ambient occlusion for the selected mesh objects"

    MAP_LABEL = "AO"
    MAP_SUFFIX = "AO"
    BAKE_TYPE = 'AO'

    def _configure_scene(self, context, scene, settings, samples):
        ao_distance = (
            settings.ao_distance
            if settings.ao_distance > 0
            else bake_engine.auto_ao_distance_for_resolution(settings.resolution)
        )
        bake_engine.configure_for_ao_bake(scene, samples, ao_distance, settings.margin)

    def _setup_bake_material(self, obj, image):
        return material_setup.setup_bake_target(obj, image)

    def _teardown_bake_material(self, obj, state):
        material_setup.teardown_bake_target(obj, state)


def register():
    bpy.utils.register_class(AOBAKER_OT_bake_ao)


def unregister():
    bpy.utils.unregister_class(AOBAKER_OT_bake_ao)
