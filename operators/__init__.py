from . import bake_ao
from . import bake_curvature
from . import bake_thickness


def register():
    bake_ao.register()
    bake_curvature.register()
    bake_thickness.register()


def unregister():
    bake_thickness.unregister()
    bake_curvature.unregister()
    bake_ao.unregister()
