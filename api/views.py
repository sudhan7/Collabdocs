from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from .models import AuditLog, Comment, Document, DocumentVersion, Tag, Workspace, WorkspaceMember
from .serializers import (
    AuditLogSerializer,
    CommentSerializer,
    DocumentSerializer,
    DocumentVersionSerializer,
    TagSerializer,
    UserRegistrationSerializer,
    UserSerializer,
    WorkspaceMemberSerializer,
    WorkspaceSerializer,
)

User = get_user_model()


# ── Users ──────────────────────────────────────────────────────────────────────

class UserViewSet(viewsets.GenericViewSet):
    queryset = User.objects.all()
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['post'], permission_classes=[AllowAny], url_path='register')
    def register(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                'user': UserSerializer(user).data,
                'tokens': {
                    'refresh': str(refresh),
                    'access': str(refresh.access_token),
                },
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=['get', 'patch'], url_path='me')
    def me(self, request):
        if request.method == 'GET':
            return Response(UserSerializer(request.user).data)
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


# ── Workspaces ─────────────────────────────────────────────────────────────────

class WorkspaceViewSet(viewsets.ModelViewSet):
    serializer_class = WorkspaceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            Workspace.objects.filter(members__user=self.request.user, is_active=True)
            .select_related('owner')
            .annotate(member_count_ann=Count('members', distinct=True))
            .distinct()
        )

    def perform_create(self, serializer):
        with transaction.atomic():
            workspace = serializer.save(owner=self.request.user)
            WorkspaceMember.objects.create(
                workspace=workspace,
                user=self.request.user,
                role=WorkspaceMember.Role.ADMIN,
            )
            AuditLog.objects.create(
                actor=self.request.user,
                action='created',
                model_name='Workspace',
                object_id=str(workspace.id),
                extra={'name': workspace.name},
            )

    def destroy(self, request, *args, **kwargs):
        workspace = self.get_object()
        if workspace.owner != request.user:
            return Response({'error': 'Only the owner can delete this workspace.'}, status=status.HTTP_403_FORBIDDEN)
        workspace.is_active = False
        workspace.save()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['get'], url_path='members')
    def list_members(self, request, pk=None):
        workspace = self.get_object()
        members = workspace.members.select_related('user').all()
        serializer = WorkspaceMemberSerializer(members, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], url_path='members/add')
    def add_member(self, request, pk=None):
        workspace = self.get_object()
        if workspace.owner != request.user:
            member = WorkspaceMember.objects.filter(
                workspace=workspace, user=request.user, role=WorkspaceMember.Role.ADMIN
            ).first()
            if not member:
                return Response({'error': 'Only admins can add members.'}, status=status.HTTP_403_FORBIDDEN)

        user_id = request.data.get('user_id')
        role = request.data.get('role', WorkspaceMember.Role.VIEWER)

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({'error': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        try:
            member = WorkspaceMember.objects.create(workspace=workspace, user=user, role=role)
        except IntegrityError:
            return Response({'error': 'User is already a member of this workspace.'}, status=status.HTTP_409_CONFLICT)

        return Response(WorkspaceMemberSerializer(member).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['delete'], url_path='members/remove')
    def remove_member(self, request, pk=None):
        workspace = self.get_object()
        user_id = request.data.get('user_id')
        if not user_id:
            return Response({'error': 'user_id is required.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            deleted, _ = WorkspaceMember.objects.filter(workspace=workspace, user_id=user_id).delete()
        except Exception:
            return Response({'error': 'Invalid user_id.'}, status=status.HTTP_400_BAD_REQUEST)
        if not deleted:
            return Response({'error': 'Member not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['get'], url_path='stats')
    def stats(self, request, pk=None):
        workspace = self.get_object()
        data = workspace.documents.aggregate(
            total_documents=Count('id'),
            published=Count('id', filter=Q(status=Document.Status.PUBLISHED)),
            drafts=Count('id', filter=Q(status=Document.Status.DRAFT)),
            archived=Count('id', filter=Q(status=Document.Status.ARCHIVED)),
        )
        data['total_members'] = workspace.members.count()
        return Response(data)


# ── Documents ──────────────────────────────────────────────────────────────────

class DocumentViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        workspace_ids = WorkspaceMember.objects.filter(user=user).values_list('workspace_id', flat=True)
        qs = (
            Document.objects.filter(workspace_id__in=workspace_ids)
            .select_related('created_by', 'workspace')
            .prefetch_related('tags')
        )

        # Filtering
        params = self.request.query_params
        workspace = params.get('workspace')
        if workspace:
            qs = qs.filter(workspace_id=workspace)

        status_filter = params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)

        tag = params.get('tag')
        if tag:
            qs = qs.filter(tags__name__icontains=tag)

        search = params.get('search')
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(content__icontains=search))

        created_after = params.get('created_after')
        if created_after:
            qs = qs.filter(created_at__gte=created_after)

        created_before = params.get('created_before')
        if created_before:
            qs = qs.filter(created_at__lte=created_before)

        return qs.distinct()

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=['get'], url_path='versions')
    def versions(self, request, pk=None):
        document = self.get_object()
        versions = document.versions.select_related('changed_by').all()
        serializer = DocumentVersionSerializer(versions, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'], url_path='summary')
    def summary(self, request, pk=None):
        document = self.get_object()
        data = {
            'id': str(document.id),
            'title': document.title,
            'status': document.status,
            'version_count': document.versions.count(),
            'comment_count': document.comments.count(),
            'tag_names': list(document.tags.values_list('name', flat=True)),
            'created_by': document.created_by.username,
            'created_at': document.created_at,
            'updated_at': document.updated_at,
        }
        return Response(data)

    @action(detail=True, methods=['post', 'delete'], url_path='tags')
    def manage_tags(self, request, pk=None):
        document = self.get_object()
        tag_ids = request.data.get('tag_ids', [])
        tags = Tag.objects.filter(id__in=tag_ids)

        if request.method == 'POST':
            document.tags.add(*tags)
            return Response({'message': 'Tags added.', 'tags': TagSerializer(document.tags.all(), many=True).data})

        document.tags.remove(*tags)
        return Response({'message': 'Tags removed.', 'tags': TagSerializer(document.tags.all(), many=True).data})


# ── Comments ───────────────────────────────────────────────────────────────────

class CommentViewSet(viewsets.ModelViewSet):
    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        workspace_ids = WorkspaceMember.objects.filter(user=user).values_list('workspace_id', flat=True)
        qs = (
            Comment.objects.filter(document__workspace_id__in=workspace_ids)
            .select_related('author', 'document')
            .filter(parent__isnull=True)
        )

        document_id = self.request.query_params.get('document')
        if document_id:
            qs = qs.filter(document_id=document_id)

        return qs

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    def update(self, request, *args, **kwargs):
        comment = self.get_object()
        if comment.author != request.user:
            return Response({'error': 'You can only edit your own comments.'}, status=status.HTTP_403_FORBIDDEN)
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        comment = self.get_object()
        if comment.author != request.user:
            return Response({'error': 'You can only delete your own comments.'}, status=status.HTTP_403_FORBIDDEN)
        return super().destroy(request, *args, **kwargs)


# ── Tags ───────────────────────────────────────────────────────────────────────

class TagViewSet(viewsets.ModelViewSet):
    serializer_class = TagSerializer
    permission_classes = [IsAuthenticated]
    queryset = Tag.objects.annotate(document_count_ann=Count('documents', distinct=True))

    @action(detail=True, methods=['get'], url_path='documents')
    def documents(self, request, pk=None):
        tag = self.get_object()
        docs = Document.objects.filter(tags=tag).select_related('created_by', 'workspace')
        serializer = DocumentSerializer(docs, many=True, context={'request': request})
        return Response(serializer.data)


# ── AuditLogs ─────────────────────────────────────────────────────────────────

class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = AuditLog.objects.select_related('actor').all()

        model = self.request.query_params.get('model_name')
        if model:
            qs = qs.filter(model_name__icontains=model)

        action_filter = self.request.query_params.get('action')
        if action_filter:
            qs = qs.filter(action=action_filter)

        actor = self.request.query_params.get('actor')
        if actor:
            qs = qs.filter(actor__username__icontains=actor)

        return qs
