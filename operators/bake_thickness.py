"""One-click thickness bake operator.

Thickness has no dedicated Cycles bake pass. We temporarily drive each
material's surface with an Emission shader fed by an inward Ambient Occlusion
signal, then bake type='EMIT'. Batch/progress/ESC behavior is inherited from
`AOBAKER_OT_bake_base`.
"""

import bpy

from ..core import bake_engine, material_setup
from .bake_base import AOBAKER_OT_bake_base


class AOBAKER_OT_bake_thickness(AOBAKER_OT_bake_base):
    bl_idname = "aobaker.bake_thickness"
    bl_label = "Bake Thickness"
    bl_description = "Bake a thickness map for the selected mesh objects"

    MAP_LABEL = "Thickness"
    MAP_SUFFIX = "Thickness"
    BAKE_TYPE = 'EMIT'

    def _configure_scene(self, context, scene, settings, samples):
        # Emission bake - no AO world distance involved.
        bake_engine.configure_for_emit_bake(scene, samples, settings.margin)

    def _setup_bake_material(self, obj, image):
        distance = (
            self._settings.thickness_distance
            if self._settings.thickness_distance > 0
            else bake_engine.auto_thickness_distance_for_resolution(
                self._settings.resolution
            )
        )
        return material_setup.setup_thickness_target(obj, image, distance=distance)

    def _teardown_bake_material(self, obj, state):
        material_setup.teardown_thickness_target(obj, state)


def register():
    bpy.utils.register_class(AOBAKER_OT_bake_thickness)


def unregister():
    bpy.utils.unregister_class(AOBAKER_OT_bake_thickness)
