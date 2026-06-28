"""One-click curvature bake operator.

Curvature has no dedicated Cycles bake pass. Instead we drive each material's
surface with an Emission node fed by the Geometry node's Pointiness output and
bake type='EMIT'. All the batch/progress/ESC machinery is inherited from
`AOBAKER_OT_bake_base`; this class only supplies the curvature-specific pieces.
"""

import bpy

from ..core import bake_engine, material_setup
from .bake_base import AOBAKER_OT_bake_base


class AOBAKER_OT_bake_curvature(AOBAKER_OT_bake_base):
    bl_idname = "aobaker.bake_curvature"
    bl_label = "Bake Curvature"
    bl_description = (
        "Bake a curvature (convexity/cavity) map for the selected mesh objects"
    )

    MAP_LABEL = "Curvature"
    MAP_SUFFIX = "Curvature"
    BAKE_TYPE = 'EMIT'

    def _configure_scene(self, context, scene, settings, samples):
        # Emission bake — no AO ray distance involved.
        bake_engine.configure_for_emit_bake(scene, samples, settings.margin)

    def _setup_bake_material(self, obj, image):
        contrast = getattr(self._settings, "curvature_contrast", None)
        return material_setup.setup_curvature_target(obj, image, contrast=contrast)

    def _teardown_bake_material(self, obj, state):
        material_setup.teardown_curvature_target(obj, state)


def register():
    bpy.utils.register_class(AOBAKER_OT_bake_curvature)


def unregister():
    bpy.utils.unregister_class(AOBAKER_OT_bake_curvature)
