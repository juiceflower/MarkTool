from django.db import models
from django.contrib.auth import get_user_model
from django.conf import settings
from django.utils import timezone
from PIL import Image as PILImage
from uuid import uuid4
import os

# Create your models here.

User = get_user_model()

class ImageCategory(models.Model):
    """
    图片分类表
    """
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, unique=True, verbose_name="分类名")
    slug = models.SlugField(max_length=120, unique=True, verbose_name="分类标识")

    class Meta:
        
        verbose_name = "图片分类"
        verbose_name_plural = "图片分类"

    
    def __str__(self):
        return self.name



class ImageSource(models.Model):
    """
    图片来源表
    """
    id = models.AutoField(primary_key=True)  # 主键 ID，Django 会自动生成，可以省略
    name = models.CharField(max_length=100, unique=True, verbose_name="来源名称")
    slug = models.SlugField(max_length=120, unique=True, verbose_name="来源标识")
    url = models.URLField(max_length=255, verbose_name="来源URL", blank=True, null=True)

    class Meta:
        verbose_name = "图片来源"
        verbose_name_plural = "图片来源"

    def __str__(self):
        return self.name

class DataSet(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, unique=True, verbose_name="名称")
    slug = models.SlugField(max_length=255, unique=True, blank=True, verbose_name="Slug")
    description = models.TextField(null=True, blank=True, verbose_name="描述")
    creator = models.ForeignKey(
        User,
        on_delete = models.SET_NULL,
        null = True,
        blank = True,
        related_name="created_datasets",
        verbose_name="创建者"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")

    class Meta:
        verbose_name = "数据集"
        verbose_name_plural = "数据集"

    def __str__(self):
        return self.name



def image_upload_to(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"images/{uuid4().hex}{ext}"

class Image(models.Model):
    """
    图片表：
    - 主键ID：默认 id（AutoField），无需额外声明
    - 存储路径：使用 ImageField（数据库存相对路径，文件存磁盘）
    - 上传者信息：外键到 User
    - 原始文件名 / 文件大小 / 图片格式（如 JPEG/PNG/WebP）
    - 分辨率：宽/高
    - 上传时间
    - 分类外键、来源外键
    """
    id = models.AutoField(primary_key=True)
    file = models.ImageField(upload_to=image_upload_to, verbose_name="存储路径")

    uploader = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="images", verbose_name="上传者"
    )

    original_name = models.CharField(max_length=255, null=True, blank=True, verbose_name="原始文件名")
    size_bytes    = models.PositiveIntegerField( null=True, blank=True, verbose_name="文件大小（字节）")
    image_format  = models.CharField(max_length=20, null=True, blank=True, verbose_name="图片格式")  # 如: JPEG/PNG/WEBP

    width  = models.PositiveIntegerField(null=True, blank=True, verbose_name="分辨率-宽")
    height = models.PositiveIntegerField(null=True, blank=True, verbose_name="分辨率-高")

    uploaded_at = models.DateTimeField(default=timezone.now, null=True, blank=True, verbose_name="上传时间")

    category = models.ForeignKey(
        ImageCategory, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="images", verbose_name="分类"
    )
    source = models.ForeignKey(
        ImageSource, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="images", verbose_name="来源"
    )
    datasets = models.ManyToManyField(DataSet, blank=True, related_name="images", verbose_name="所属数据集")

    metadata = models.JSONField(default=dict, blank=True, null=True, verbose_name="自定义元数据")
    checksum_sha256 = models.CharField(max_length=64, unique=True, null=True, blank=True, verbose_name="校验和") # 对图片进行去重

    class Meta:
        db_table = "image"  # 可选：自定义表名
        indexes = [
            models.Index(fields=["uploader"]),
            models.Index(fields=["uploaded_at"]),
            models.Index(fields=["category"]),
            models.Index(fields=["source"]),
        ]
        ordering = ["-uploaded_at"]

    def __str__(self):
        return self.original_name

    
    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)  # 先保存，让 file 有物理路径/可读流

        # 仅在新文件首次落盘后补全元数据（避免重复解析）
        if is_new and self.file:
            changed = False

            # 原始文件名 & 大小
            if not self.original_name:
                self.original_name = os.path.basename(self.file.name)
                changed = True
            if getattr(self.file, "size", None) and not self.size_bytes:
                self.size_bytes = self.file.size
                changed = True

            # 解析宽高与格式（Pillow）
            try:
                with PILImage.open(self.file) as img:
                    if not self.width or not self.height:
                        self.width, self.height = img.size
                        changed = True
                    fmt = (img.format or "").upper()
                    if fmt and not self.image_format:
                        self.image_format = fmt
                        changed = True
            except Exception:
                # 解析失败不阻断保存
                pass

            if changed:
                # 仅更新已变更的字段，避免二次写文件
                self.__class__.objects.filter(pk=self.pk).update(
                    original_name=self.original_name,
                    size_bytes=self.size_bytes,
                    image_format=self.image_format,
                    width=self.width,
                    height=self.height,
                )


class ImageCrawlInfo(models.Model):
    id = models.AutoField(primary_key=True)
    image = models.OneToOneField(
        Image,
        on_delete=models.CASCADE,
        related_name="crawl_info",
        verbose_name="图片"
    )
    original_url = models.URLField(max_length=1000, null=True, blank=True, verbose_name="详情页URL")
    download_url = models.URLField(max_length=1000, null=True, blank=True, verbose_name="图片下载URL")
    title = models.CharField(max_length=255, null=True, blank=True, verbose_name="图片标题")
    views = models.PositiveIntegerField(default=0, verbose_name="观看数")
    downloads = models.PositiveIntegerField(default=0, verbose_name="下载数")
    tags = models.JSONField(default=list, blank=True, verbose_name="标签")
    crawled_at = models.DateTimeField(null=True, blank=True, verbose_name="获取时间")

    class Meta:
        verbose_name = "图片爬取信息"
        verbose_name_plural = "图片爬取信息"
        indexes = [
            models.Index(fields=["image"]),
        ]

    def __str__(self):
        return f"{self.image_id} | {self.title or self.detail_url}"


class ImageEXIF(models.Model):
    id = models.AutoField(primary_key=True)
    image = models.OneToOneField(
        Image,
        on_delete=models.CASCADE,
        related_name = "exif",
        verbose_name="图片"
    )
    camera = models.CharField(max_length=255, null=True, blank=True, verbose_name="相机型号")
    iso = models.PositiveIntegerField(null=True, blank=True, verbose_name="ISO")
    shutter_speed = models.CharField(max_length=32, null=True, blank=True, verbose_name="快门速度")
    lens = models.CharField(max_length=255, null=True, blank=True, verbose_name="镜头")

    class Meta:
        verbose_name = "图片EXIF"
        verbose_name_plural = "图片EXIF"
        ordering = ("image",)


class ImagePreprocessInfoHW(models.Model):
    id = models.AutoField(primary_key=True)
    image = models.OneToOneField(
        Image,
        on_delete=models.CASCADE,
        related_name="preprocess_info",
        verbose_name="图片"
    )
    exposure = models.CharField(max_length=255, null=True, blank=True, verbose_name="曝光")
    dynamic_range = models.CharField(max_length=255, null=True, blank=True, verbose_name="动态范围")
    contrast = models.CharField(max_length=255, null=True, blank=True, verbose_name="明暗对比")
    semantics = models.TextField(null=True, blank=True, verbose_name="图像语义")

    class Meta:
        verbose_name = "图片预处理信息_HW"
        verbose_name_plural = "图片预处理信息_HW"
        ordering = ("image",)

    def __str__(self):
        return f"Preprocess<{self.image_id}>"


class BulkUploadJob(models.Model):
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("PROCESSING", "Processing"),
        ("SUCCESS", "Success"),
        ("FAILED", "Failed"),
        ("CANCELED", "Canceled"),
    ]

    JOB_TYPE_CHOICES = [
        ("IMAGE_ONLY", "只上传图片"),
        ("IMAGE_JSON", "上传图片和JSON文件"),
    ]
    id = models.AutoField(primary_key=True)
    uploader = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="bulk_jobs"
    )
    archive_file = models.FileField(upload_to="bulk_archives/")  # 原始上传的压缩包
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="PENDING")
    job_type = models.CharField(max_length=20, choices=JOB_TYPE_CHOICES, default="IMAGES_ONLY")

    total_files = models.IntegerField(default=0, verbose_name="需要处理的总图片数") # 需要处理的总图片数
    processed_files = models.IntegerField(default=0, verbose_name="已处理的图片数") # 已处理的图片数
    created_count = models.IntegerField(default=0, verbose_name="已入库的图片数") # 已入库的图片数
    failed_count = models.IntegerField(default=0, verbose_name="未入库的图片数") # 未入库的图片数
    

    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    message = models.TextField(blank=True, default="") # 报错信息

    def __str__(self):
        return f"BulkUploadJob({self.id}) - {self.status}"


class BulkUploadItem(models.Model):
    RESULT_CHOICES = [
        ("CREATED", "Created"),
        ("FAILED", "Failed"),
    ]

    id = models.AutoField(primary_key=True)
    job = models.ForeignKey(
        BulkUploadJob, on_delete=models.CASCADE, related_name="items"
    )
    original_path = models.TextField()
    result = models.CharField(max_length=16, choices=RESULT_CHOICES)
    reason = models.TextField(blank=True, default="")
    image = models.ForeignKey(Image, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["job", "result"]),
        ]

    def __str__(self):
        return f"BulkUploadItem({self.original_path}, {self.result})"