"""Run once per Blender session. State is stored on each scene."""
import bpy

class DESIGN_OT_turn(bpy.types.Operator):
    bl_idname = "design.turn"
    bl_label = "Set contributor"
    bl_options = {'UNDO'}
    mode: bpy.props.StringProperty()

    def execute(self, context):
        s = context.scene
        if self.mode not in ('Human','Shared','Assistant'):
            return {'CANCELLED'}
        for k in ('design_brief','design_keep','design_log'):
            if k not in s:
                s[k] = ''
        s['design_turn'] = self.mode
        return {'FINISHED'}

class DESIGN_PT_turn(bpy.types.Panel):
    bl_label = "Contributor"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Co-Design"

    def draw(self, context):
        s = context.scene
        mode = s.get('design_turn','Human')
        layout = self.layout
        row = layout.row(align=True)
        for m in ('Human','Shared','Assistant'):
            row.operator('design.turn', text=m, depress=m==mode).mode=m
        layout.label(text={'Human':'You edit. AI reviews only.', 'Shared':'AI proposes. You approve.', 'Assistant':'AI takes one scoped turn.'}.get(mode,'Review only'))
        if 'design_brief' in s:
            layout.prop(s,'["design_brief"]',text='Next edit')
            layout.prop(s,'["design_keep"]',text='Keep')
            for line in s.get('design_log','').splitlines()[-3:]:
                layout.label(text=line)
        else:
            layout.label(text='Choose a turn to add a brief.')
        layout.label(text='Send the handoff in chat.')

for cls in (DESIGN_OT_turn, DESIGN_PT_turn):
    old = getattr(bpy.types,cls.__name__,None)
    if old:
        bpy.utils.unregister_class(old)
    bpy.utils.register_class(cls)
