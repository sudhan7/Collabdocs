from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers

from .models import (
    AuditLog, Comment, Document, DocumentVersion,
    Tag, Workspace, WorkspaceMember,
)

User = get_user_model()


# ── User ──────────────────────────────────────────────────────────────────────

class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password', 'password_confirm', 'bio', 'avatar_url']

    def validate(self, data):
        if data['password'] != data.pop('password_confirm'):
            raise serializers.ValidationError({'password_confirm': 'Passwords do not match.'})
        return data

    def create(self, validated_data):
        password = validated_data.pop('password')
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class UserSerializer(serializers.ModelSerializer):
    workspace_count = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'bio', 'avatar_url', 'date_joined', 'workspace_count']
        read_only_fields = ['id', 'date_joined']

    def get_workspace_count(self, obj):
        return obj.workspace_memberships.count()


# ── Workspace ──────────────────────────────────────────────────────────────────

class WorkspaceSerializer(serializers.ModelSerializer):
    owner_username = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Workspace
        fields = [
            'id', 'name', 'description', 'owner', 'owner_username',
            'is_active', 'created_at', 'updated_at', 'member_count',
        ]
        read_only_fields = ['id', 'owner', 'created_at', 'updated_at']

    def get_owner_username(self, obj):
        return obj.owner.username

    def get_member_count(self, obj):
        return obj.members.count()

    def validate_name(self, value):
        if len(value.strip()) < 3:
            raise serializers.ValidationError('Workspace name must be at least 3 characters.')
        return value.strip()


class WorkspaceMemberSerializer(serializers.ModelSerializer):
    username = serializers.SerializerMethodField()
    email = serializers.SerializerMethodField()

    class Meta:
        model = WorkspaceMember
        fields = ['id', 'workspace', 'user', 'username', 'email', 'role', 'joined_at']
        read_only_fields = ['id', 'workspace', 'joined_at']

    def get_username(self, obj):
        return obj.user.username

    def get_email(self, obj):
        return obj.user.email


# ── Tag ───────────────────────────────────────────────────────────────────────

class TagSerializer(serializers.ModelSerializer):
    document_count = serializers.SerializerMethodField()

    class Meta:
        model = Tag
        fields = ['id', 'name', 'created_at', 'document_count']
        read_only_fields = ['id', 'created_at']

    def get_document_count(self, obj):
        return obj.documents.count()

    def validate_name(self, value):
        return value.lower().strip()


# ── Document ───────────────────────────────────────────────────────────────────

class DocumentVersionSerializer(serializers.ModelSerializer):
    changed_by_username = serializers.SerializerMethodField()

    class Meta:
        model = DocumentVersion
        fields = ['id', 'document', 'version_number', 'content', 'changed_by', 'changed_by_username', 'created_at']
        read_only_fields = ['id', 'document', 'version_number', 'changed_by', 'created_at']

    def get_changed_by_username(self, obj):
        return obj.changed_by.username


class DocumentSerializer(serializers.ModelSerializer):
    created_by_username = serializers.SerializerMethodField()
    tags = TagSerializer(many=True, read_only=True)
    tag_ids = serializers.PrimaryKeyRelatedField(
        queryset=Tag.objects.all(), many=True, write_only=True, required=False, source='tags'
    )
    version_count = serializers.SerializerMethodField()
    comment_count = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            'id', 'title', 'content', 'workspace', 'created_by', 'created_by_username',
            'status', 'tags', 'tag_ids', 'version_count', 'comment_count',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_by', 'created_at', 'updated_at']

    def get_created_by_username(self, obj):
        return obj.created_by.username

    def get_version_count(self, obj):
        return obj.versions.count()

    def get_comment_count(self, obj):
        return obj.comments.count()

    def validate_title(self, value):
        if len(value.strip()) < 3:
            raise serializers.ValidationError('Title must be at least 3 characters.')
        return value.strip()

    def create(self, validated_data):
        tags = validated_data.pop('tags', [])
        with transaction.atomic():
            document = Document.objects.create(**validated_data)
            if tags:
                document.tags.set(tags)
            version_number = document.versions.count() + 1
            DocumentVersion.objects.create(
                document=document,
                version_number=version_number,
                content=document.content,
                changed_by=document.created_by,
            )
        return document

    def update(self, instance, validated_data):
        tags = validated_data.pop('tags', None)
        with transaction.atomic():
            for attr, value in validated_data.items():
                setattr(instance, attr, value)
            instance.save()
            if tags is not None:
                instance.tags.set(tags)
            version_number = instance.versions.count() + 1
            DocumentVersion.objects.create(
                document=instance,
                version_number=version_number,
                content=instance.content,
                changed_by=self.context['request'].user,
            )
        return instance


# ── Comment ───────────────────────────────────────────────────────────────────

class CommentSerializer(serializers.ModelSerializer):
    author_username = serializers.SerializerMethodField()
    replies = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = [
            'id', 'document', 'author', 'author_username', 'content',
            'parent', 'replies', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'author', 'created_at', 'updated_at']

    def get_author_username(self, obj):
        return obj.author.username

    def get_replies(self, obj):
        if obj.parent is None:
            qs = obj.replies.select_related('author').all()
            return CommentSerializer(qs, many=True, context=self.context).data
        return []

    def validate_content(self, value):
        if len(value.strip()) == 0:
            raise serializers.ValidationError('Comment content cannot be empty.')
        return value.strip()


# ── AuditLog ──────────────────────────────────────────────────────────────────

class AuditLogSerializer(serializers.ModelSerializer):
    actor_username = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = ['id', 'actor', 'actor_username', 'action', 'model_name', 'object_id', 'extra', 'created_at']
        read_only_fields = fields

    def get_actor_username(self, obj):
        return obj.actor.username if obj.actor else None
