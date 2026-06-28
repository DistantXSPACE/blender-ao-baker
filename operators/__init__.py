from . import bake_ao
from . import bake_curvature


def register():
    bake_ao.register()
    bake_curvature.register()


def unregister():
    bake_curvature.unregister()
    bake_ao.unregister()
