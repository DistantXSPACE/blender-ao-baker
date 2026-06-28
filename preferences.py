"""Addon-level preferences (persist across scenes)."""

import bpy
from bpy.props import StringProperty
from bpy.types import AddonPreferences


class AOBakerPreferences(AddonPreferences):
    # For extension installs this is the full bl_ext.<repo>.<id> path,
    # which is exactly what __package__ resolves to at the addon root.
    bl_idname = __package__

    default_output_dir: StringProperty(
        name="Default Output Folder",
        description=(
            "Watched folder for baked maps — e.g. a Substance Painter "
            "project's textures folder. Used when the per-scene output "
            "folder is blank"
        ),
        subtype='DIR_PATH',
        default="//bakes/",
    )

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "default_output_dir")
        layout.label(
            text="Tip: point this at a folder Substance Painter is watching for live round-trips.",
            icon='INFO',
        )


def register():
    bpy.utils.register_class(AOBakerPreferences)


def unregister():
    bpy.utils.unregister_class(AOBakerPreferences)
