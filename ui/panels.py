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

        # Shared — applies to every map type.
        col = box.column(align=True)
        col.label(text="General")
        col.prop(settings, "samples")
        col.prop(settings, "margin")

        # Ambient Occlusion only.
        col = box.column(align=True)
        col.label(text="Ambient Occlusion", icon='SHADING_RENDERED')
        col.prop(settings, "ao_distance")

        # Curvature only.
        col = box.column(align=True)
        col.label(text="Curvature", icon='MESH_ICOSPHERE')
        col.prop(settings, "curvature_contrast")

        # Thickness only.
        col = box.column(align=True)
        col.label(text="Thickness", icon='MOD_SOLIDIFY')
        col.prop(settings, "thickness_distance")

        layout.separator()
        col = layout.column(align=True)
        col.scale_y = 1.5
        col.operator("aobaker.bake_ao", text="Bake AO", icon='RENDER_STILL')
        col.operator("aobaker.bake_curvature", text="Bake Curvature", icon='MESH_ICOSPHERE')
        col.operator("aobaker.bake_thickness", text="Bake Thickness", icon='MOD_SOLIDIFY')


def register():
    bpy.utils.register_class(AOBAKER_PT_main)


def unregister():
    bpy.utils.unregister_class(AOBAKER_PT_main)
