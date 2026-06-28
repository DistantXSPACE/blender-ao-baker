"""AO Baker — one-click AO and mask baking for Blender."""

bl_info = {
    "name": "AO Baker",
    "author": "Your Name",
    "version": (0, 1, 0),
    "blender": (4, 5, 0),
    "location": "View3D > Sidebar > Bake",
    "description": "One-click AO and mask baking",
    "category": "Baking",
}

# Expose the package name so submodules can look up preferences reliably.
package = __package__


def get_preferences(context):
    """Return this addon's AddonPreferences regardless of install format."""
    return context.preferences.addons[package].preferences


from . import properties
from . import preferences
from . import operators
from . import ui


def register():
    properties.register()
    preferences.register()
    operators.register()
    ui.register()


def unregister():
    ui.unregister()
    operators.unregister()
    preferences.unregister()
    properties.unregister()