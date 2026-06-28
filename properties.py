"""Scene-attached settings for the AO Baker panel."""

import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    StringProperty,
)
from bpy.types import PropertyGroup


RESOLUTION_ITEMS = [
    ('512',  '512',  '512 x 512 — quick preview bakes'),
    ('1024', '1024', '1024 x 1024 — standard'),
    ('2048', '2048', '2048 x 2048 — high detail'),
    ('4096', '4096', '4096 x 4096 — hero assets'),
]


class AOBakerSettings(PropertyGroup):
    resolution: EnumProperty(
        name="Resolution",
        items=RESOLUTION_ITEMS,
        default='1024',
    )

    output_dir: StringProperty(
        name="Output Folder",
        description=(
            "Folder to save baked maps to. Leave blank to use the default "
            "watched folder from addon preferences"
        ),
        subtype='DIR_PATH',
        default="",
    )

    samples: IntProperty(
        name="Samples",
        description=(
            "Cycles samples for the bake. Set to 0 to auto-scale with resolution "
            "(32 / 64 / 128 / 256 for 512 / 1k / 2k / 4k)"
        ),
        default=0,
        min=0,
        soft_max=512,
    )

    ao_distance: FloatProperty(
        name="AO Distance",
        description=(
            "Maximum ray distance for AO sampling, in Blender units. "
            "Set to 0 to auto-scale with resolution"
        ),
        default=0.0,
        min=0.0,
        soft_max=10.0,
    )

    margin: IntProperty(
        name="Margin",
        description="UV island padding in pixels",
        default=16,
        min=0,
        soft_max=64,
    )

    curvature_contrast: FloatProperty(
        name="Curvature Contrast",
        description=(
            "Contrast of the curvature map. Higher values push convex edges "
            "brighter and cavities darker around mid-grey; lower values give a "
            "softer, flatter result. The default reproduces the previous fixed look"
        ),
        default=0.8,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
    )

    thickness_distance: FloatProperty(
        name="Thickness Distance",
        description=(
            "Maximum inward ray distance for thickness sampling, in Blender units. "
            "Set to 0 to auto-scale with resolution"
        ),
        default=0.0,
        min=0.0,
        soft_max=10.0,
    )


def register():
    bpy.utils.register_class(AOBakerSettings)
    bpy.types.Scene.ao_baker = bpy.props.PointerProperty(type=AOBakerSettings)


def unregister():
    del bpy.types.Scene.ao_baker
    bpy.utils.unregister_class(AOBakerSettings)
