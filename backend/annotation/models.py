from django.db import models
from django.contrib.auth import get_user_model
from image.models import DataSet, ImageCategory, Image

# Create your models here.

User = get_user_model()

class AnnotatorProfile(models.Model):
    """
    标注者信息表
    """

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="annotator_profile",
        verbose_name="用户",
    )

    # True = 有任务, False = 无任务
    has_task = models.BooleanField(default=False, verbose_name="是否有任务")

    completed_tasks = models.PositiveIntegerField(default=0, verbose_name="已完成的任务数")
    timeout_tasks = models.PositiveIntegerField(default=0, verbose_name="超时的任务数")
    failed_photos = models.PositiveIntegerField(default=0, verbose_name="标注失败的照片数")

    datasets = models.ManyToManyField(
        DataSet,
        blank=True,
        related_name="annotators",
        verbose_name="数据集列表",
    )
    categories = models.ManyToManyField(
        ImageCategory,
        blank=True,
        related_name="annotators",
        verbose_name="分类列表",
    )

    class Meta:
        verbose_name = "标注者信息"
        verbose_name_plural = "标注者信息"

    def __str__(self):
        return f"Annotator<{self.user_id}|{'有任务' if self.has_task else '无任务'}>"


class AnnotationTask(models.Model):
    """
    标注任务表
    """

    STATUS_CHOICES = [
        ("PENDING", "未分配"),
        ("READY", "已准备"),
        ("ONGOING", "进行中"),
        ("COMPLETED", "已完成"),
        ("REVIEWED", "已审核"),
    ]

    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=128, verbose_name="任务名")
    description = models.TextField(blank=True, verbose_name="任务描述")

    dataset = models.ForeignKey(
        DataSet,
        on_delete=models.CASCADE,
        related_name="tasks",
        verbose_name="目标数据集",
    )
    category = models.ForeignKey(
        ImageCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks",
        verbose_name="目标分类",
    )

    image_count = models.IntegerField(
        default=0, verbose_name="标注图片数"
    )
    annotator_count = models.IntegerField(
        default=0, verbose_name="标注者人数"
    )

    status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default="PENDING",
        verbose_name="任务状态",
    )

    sample_type = models.CharField(
        max_length=5, choices=[("IMAGE", "单图"), ("PAIR", "图片对")], default="IMAGE"
    )
    template_snapshot = models.JSONField(null=True, blank=True, editable=False)
    batch_config = models.JSONField(default=dict, blank=True, verbose_name="分包与防偏配置")

    parent_task = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="reannotation_rounds",
    )
    quality_run = models.ForeignKey(
        "QualityRun", null=True, blank=True, on_delete=models.PROTECT, related_name="child_tasks",
    )
    round_number = models.PositiveIntegerField(default=0)
    reannotation_sample_id = models.PositiveBigIntegerField(null=True, blank=True)

    deadline = models.DateTimeField(null=True, blank=True, verbose_name="截止日期")
    creator = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_tasks",
        verbose_name="创建者",
    )

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建日期")

    class Meta:
        verbose_name = "标注任务"
        verbose_name_plural = "标注任务"
        constraints = [
            models.UniqueConstraint(fields=["parent_task", "round_number"], name="unique_reannotation_round"),
            models.UniqueConstraint(fields=["quality_run", "reannotation_sample_id"], name="unique_confirmed_quality_suggestion"),
        ]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["deadline"]),
        ]

    def __str__(self):
        return f"Task<{self.id}|{self.name}|{self.get_status_display()}>"


class QualityRun(models.Model):
    task = models.ForeignKey(AnnotationTask, on_delete=models.PROTECT, related_name="quality_runs")
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    rules = models.JSONField()
    result = models.JSONField()

    class Meta:
        indexes = [models.Index(fields=["task", "-id"])]


class TaskTargetImage(models.Model):
    """
    任务目标图片表
    表示某个任务需要标注的图片
    """
    task = models.ForeignKey(
        AnnotationTask,
        on_delete=models.CASCADE,
        related_name="target_images",
        verbose_name="任务",
    )
    image = models.ForeignKey(
        Image,
        on_delete=models.CASCADE,
        related_name="in_tasks",
        verbose_name="图片",
    )

    class Meta:
        verbose_name = "任务目标图片"
        verbose_name_plural = "任务目标图片"
        unique_together = ("task", "image")  # 避免同一张图在同一任务里重复

    def __str__(self):
        return f"Task {self.task_id} -> Image {self.image_id}"

class ComparisonPair(models.Model):
    dataset = models.ForeignKey(DataSet, on_delete=models.CASCADE, related_name="comparison_pairs")
    first_image = models.ForeignKey(Image, on_delete=models.PROTECT, related_name="+")
    second_image = models.ForeignKey(Image, on_delete=models.PROTECT, related_name="+")

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(first_image_id__lt=models.F("second_image_id")), name="pair_images_canonical"),
            models.UniqueConstraint(fields=["dataset", "first_image", "second_image"], name="unique_dataset_image_pair"),
        ]


class TaskTargetPair(models.Model):
    task = models.ForeignKey(AnnotationTask, on_delete=models.CASCADE, related_name="target_pairs")
    pair = models.ForeignKey(ComparisonPair, on_delete=models.PROTECT, related_name="task_links")
    rejected = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["task", "pair"], name="unique_task_target_pair"),
        ]


class LabeledImage(models.Model):
    """
    图片标注完成池
    表示某张图片在某个数据集下已标注完成
    """
    image = models.ForeignKey(
        Image,
        on_delete=models.CASCADE,
        related_name="labeled_records",
        verbose_name="图片",
    )
    dataset = models.ForeignKey(
        DataSet,
        on_delete=models.CASCADE,
        related_name="labeled_images",
        verbose_name="数据集",
    )

    labeled_at = models.DateTimeField(auto_now_add=True, verbose_name="标注完成时间")

    class Meta:
        verbose_name = "标注完成图片"
        verbose_name_plural = "标注完成图片池"
        unique_together = ("image", "dataset")  # 同一张图片在同一数据集只能出现一次
        indexes = [
            models.Index(fields=["dataset", "image"]),
        ]

    def __str__(self):
        return f"Labeled<{self.image_id} in DataSet {self.dataset_id}>"



class UserTask(models.Model):
    """
    用户任务表
    记录用户与任务的分配关系
    """

    STATUS_CHOICES = [
        ("ONGOING", "进行中"),
        ("COMPLETED", "已完成"),
        ("TIMED_OUT", "已超时"),
    ]

    id = models.AutoField(primary_key=True)

    task = models.ForeignKey(
        AnnotationTask,
        on_delete=models.CASCADE,
        related_name="user_tasks",
        verbose_name="任务",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="tasks",
        verbose_name="用户",
    )
    status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default="ONGOING",
        verbose_name="任务状态",
    )
    assigned_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="分配日期",
    )
    is_excluded = models.BooleanField(default=False, verbose_name="质检屏蔽标记")
    exclude_reason = models.CharField(max_length=255, blank=True, default="", verbose_name="屏蔽原因")

    class Meta:
        verbose_name = "用户任务"
        verbose_name_plural = "用户任务"
        unique_together = ("task", "user")  # 避免同一用户被重复分配到同一任务
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["user", "task"]),
        ]

    def __str__(self):
        return f"UserTask<{self.user_id} -> Task {self.task_id} ({self.get_status_display()})>"


class AnnotationTemplate(models.Model):
    """
    标注模板表
    定义某个数据集的标注规则（题型、题目、选项）
    """

    TYPE_CHOICES = [
        ("SINGLE", "单选"),
        ("MULTI", "多选"),
        ("QA", "问答"),
        ("POINT", "点的坐标"),
        ("BBOX", "矩形画框"),
        ("RATING", "数值评分"),
        ("PREFERENCE", "成对偏好"),
    ]

    id = models.AutoField(primary_key=True)
    dataset = models.ForeignKey(
        DataSet,
        on_delete=models.CASCADE,
        related_name="annotation_templates",
        verbose_name="所属数据集",
    )
    annotation_type = models.CharField(
        max_length=16,
        choices=TYPE_CHOICES,
        verbose_name="标注类型",
    )
    question = models.CharField(
        max_length=256,
        verbose_name="题目描述",
    )
    options = models.JSONField(
        default=list,
        blank=True,
        verbose_name="选项（列表形式）",
        help_text="存储为JSON数组，如 ['选项A', '选项B', '选项C']",
    )

    config = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        verbose_name = "标注模板"
        verbose_name_plural = "标注模板"

    def __str__(self):
        return f"Template<{self.id}|{self.dataset_id}|{self.get_annotation_type_display()}>"


class AnnotationRecord(models.Model):
    """
    标注信息表
    记录某个用户任务下，对某张图片的标注结果
    """

    id = models.AutoField(primary_key=True)

    user_task = models.ForeignKey(
        UserTask,
        on_delete=models.CASCADE,
        related_name="annotation_records",
        verbose_name="用户任务",
    )
    image = models.ForeignKey(
        Image,
        on_delete=models.CASCADE,
        related_name="annotation_records",
        verbose_name="图片",
        null=True,
        blank=True,
    )
    pair = models.ForeignKey(
        ComparisonPair, on_delete=models.PROTECT, related_name="annotation_records",
        null=True, blank=True,
    )
    template = models.ForeignKey(
        AnnotationTemplate,
        on_delete=models.CASCADE,
        related_name="annotation_records",
        verbose_name="标注模板",
    )
    answers = models.JSONField(
        default=list,
        blank=True,
        verbose_name="标注信息",
        help_text="存储为字符串数组，例如 ['选项A', '选项B']",
    )

    coordinate_space = models.CharField(max_length=5, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="标注时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        verbose_name = "标注记录"
        verbose_name_plural = "标注记录"
        unique_together = ("user_task", "image", "template")  # 同一用户任务+图片+模板只允许一条
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(image__isnull=False, pair__isnull=True)
                    | models.Q(image__isnull=True, pair__isnull=False)
                ),
                name="annotation_record_exactly_one_sample",
            ),
            models.UniqueConstraint(
                fields=["user_task", "pair", "template"], name="unique_pair_annotation_record",
            ),
        ]
        indexes = [
            models.Index(fields=["user_task"]),
            models.Index(fields=["image"]),
            models.Index(fields=["template"]),
        ]

    def __str__(self):
        return f"Record<{self.id}: UserTask {self.user_task_id}, Image {self.image_id}, Template {self.template_id}>"


class SampleAdjudication(models.Model):
    """
    管理员/专家对单个样本（单图或成对）的终审裁定结果（Ground Truth）
    """

    id = models.AutoField(primary_key=True)
    task = models.ForeignKey(
        AnnotationTask,
        on_delete=models.CASCADE,
        related_name="adjudications",
        verbose_name="所属主任务",
    )
    image = models.ForeignKey(
        Image,
        on_delete=models.CASCADE,
        related_name="adjudications",
        null=True,
        blank=True,
        verbose_name="单图样本",
    )
    pair = models.ForeignKey(
        ComparisonPair,
        on_delete=models.PROTECT,
        related_name="adjudications",
        null=True,
        blank=True,
        verbose_name="成对样本",
    )
    decisions = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="终审裁定答案",
        help_text="按 template_id 映射的规范化答案列表，如 {'12': ['FIRST']}",
    )
    note = models.TextField(blank=True, default="", verbose_name="裁定说明")
    adjudicator = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="adjudications",
        verbose_name="裁定人",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "样本终审裁定"
        verbose_name_plural = "样本终审裁定"
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(image__isnull=False, pair__isnull=True)
                    | models.Q(image__isnull=True, pair__isnull=False)
                ),
                name="adjudication_exactly_one_sample",
            ),
            models.UniqueConstraint(
                fields=["task", "image"],
                condition=models.Q(image__isnull=False),
                name="unique_task_image_adjudication",
            ),
            models.UniqueConstraint(
                fields=["task", "pair"],
                condition=models.Q(pair__isnull=False),
                name="unique_task_pair_adjudication",
            ),
        ]

    def __str__(self):
        target = f"Pair {self.pair_id}" if self.pair_id else f"Image {self.image_id}"
        return f"Adjudication<Task {self.task_id} | {target}>"


class GoldSample(models.Model):
    """
    数据集黄金校准样本（Honeypot / Gold Standard）
    用于在分包派发时无感混入标注员任务包，进行 L1 人员质检
    """

    id = models.AutoField(primary_key=True)
    dataset = models.ForeignKey(
        DataSet,
        on_delete=models.CASCADE,
        related_name="gold_samples",
        verbose_name="所属数据集",
    )
    sample_type = models.CharField(
        max_length=5,
        choices=[("IMAGE", "单图"), ("PAIR", "图片对")],
        default="IMAGE",
    )
    image = models.ForeignKey(
        Image,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="gold_samples",
        verbose_name="单图样本",
    )
    pair = models.ForeignKey(
        ComparisonPair,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="gold_samples",
        verbose_name="成对样本",
    )
    expected_answers = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="预期标准或容差规则",
        help_text="按 template_id 映射，如 {'12': {'min': 4.0, 'max': 5.0}} 或 {'15': {'values': ['FIRST']}}",
    )
    note = models.TextField(blank=True, default="", verbose_name="黄金题说明")
    is_active = models.BooleanField(default=True, verbose_name="是否启用")
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="创建人",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "黄金校准样本"
        verbose_name_plural = "黄金校准样本"
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(image__isnull=False, pair__isnull=True)
                    | models.Q(image__isnull=True, pair__isnull=False)
                ),
                name="gold_sample_exactly_one_target",
            ),
            models.UniqueConstraint(
                fields=["dataset", "image"],
                condition=models.Q(image__isnull=False),
                name="unique_dataset_gold_image",
            ),
            models.UniqueConstraint(
                fields=["dataset", "pair"],
                condition=models.Q(pair__isnull=False),
                name="unique_dataset_gold_pair",
            ),
        ]

    def __str__(self):
        target = f"Pair {self.pair_id}" if self.pair_id else f"Image {self.image_id}"
        return f"GoldSample<DS {self.dataset_id} | {target}>"


class UserTaskSample(models.Model):
    """
    标注员专属切包样本序列：支持自动均匀切包、独立随机打乱与无感黄金题混排
    """

    id = models.AutoField(primary_key=True)
    user_task = models.ForeignKey(
        UserTask,
        on_delete=models.CASCADE,
        related_name="assigned_samples",
        verbose_name="用户任务",
    )
    image = models.ForeignKey(
        Image,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="单图样本",
    )
    pair = models.ForeignKey(
        ComparisonPair,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="成对样本",
    )
    order_index = models.PositiveIntegerField(default=0, verbose_name="个人展示序号")
    is_gold = models.BooleanField(default=False, verbose_name="是否为暗埋黄金题")
    gold_sample = models.ForeignKey(
        GoldSample,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="关联黄金题",
    )

    class Meta:
        verbose_name = "用户任务专属样本"
        verbose_name_plural = "用户任务专属样本"
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(image__isnull=False, pair__isnull=True)
                    | models.Q(image__isnull=True, pair__isnull=False)
                ),
                name="user_task_sample_exactly_one_target",
            ),
            models.UniqueConstraint(
                fields=["user_task", "image"],
                condition=models.Q(image__isnull=False),
                name="unique_user_task_image_sample",
            ),
            models.UniqueConstraint(
                fields=["user_task", "pair"],
                condition=models.Q(pair__isnull=False),
                name="unique_user_task_pair_sample",
            ),
        ]
        indexes = [
            models.Index(fields=["user_task", "order_index"]),
            models.Index(fields=["user_task", "is_gold"]),
        ]

    def __str__(self):
        target = f"Pair {self.pair_id}" if self.pair_id else f"Image {self.image_id}"
        return f"UserTaskSample<UT {self.user_task_id} #{self.order_index} | {target}>"


class AIQualityAudit(models.Model):
    """
    L3 多模态 VLM 视觉分歧审计记录与采纳闭环
    """

    SCOPE_CHOICES = [
        ("SAMPLE", "单样本视觉分析"),
        ("TASK", "任务级根因诊断"),
    ]
    ADOPTION_CHOICES = [
        ("PENDING", "待处理"),
        ("ADOPTED", "直接采纳"),
        ("MODIFIED", "修改后采纳"),
        ("DISMISSED", "未采纳"),
    ]

    id = models.AutoField(primary_key=True)
    task = models.ForeignKey(
        AnnotationTask,
        on_delete=models.CASCADE,
        related_name="ai_audits",
        verbose_name="所属主任务",
    )
    scope = models.CharField(max_length=16, choices=SCOPE_CHOICES, default="SAMPLE")
    image = models.ForeignKey(
        Image,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="+",
    )
    pair = models.ForeignKey(
        ComparisonPair,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    provider = models.CharField(max_length=32, default="mock")
    model_name = models.CharField(max_length=128, blank=True, default="")
    result = models.JSONField(default=dict, blank=True)
    latency_ms = models.PositiveIntegerField(default=0)
    prompt_tokens = models.PositiveIntegerField(default=0)
    completion_tokens = models.PositiveIntegerField(default=0)
    adoption_status = models.CharField(max_length=16, choices=ADOPTION_CHOICES, default="PENDING")
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "AI质检视觉审计"
        verbose_name_plural = "AI质检视觉审计"
        indexes = [
            models.Index(fields=["task", "scope", "-id"]),
        ]

    def __str__(self):
        return f"AIQualityAudit<Task {self.task_id} | {self.scope} | {self.model_name}>"
