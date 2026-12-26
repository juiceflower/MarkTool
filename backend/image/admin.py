from django.contrib import admin, messages
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django import forms
from django.shortcuts import redirect
from django.urls import path
from django.http import HttpResponse
from django.middleware.csrf import get_token
from annotation.admin import AnnotationTemplateInline

from .models import ImageCategory, ImageSource, DataSet, Image
from .models import ImageCrawlInfo, ImageEXIF, ImagePreprocessInfoHW
from .models import BulkUploadJob, BulkUploadItem

@admin.register(ImageCategory)
class ImageCategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "images_count")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}  # 后台输入 name 时自动生成 slug
    ordering = ("name",)

    def images_count(self, obj):
        return obj.images.count()
    images_count.short_description = "图片数量"


@admin.register(ImageSource)
class ImageSourceAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "url_short", "images_count")
    search_fields = ("name", "slug", "url")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("name",)

    def url_short(self, obj):
        if obj.url:
            # 管理列表里给个可点的短链接
            return format_html('<a href="{}" target="_blank">{}</a>', obj.url, (obj.url[:40] + "…") if len(obj.url) > 43 else obj.url)
        return "-"
    url_short.short_description = "来源URL"

    def images_count(self, obj):
        return obj.images.count()
    images_count.short_description = "图片数量"

@admin.register(DataSet)
class DataSetAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "description", "creator", "created_at")
    search_fields = ("name", "slug", "creator__username")
    list_filter = ("creator", "created_at")
    prepopulated_fields = {"slug": ("name",)}            # 输入 name 时自动生成 slug
    ordering = ("id",)                                   # 默认按 id 排序
    inlines = [AnnotationTemplateInline]


# —— 内联：在 Image 编辑页显示/编辑 crawl_info —— #
class ImageCrawlInfoInline(admin.StackedInline):
    model = ImageCrawlInfo          # OneToOne
    can_delete = True
    extra = 0
    max_num = 1
    verbose_name = "爬取信息"
    verbose_name_plural = "爬取信息"
    fields = ("original_url", "download_url", "title", "views", "downloads", "tags", "crawled_at")


class ImageEXIFInline(admin.StackedInline):
    model = ImageEXIF
    extra = 0
    max_num = 1
    verbose_name = "EXIF 信息"
    verbose_name_plural = "EXIF 信息"
    fields = ("camera", "iso", "shutter_speed", "lens")


class ImagePreprocessInfoHWInline(admin.StackedInline):
    model = ImagePreprocessInfoHW
    extra = 0
    max_num = 1
    verbose_name = "预处理信息_HW"
    verbose_name_plural = "预处理信息_HW"
    fields = ("exposure", "dynamic_range", "contrast", "semantics")


class BulkAssignForm(forms.Form):
    dataset = forms.ModelChoiceField(
        queryset=DataSet.objects.all(),
        required=False,
        label="选择数据集"
    )
    category = forms.ModelChoiceField(
        queryset=ImageCategory.objects.all(),
        required=False,
        label="选择分类"
    )


@admin.register(Image)
class ImageAdmin(admin.ModelAdmin):
    list_display = (
        "id", "thumb", "original_name", "image_format",
        "width", "height", "size_bytes", "uploader",
        "category", "source", "uploaded_at", 
    )
    list_filter = (
        "image_format", "category", "source", "uploaded_at", "datasets"
    )
    search_fields = (
        "id", "original_name", "file", "uploader__username", "category__name", "source__name",
    )
    filter_horizontal = ("datasets",)
    list_select_related = ("uploader", "category", "source")
    date_hierarchy = "uploaded_at"
    ordering = ("-uploaded_at",)
    raw_id_fields = ("uploader",)  # 大量用户时更高效
    autocomplete_fields = ("category", "source")  # 输入即搜
    readonly_fields = ("id", "preview", "original_name", "size_bytes", "image_format", "width", "height", "uploaded_at")
    # 在编辑页按组展示字段
    fieldsets = (
        ("文件", {
            "fields": ("file", "preview")
        }),
        ("基础信息", {
            "fields": ("id","original_name", "image_format", ("width", "height"), "size_bytes", "uploaded_at")
        }),
        ("关联", {
            "fields": ("uploader", "category", "source", "datasets")
        }),
    )
    inlines = [ImageCrawlInfoInline, ImageEXIFInline, ImagePreprocessInfoHWInline]  # 将爬取信息放进编辑页
    actions = ["bulk_assign_dataset_category"]
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "bulk-assign/",
                self.admin_site.admin_view(self.bulk_assign_view),
                name="image_bulk_assign",
            ),
        ]
        return custom_urls + urls

    def bulk_assign_dataset_category(self, request, queryset):
        """
        跳到我们自定义的页面；不使用模板，后续用 HttpResponse 输出 HTML
        """
        selected = request.POST.getlist(admin.helpers.ACTION_CHECKBOX_NAME)
        if not selected:
            self.message_user(request, "请先勾选要操作的图片", level=messages.WARNING)
            return redirect("..")
        return redirect(f"bulk-assign/?ids={','.join(selected)}")

    def bulk_assign_view(self, request):
        # 1) 解析 ids（GET 首次进入；POST 提交表单）
        ids = request.GET.get("ids") or request.POST.get("ids")
        if not ids:
            self.message_user(request, "未选择图片", level=messages.ERROR)
            return redirect("..")

        id_list = [i for i in ids.split(",") if i.strip().isdigit()]
        images = Image.objects.filter(id__in=id_list)

        # 2) 处理提交
        if request.method == "POST":
            form = BulkAssignForm(request.POST)
            if form.is_valid():
                dataset = form.cleaned_data.get("dataset")
                category = form.cleaned_data.get("category")

                updated = 0
                for img in images:
                    if dataset:
                        img.datasets.add(dataset)   # ManyToMany
                    if category:
                        img.category = category
                    img.save()
                    updated += 1

                self.message_user(request, f"成功更新 {updated} 张图片。", level=messages.SUCCESS)
                return redirect("..")
            else:
                self.message_user(request, "表单校验失败，请检查输入。", level=messages.ERROR)

        # 3) 生成选择项 HTML（不使用模板）
        csrf_token = get_token(request)

        dataset_options = ['<option value="">（不更改）</option>']
        for ds in DataSet.objects.all().only("id", "name"):
            dataset_options.append(f'<option value="{ds.id}">{ds.name}</option>')
        dataset_html = "\n".join(dataset_options)

        category_options = ['<option value="">（不更改）</option>']
        for c in ImageCategory.objects.all().only("id", "name"):
            category_options.append(f'<option value="{c.id}">{c.name}</option>')
        category_html = "\n".join(category_options)

        selected_list_html = "\n".join(
            [f"<li>{img.id} - {img.original_name}</li>" for img in images]
        )

        # 4) 输出整页 HTML（简洁样式，直接 HttpResponse）
        html = f"""
            <!DOCTYPE html>
            <html lang="zh-CN">
            <head>
            <meta charset="utf-8">
            <title>批量分配数据集和分类</title>
            <style>
            body {{ font-family: -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,"Noto Sans",sans-serif; margin: 24px; }}
            .container {{ max-width: 880px; margin: 0 auto; }}
            h1 {{ font-size: 20px; margin-bottom: 16px; }}
            form {{ padding: 16px; border: 1px solid #e5e7eb; border-radius: 8px; background: #fff; }}
            label {{ display: block; margin: 8px 0 4px; }}
            select {{ min-width: 320px; height: 34px; }}
            .actions {{ margin-top: 16px; display: flex; gap: 12px; }}
            .btn {{ display: inline-block; padding: 6px 14px; border-radius: 6px; border: 1px solid #d1d5db; text-decoration: none; }}
            .btn-primary {{ background: #111827; color: #fff; border-color: #111827; }}
            .btn-secondary {{ background: #f3f4f6; color: #111827; }}
            .list {{ margin-top: 20px; }}
            ul {{ padding-left: 18px; }}
            .hint {{ color: #6b7280; font-size: 12px; margin-top: 4px; }}
            </style>
            </head>
            <body>
            <div class="container">
                <h1>批量分配数据集和分类</h1>
                <form method="post" action="">
                <input type="hidden" name="csrfmiddlewaretoken" value="{csrf_token}">
                <input type="hidden" name="ids" value="{ids}">
                <label>选择数据集</label>
                <select name="dataset">
                    {dataset_html}
                </select>
                <div class="hint">留空表示不修改图片的数据集关系</div>

                <label style="margin-top:12px;">选择分类</label>
                <select name="category">
                    {category_html}
                </select>
                <div class="hint">留空表示不修改图片的分类字段</div>

                <div class="actions">
                    <button type="submit" class="btn btn-primary">提交</button>
                    <a href=".." class="btn btn-secondary">返回</a>
                </div>
                </form>

                <div class="list">
                <h2>已选图片</h2>
                <ul>
                    {selected_list_html}
                </ul>
                </div>
            </div>
            </body>
            </html>
        """
        return HttpResponse(html)

    def thumb(self, obj):
        """列表页小缩略图"""
        if obj.file:
            return mark_safe(f'<img src="{obj.file.url}" style="height:48px;object-fit:cover;border-radius:6px;" />')
        return "-"
    thumb.short_description = "预览"

    def preview(self, obj):
        """详情页大预览"""
        if obj.file:
            return mark_safe(f'<img src="{obj.file.url}" style="max-width:420px;max-height:420px;object-fit:contain;border:1px solid #eee;border-radius:8px;padding:6px;" />')
        return "-"


@admin.register(BulkUploadJob)
class BulkUploadJobAdmin(admin.ModelAdmin):
    list_display = (
        "id", "uploader", "status", "job_type", 
        "total_files", "processed_files",
        "created_count", "failed_count",
        "created_at", "started_at", "finished_at",
    )
    list_filter = ("status", "created_at", "finished_at")
    search_fields = ("id", "uploader__username", "message")
    readonly_fields = ("created_at", "started_at", "finished_at")

    # 可选：点击任务时，显示关联的 BulkUploadItem
    def get_queryset(self, request):
        return super().get_queryset(request).select_related("uploader")


@admin.register(BulkUploadItem)
class BulkUploadItemAdmin(admin.ModelAdmin):
    list_display = (
        "id", "job", "original_path", "result",
        "created_at",
    )
    list_filter = ("result", "created_at")
    search_fields = ("original_path", "job__id")
    readonly_fields = ("created_at",)

    # 优化查询，避免 N+1
    def get_queryset(self, request):
        return super().get_queryset(request).select_related("job", "image")