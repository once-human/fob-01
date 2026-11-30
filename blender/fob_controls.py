"""FOB-01 live controls: a sidebar tab (N > FOB-01) and keys 1-4 in the 3D viewport.

1  Case            the empty case
2  Case + watch    the watch inside, eyes on
3  Parts           the two shells pulled apart, NFC tag and watch between them
4  Back            flips it to the TAP mark, serial and revision

Everything is driven by three numbers on the "FOB-01" empty (explode, watch, back),
so the same states also work by dragging those sliders, even with scripts disabled.
This text block registers itself when the file opens (Blender asks to allow scripts once).
"""
import bpy

RIG = "FOB-01"
VIEWS = {
    "case":   dict(explode=0.0, watch=0.0, back=0.0),
    "watch":  dict(explode=0.0, watch=1.0, back=0.0),
    "layers": dict(explode=1.0, watch=1.0, back=0.0),
    "back":   dict(explode=0.0, watch=1.0, back=1.0),
}
EASE = 0.14          # share of the remaining distance covered per tick (60 ticks/s)
_target = {}


def _rig():
    return bpy.data.objects.get(RIG)


def _redraw():
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type in {"VIEW_3D", "PROPERTIES"}:
                area.tag_redraw()


def _tick():
    rig = _rig()
    if rig is None or not _target:
        return None
    moving = False
    for key, goal in _target.items():
        cur = float(rig.get(key, 0.0))
        if key == "watch":
            new = goal                                   # watch shows/hides at once
        else:
            new = cur + (goal - cur) * EASE
            if abs(goal - new) < 1e-3:
                new = goal
            else:
                moving = True
        if new != cur:
            rig[key] = new
    rig.update_tag()
    _redraw()
    if not moving:
        _target.clear()
        return None
    return 1 / 60


class FOB_OT_view(bpy.types.Operator):
    bl_idname = "fob.view"
    bl_label = "FOB-01 view"
    bl_description = "Ease FOB-01 into this view"
    view: bpy.props.EnumProperty(items=[
        ("case", "Case", "The case on its own"),
        ("watch", "Case + watch", "The watch inside, eyes on"),
        ("layers", "Parts", "The two shells pulled apart, NFC tag and watch between them"),
        ("back", "Back", "Flip to the back"),
    ])

    def execute(self, context):
        if _rig() is None:
            self.report({"WARNING"}, f'No "{RIG}" object in this file')
            return {"CANCELLED"}
        _target.clear()
        _target.update(VIEWS[self.view])
        if not bpy.app.timers.is_registered(_tick):
            bpy.app.timers.register(_tick, first_interval=0.0)
        return {"FINISHED"}


class FOB_PT_panel(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "FOB-01"
    bl_label = "FOB-01 rev F"

    def draw(self, context):
        lay = self.layout
        col = lay.column(align=True)
        col.scale_y = 1.6
        for key, label in (("case", "1  Case"), ("watch", "2  Case + watch"),
                           ("layers", "3  Parts"), ("back", "4  Back")):
            col.operator("fob.view", text=label).view = key
        lay.separator()
        row = lay.row(align=True)
        row.scale_y = 1.4
        playing = context.screen.is_animation_playing
        row.operator("screen.animation_play", text="Pause orbit" if playing else "Play orbit",
                     icon="PAUSE" if playing else "PLAY")
        rig = _rig()
        if rig is not None:
            box = lay.box()
            box.label(text="Sliders (work without scripts too)")
            for key in ("explode", "watch", "back"):
                box.prop(rig, f'["{key}"]', text=key.capitalize(), slider=True)


_classes = (FOB_OT_view, FOB_PT_panel)
_keymaps = []


def register():
    for cls in _classes:
        old = getattr(bpy.types, cls.__name__, None)
        if old is not None:
            try:
                bpy.utils.unregister_class(old)
            except RuntimeError:
                pass
        bpy.utils.register_class(cls)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc is None:
        return
    for km_name, space in (("Object Mode", "EMPTY"), ("3D View", "VIEW_3D")):
        km = kc.keymaps.new(name=km_name, space_type=space)
        for key, view in (("ONE", "case"), ("TWO", "watch"), ("THREE", "layers"), ("FOUR", "back")):
            kmi = km.keymap_items.new("fob.view", key, "PRESS")
            kmi.properties.view = view
            _keymaps.append((km, kmi))


def unregister():
    for km, kmi in _keymaps:
        km.keymap_items.remove(kmi)
    _keymaps.clear()
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
