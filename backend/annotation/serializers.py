import json
from hashlib import sha256

from django.contrib.auth import get_user_model
from rest_framework import serializers
from image.models import Image
from image.serializers import ImageCategorySerializer, DataSetSerializer
from .models import AnnotatorProfile, AnnotationTask, UserTask, AnnotationTemplate

User = get_user_model()

class AnnotatorProfileSerializer(serializers.ModelSerializer):

    username = serializers.CharField(source="user.username", read_only=True)
    datasets = DataSetSerializer(many=True, read_only=True)
    categories = ImageCategorySerializer(many=True, read_only=True)

    class Meta:
        model = AnnotatorProfile
        fields = [
            "user",
            "username",
            "has_task",           # 布尔/数字状态，按你的模型定义
            "completed_tasks",
            "timeout_tasks",
            "failed_photos",
            "datasets",
            "categories",
        ]
        read_only_fields = fields


class AnnotationTaskSerializer(serializers.ModelSerializer):
    dataset = serializers.SerializerMethodField()
    category = serializers.SerializerMethodField()
    creator = serializers.SerializerMethodField()
    template_version = serializers.SerializerMethodField()

    class Meta:
        model = AnnotationTask
        fields = [
            "id", "name", "description",
            "dataset", "category", "image_count", "annotator_count",
            "status", "sample_type", "template_version", "batch_config",
            "parent_task_id", "round_number",
            "deadline", "creator",
            "created_at",
        ]
        read_only_fields = fields

    def get_template_version(self, obj):
        if obj.template_snapshot is None:
            return None
        snapshot = json.dumps(obj.template_snapshot, sort_keys=True, ensure_ascii=False)
        return sha256(snapshot.encode()).hexdigest()

    def get_dataset(self, obj):
        ds = obj.dataset
        return {"id": ds.id, "name": getattr(ds, "name", str(ds))} if ds else None

    def get_category(self, obj):
        cat = obj.category
        return {"id": cat.id, "name": getattr(cat, "name", str(cat))} if cat else None

    def get_creator(self, obj):
        if obj.creator:
            return {"id": obj.creator.id, "username": getattr(obj.creator, "username", "")}
        return None


class UserTaskSerializer(serializers.ModelSerializer):
     # 只返回主键，明确用 *_id 字段，避免额外 JOIN
    task_id = serializers.IntegerField(read_only=True)
    user = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = UserTask
        fields = ["id", "task_id", "user", "status", "assigned_at", "is_excluded", "exclude_reason"]
        read_only_fields = fields

    def get_user(self, obj):
        # 优先用 annotate 的 username，兜底用关联对象
        username = getattr(getattr(obj, "user", None), "username", None)
        return {
            "id": obj.user_id,
            "username": username,
        }


class UserTaskSelfSerializer(serializers.ModelSerializer):
    # 把 AnnotationTask 相关信息集中在一个字典中返回
    task = serializers.SerializerMethodField()

    class Meta:
        model = UserTask
        fields = [
            "id",            # UserTask id
            "status",        # UserTask 状态
            "assigned_at",   # 分配时间
            "task",          # AnnotationTask 汇总字典
        ]

    def get_task(self, obj):
        t = obj.task
        ds = getattr(t, "dataset", None)
        cat = getattr(t, "category", None)
        return {
            "id": t.id,
            "name": t.name,
            "description": t.description,
            "sample_type": t.sample_type,
            "parent_task_id": t.parent_task_id,
            "round_number": t.round_number,
            "dataset": {
                "id": ds.id if ds else None,
                "name": getattr(ds, "name", None) if ds else None,
            },
            "category": {
                "id": cat.id if cat else None,
                "name": getattr(cat, "name", None) if cat else None,
            },
        }


class AnnotationTemplateSerializer(serializers.ModelSerializer):
    dataset_id = serializers.IntegerField(source="dataset.id", read_only=True)
    
    class Meta:
        model = AnnotationTemplate
        fields = [
            "id",
            "dataset_id",
            "annotation_type",
            "question",
            "options",
            "config",
        ]
        read_only_fields = fields


class ImageCurrentUserTaskSerializer(serializers.ModelSerializer):

    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Image
        fields = ["id", "original_name", "file_url", "size_bytes", "image_format", "width", "height", "metadata"]

    def get_file_url(self, obj):
        if not obj.file:
            return None
        request = self.context.get("request")
        url = obj.file.url
        return request.build_absolute_uri(url) if request else url
