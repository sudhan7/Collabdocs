from rest_framework.permissions import BasePermission

from .models import WorkspaceMember


def get_member(user, workspace_id):
    return WorkspaceMember.objects.filter(workspace_id=workspace_id, user=user).first()


class IsWorkspaceMember(BasePermission):
    def has_permission(self, request, view):
        workspace_id = view.kwargs.get('workspace_pk') or view.kwargs.get('pk')
        return WorkspaceMember.objects.filter(workspace_id=workspace_id, user=request.user).exists()


class IsWorkspaceAdmin(BasePermission):
    def has_permission(self, request, view):
        workspace_id = view.kwargs.get('workspace_pk') or view.kwargs.get('pk')
        return WorkspaceMember.objects.filter(
            workspace_id=workspace_id, user=request.user, role=WorkspaceMember.Role.ADMIN
        ).exists()


class IsWorkspaceEditorOrAbove(BasePermission):
    def has_permission(self, request, view):
        workspace_id = view.kwargs.get('workspace_pk') or view.kwargs.get('pk')
        return WorkspaceMember.objects.filter(
            workspace_id=workspace_id,
            user=request.user,
            role__in=[WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.EDITOR],
        ).exists()
