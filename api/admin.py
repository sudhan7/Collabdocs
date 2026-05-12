from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import AuditLog, Comment, Document, DocumentVersion, Tag, Workspace, WorkspaceMember, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username', 'email', 'is_staff']
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Profile', {'fields': ('bio', 'avatar_url')}),
    )


admin.register(Workspace)(admin.ModelAdmin)
admin.register(WorkspaceMember)(admin.ModelAdmin)
admin.register(Document)(admin.ModelAdmin)
admin.register(DocumentVersion)(admin.ModelAdmin)
admin.register(Comment)(admin.ModelAdmin)
admin.register(Tag)(admin.ModelAdmin)
admin.register(AuditLog)(admin.ModelAdmin)
