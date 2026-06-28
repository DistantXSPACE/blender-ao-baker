"""N-panel in the 3D viewport under the 'Bake' category."""

import bpy
from bpy.types import Panel


class AOBAKER_PT_main(Panel):
    bl_label = "AO Baker"
    bl_idname = "AOBAKER_PT_main"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Bake"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.ao_baker

        col = layout.column(align=True)
        col.prop(settings, "resolution")
        col.prop(settings, "output_dir")

        box = layout.box()
        box.label(text="Advanced", icon='SETTINGS')
        col = box.column(align=True)
        col.prop(settings, "samples")
        col.prop(settings, "ao_distance")
        col.prop(settings, "margin")
        col.prop(settings, "curvature_contrast")

        layout.separator()
        col = layout.column(align=True)
        col.scale_y = 1.5
        col.operator("aobaker.bake_ao", text="Bake AO", icon='RENDER_STILL')
        col.operator("aobaker.bake_curvature", text="Bake Curvature", icon='MESH_ICOSPHERE')


def register():
    bpy.utils.register_class(AOBAKER_PT_main)


def unregister():
    bpy.utils.unregister_class(AOBAKER_PT_main)
