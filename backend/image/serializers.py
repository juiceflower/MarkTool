from rest_framework import serializers
from .models import Image, ImageCategory, ImageSource, DataSet
from .models import ImageCrawlInfo, ImageEXIF, ImagePreprocessInfoHW
from .models import BulkUploadJob

class ImageCategorySerializer(serializers.ModelSerializer):

    class Meta:
        model = ImageCategory
        fields = ["id", "name", "slug"]
        read_only_fields = fields


class ImageSourceSerializer(serializers.ModelSerializer):

    class Meta:
        model = ImageSource
        fields = ["id", "name", "url", "slug"]
        read_only_fields = fields


class DataSetSerializer(serializers.ModelSerializer):

    creator = serializers.SerializerMethodField(read_only=True)
    image_count = serializers.SerializerMethodField(read_only=True)
    template_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = DataSet
        fields = ["id", "name", "description", "slug", "created_at", "creator", "image_count", "template_count"]
        read_only_fields = fields

    def get_creator(self, obj):
        u = getattr(obj, "creator", None)
        if not u:
            return None

        return {"id": u.id, "username": getattr(u, "username", None)}

    def get_image_count(self, obj):
        return getattr(obj, "annotated_image_count", None) if hasattr(obj, "annotated_image_count") else obj.images.count()

    def get_template_count(self, obj):
        if hasattr(obj, "annotated_template_count"):
            return obj.annotated_template_count
        return obj.annotation_templates.filter(is_active=True).count()


class ImageCrawlInfoSerializer(serializers.ModelSerializer):

    class Meta:
        model = ImageCrawlInfo
        fields = [
            "image_id",
            "original_url",
            "download_url",
            "title",
            "views",
            "downloads",
            "tags",
            "crawled_at",
        ]
        read_only_fields = fields


class ImageEXIFSerializer(serializers.ModelSerializer):
    image_id = serializers.IntegerField(source="image.id", read_only=True)

    class Meta:
        model = ImageEXIF
        fields = ["image_id", "camera", "iso", "shutter_speed", "lens"]
        read_only_fields = fields


class ImagePreprocessInfoHWSerializer(serializers.ModelSerializer):
    image_id = serializers.IntegerField(source="image.id", read_only=True)

    class Meta:
        model = ImagePreprocessInfoHW
        fields = ["image_id", "exposure", "dynamic_range", "contrast", "semantics"]
        read_only_fields = fields


class ImageSerializer(serializers.ModelSerializer):

    file_url = serializers.SerializerMethodField(read_only=True)
    uploader = serializers.SerializerMethodField(read_only=True)
    category = ImageCategorySerializer(read_only=True)
    source = ImageSourceSerializer(read_only=True)
    datasets = DataSetSerializer(many=True, read_only=True)

    class Meta:
        model = Image

        fields = [
            "id",
            "file_url",
            "original_name",
            "size_bytes",
            "image_format",
            "width",
            "height",
            "uploaded_at",
            "uploader",   # 返回 {id, username}
            "category",   # 返回 {id, name, slug}
            "source",     # 返回 {id, name, slug, url}
            "datasets",
            "metadata",
        ]

        read_only_fields = fields

    def get_file_url(self, obj):
        if not obj.file:
            return None
        request = self.context.get("request")
        url = obj.file.url
        return request.build_absolute_uri(url) if request else url

    def get_uploader(self, obj):
        u = getattr(obj, "uploader", None)
        if not u:
            return None
        # 只返回最常用的两项；需要更多可以自行扩展
        return {"id": u.id, "username": getattr(u, "username", None)}


class BulkUploadJobSerializer(serializers.ModelSerializer):
    
    uploader = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = BulkUploadJob
        fields = [
            "id", "status", "message",
            "total_files", "processed_files",
            "created_count", "failed_count",
            "created_at", "started_at", "finished_at",
            "uploader",
        ]

    def get_uploader(self, obj):
        u = getattr(obj, "uploader", None)
        if not u:
            return None
        # 只返回最常用的两项；需要更多可以自行扩展
        return {"id": u.id, "username": getattr(u, "username", None)}