from django.contrib import admin
from .models import AnnotatorProfile, AnnotationTask, TaskTargetImage
from .models import LabeledImage, UserTask, AnnotationTemplate, AnnotationRecord
# Register your models here.


@admin.register(AnnotatorProfile)
class AnnotatorProfileAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "has_task",
        "completed_tasks",
        "timeout_tasks",
        "failed_photos",
    )
    search_fields = (
        "user__username",
        "user__email",
    )
    # 多对多字段在 admin 中更易用的展示
    filter_horizontal = ("datasets", "categories")

    # 大数据量时建议避免下拉的重载，可用 raw_id
    raw_id_fields = ("user",)


@admin.register(TaskTargetImage)
class TaskTargetImageAdmin(admin.ModelAdmin):
    list_display = ("id", "task", "image")
    search_fields = ("task__name", "image__id")
    autocomplete_fields = ["task", "image"]


class TaskTargetImageInline(admin.TabularInline):  # 也可以改成 StackedInline
    model = TaskTargetImage
    extra = 1   # 默认显示空行数
    autocomplete_fields = ["image"]  # 支持搜索图片
    verbose_name = "目标图片"
    verbose_name_plural = "目标图片列表"


@admin.register(UserTask)
class UserTaskAdmin(admin.ModelAdmin):
    list_display = ("id", "task", "user", "status", "assigned_at")
    list_filter = ("status", "assigned_at")
    search_fields = ("task__name", "user__username", "user__email")
    autocomplete_fields = ["task", "user"]
    ordering = ("-assigned_at",)

class UserTaskInline(admin.TabularInline):
    model = UserTask
    extra = 1
    autocomplete_fields = ["user"]
    readonly_fields = ["assigned_at"]
    verbose_name = "分配用户"
    verbose_name_plural = "分配用户列表"


@admin.register(AnnotationTask)
class AnnotationTaskAdmin(admin.ModelAdmin):
    list_display = (
        "id", "name", "dataset", "category", "image_count", "annotator_count",
        "status", "deadline", "creator", "created_at",
    )
    list_filter = (
        "status",
        ("dataset", admin.RelatedOnlyFieldListFilter),
        ("category", admin.RelatedOnlyFieldListFilter),
        ("creator", admin.RelatedOnlyFieldListFilter),
        "created_at",
        "deadline",
    )
    search_fields = ("name", "description", "creator__username", "creator__email")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    autocomplete_fields = ("dataset", "category", "creator")
    readonly_fields = ("created_at",)
    inlines = [TaskTargetImageInline, UserTaskInline]
    fieldsets = (
        (None, {
            "fields": ("name", "description", "status"),
        }),
        ("目标", {
            "fields": ("dataset", "category", "image_count", "annotator_count"),
        }),
        ("时间与人员", {
            "fields": ("deadline", "creator", "created_at"),
        }),
    )

    # 可选：批量操作
    actions = ["mark_pending", "mark_ongoing", "mark_completed", "mark_reviewed"]

    def mark_pending(self, request, queryset):
        updated = queryset.update(status="PENDING")
        self.message_user(request, f"已将 {updated} 个任务标记为 未分配")
    mark_pending.short_description = "批量标记为：未分配"

    def mark_ongoing(self, request, queryset):
        updated = queryset.update(status="ONGOING")
        self.message_user(request, f"已将 {updated} 个任务标记为 进行中")
    mark_ongoing.short_description = "批量标记为：进行中"

    def mark_completed(self, request, queryset):
        updated = queryset.update(status="COMPLETED")
        self.message_user(request, f"已将 {updated} 个任务标记为 已完成")
    mark_completed.short_description = "批量标记为：已完成"

    def mark_reviewed(self, request, queryset):
        updated = queryset.update(status="REVIEWED")
        self.message_user(request, f"已将 {updated} 个任务标记为 已审核")
    mark_reviewed.short_description = "批量标记为：已审核"


@admin.register(LabeledImage)
class LabeledImageAdmin(admin.ModelAdmin):
    list_display = ("id", "image", "dataset", "labeled_at")
    list_filter = ("dataset", "labeled_at")
    search_fields = ("image__id", "dataset__name")
    ordering = ("-labeled_at",)
    autocomplete_fields = ["image", "dataset"]


@admin.register(AnnotationTemplate)
class AnnotationTemplateAdmin(admin.ModelAdmin):
    list_display = ("id", "dataset", "annotation_type", "question", "created_at")
    list_filter = ("annotation_type", "dataset", "created_at")
    search_fields = ("question", "options")
    autocomplete_fields = ["dataset"]
    ordering = ("-created_at",)

    def has_delete_permission(self, request, obj=None):
        return False

class AnnotationTemplateInline(admin.TabularInline):  # 也可以用 StackedInline
    model = AnnotationTemplate
    extra = 1
    fields = ("annotation_type", "question", "options", "config", "is_active")
    can_delete = False
    show_change_link = True


@admin.register(AnnotationRecord)
class AnnotationRecordAdmin(admin.ModelAdmin):
    list_display = ("id", "user_task", "image", "pair", "template", "created_at")
    list_filter = ("template", "created_at")
    search_fields = ("user_task__id", "image__id", "template__id")
    autocomplete_fields = ["user_task", "image", "template"]
    ordering = ("-created_at",)