from PIL import Image as PILImage, UnidentifiedImageError
from slugify import slugify
from datetime import timedelta
from pathlib import Path
import csv, io, os, uuid, traceback, hashlib, zipfile

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError
from django.utils import timezone
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.http import StreamingHttpResponse, HttpResponse

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework import status, permissions

from annotation.models import ComparisonPair
from user.utils import IsStaffUser, StandardPagination

from .models import Image, ImageCategory, ImageSource, DataSet
from .models import ImageCrawlInfo, ImageEXIF, ImagePreprocessInfoHW
from .models import BulkUploadJob, BulkUploadItem
from .serializers import ImageCategorySerializer, ImageSourceSerializer, ImageSerializer, DataSetSerializer
from .serializers import ImageCrawlInfoSerializer, ImageEXIFSerializer, ImagePreprocessInfoHWSerializer
from .serializers import BulkUploadJobSerializer
from .tasks import process_bulk_archive



ALLOWED_IMAGE_FORMATS = ["JPEG", "PNG", "WEBP", "JPG", "BMP", "TIFF"] # 支持的文件类型
MAX_SIZE_MB = 20 # 单个文件最大限制
class SingleImageView(APIView):

    permission_classes = [IsStaffUser]

    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, *args, **kwargs):

        f = request.FILES.get("file")

        if not f:
            return Response({"detail":"缺少参数"}, status=status.HTTP_400_BAD_REQUEST)

        if f.size > MAX_SIZE_MB * 1024 * 1024:
            return Response({"detail": f"文件过大 (>{MAX_SIZE_MB}MB)"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            data = f.read()
            f.seek(0)
            with io.BytesIO(data) as bio:
                with PILImage.open(bio) as img:
                    fmt = (img.format or "").upper()
                    img.load()
        except UnidentifiedImageError:
            return Response({"detail": "无法识别图片文件"}, status=status.HTTP_400_BAD_REQUEST)
        except OSError:
            return Response({"detail": "图片文件损坏或不完整"}, status=status.HTTP_400_BAD_REQUEST)
 
        if fmt not in ALLOWED_IMAGE_FORMATS:
            return Response({"detail": f"不支持图片格式：{fmt}"})

        sha256_hex = hashlib.sha256(data).hexdigest()
        existed = Image.objects.filter(checksum_sha256=sha256_hex).only("id", "original_name", "file").first()
        if existed:
            return Response(
                {
                    "detail": "已存在相似图片",
                    "image_id": existed.id,
                    "file_url": getattr(existed.file, "url", None),
                },
                status=status.HTTP_409_CONFLICT,
            )

        user = request.user if request.user  else None
        filename = f.name

        img_obj = Image.objects.create(file=f, uploader=user, original_name=filename, checksum_sha256=sha256_hex)
        return Response({"detail": "SUCCESS"}, status=status.HTTP_200_OK)

    
    def delete(self, request):
        id = request.data.get("id")

        if not id:
            return Response({"detail":"缺失参数"},status=status.HTTP_400_BAD_REQUEST)

        if not Image.objects.filter(id=id).exists():
            return Response({"detail":"该图片不存在"}, status=status.HTTP_400_BAD_REQUEST)

        img = Image.objects.get(id=id)

        img.delete()

        return Response({"detail":"SUCCESS"}, status=status.HTTP_200_OK)
    



class ImageCategoryView(APIView):
    
    permission_classes = [IsStaffUser]
    def post(self, request):
        """
        新增图片分类
        """
        name = request.data.get("name")

        if not name :
            return Response({"detail": "参数不全"}, status=status.HTTP_400_BAD_REQUEST)
        
        if ImageCategory.objects.filter(name=name).exists():
            return Response({"detail": "分类名已存在"}, status=status.HTTP_400_BAD_REQUEST)
        
        slug = slugify(name)

        count = ImageCategory.objects.filter(slug=slug).count()

        if count:
            slug +=  count
        
        category = ImageCategory.objects.create(name=name, slug=slug)

        return Response({
            "id": category.id,
            "name": category.name,
            "slug": category.slug,
        }, status=status.HTTP_200_OK)

    def get(self, request):
        """
        获取所有分类列表
        """
        qs = ImageCategory.objects.all()
        serializer = ImageCategorySerializer(qs, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    
    def delete(self, request):
        """
        删除分类
        """
        id = request.data.get("id")
        
        if not id :
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)

        category = ImageCategory.objects.filter(id=id)

        if not category.exists():
            return Response({"detail": "该分类不存在"}, status=status.HTTP_400_BAD_REQUEST)

        category.delete()

        return Response({"detail": "SUCCESS"}, status=status.HTTP_200_OK)


class ImageSourceView(APIView):

    permission_classes = [IsStaffUser]

    def post(self, request):
        """
        新增来源
        """
        name = request.data.get("name")
        url = request.data.get("url")

        if not name:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)

        if ImageSource.objects.filter(name=name).exists():
            return Response({"detail": "当前来源名已存在"}, status=status.HTTP_400_BAD_REQUEST)
        
        slug = slugify(name)
        count = ImageCategory.objects.filter(slug=slug).count()
        if count:
            slug +=  count

        
        source = ImageSource.objects.create(name=name, url=url, slug=slug)

        return Response({
            "id": source.id,
            "name": source.name,
            "url": source.url,
            "slug": source.slug,
        }, status=status.HTTP_200_OK)

    def get(self, request):
        """
        获取来源列表
        """
        qs = ImageSource.objects.all()
        serializer = ImageSourceSerializer(qs, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def delete(self, request):
        """
        删除来源
        """
        id = request.data.get("id")
        
        if not id :
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)

        source = ImageSource.objects.filter(id=id)

        if not source.exists():
            return Response({"detail": "该来源不存在"}, status=status.HTTP_400_BAD_REQUEST)

        source.delete()

        return Response({"detail": "SUCCESS"}, status=status.HTTP_200_OK)

class DataSetView(APIView):

    permission_classes = [IsStaffUser]
    
    def post(self, request):
        """
        新增数据集
        """
        name = request.data.get("name")
        description = request.data.get("description")
        creator = request.user

        if not name:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)
        if DataSet.objects.filter(name=name).exists():
            return Response({"detail": "当前数据集名已存在"}, status=status.HTTP_400_BAD_REQUEST)
        
        slug = slugify(name) or f"dataset-{uuid.uuid4().hex[:8]}"
        count = DataSet.objects.filter(slug__startswith=slug).count()
        if count:
            slug = f"{slug}-{count + 1}"

        dataset = DataSet.objects.create(name=name, description=description, slug=slug, creator=creator)
        
        return Response({
            "id": dataset.id,
            "name": dataset.name,
            "description": dataset.description,
            "slug": dataset.slug,
            "creator": dataset.creator.username,
            "created_at": dataset.created_at,
            "image_count": 0,
            "template_count": 0,
        }, status=status.HTTP_200_OK)

    def get(self, request):
        """
        获取所有数据集信息
        """
        qs = DataSet.objects.select_related("creator").annotate(
            annotated_image_count=Count("images", distinct=True),
            annotated_template_count=Count(
                "annotation_templates",
                filter=Q(annotation_templates__is_active=True),
                distinct=True,
            ),
        ).order_by("-created_at", "-id")
        serializer = DataSetSerializer(qs, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def delete(self, request):
        """
        删除数据集
        """
        id = request.data.get("id")
        if not id:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)
        
        dataset = DataSet.objects.filter(id=id)

        if not dataset.exists():
            return Response({"detail": "该数据集不存在"}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            dataset.delete()
        except ProtectedError:
            return Response({"detail": "数据集包含受保护的质检或成对比较记录"}, status=status.HTTP_409_CONFLICT)

        return Response({"detail": "SUCCESS"}, status=status.HTTP_200_OK)



class ImageSetCategoryView(APIView):
    """
    为图片设置分类
    """
    permission_classes = [IsStaffUser]
    def post(self, request):
        i_id = request.data.get("image_id")
        c_id = request.data.get("category_id")

        if not i_id or not c_id:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)

        
        
        if not Image.objects.filter(id=i_id).exists():
            return Response({"detail": "该图片不存在"},status=status.HTTP_400_BAD_REQUEST)

        if not ImageCategory.objects.filter(id=c_id).exists():
            return Response({"detail": "该分类不存在"}, status=status.HTTP_400_BAD_REQUEST)

        img =  Image.objects.get(id=i_id)
        category = ImageCategory.objects.get(id=c_id)

        img.category = category

        img.save()

        return Response({"detail": f"成功为图片[{img.id}]设置分类[{img.category.name}]"},status=status.HTTP_200_OK)

class ImageSetSourceView(APIView):
    """
    为图片设置来源
    """
    permission_classes = [IsStaffUser]

    def post(self, request):
        i_id = request.data.get("image_id")
        s_id = request.data.get("source_id")


        if not i_id or not s_id:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)
        
        if not Image.objects.filter(id=i_id).exists():
            return Response({"detail": "该图片不存在"},status=status.HTTP_400_BAD_REQUEST)

        if not ImageSource.objects.filter(id=s_id).exists():
            return Response({"detail": "该来源不存在"}, status=status.HTTP_400_BAD_REQUEST)

        img =  Image.objects.get(id=i_id)
        source = ImageSource.objects.get(id=s_id)

        img.source = source

        img.save()

        return Response({"detail": f"成功为图片[{img.id}]设置来源[{img.source.name}]"},status=status.HTTP_200_OK)


class ImageAddDataSetView(APIView):
    """
    为图片添加数据集
    """
    permission_classes = [IsStaffUser]
    def post(self, request):
        i_id = request.data.get("image_id")
        ds_id = request.data.get("dataset_id")

        if not i_id or not ds_id:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)
        
        if not Image.objects.filter(id=i_id).exists():
            return Response({"detail": "该图片不存在"},status=status.HTTP_400_BAD_REQUEST)

        if not DataSet.objects.filter(id=ds_id).exists():
            return Response({"detail": "该数据集不存在"}, status=status.HTTP_400_BAD_REQUEST)

        img =  Image.objects.get(id=i_id)

        if img.datasets.filter(pk=ds_id).exists():
            return Response({"detail": "图片已属于该数据集"}, status=status.HTTP_400_BAD_REQUEST)
        
        dataset = DataSet.objects.get(id=ds_id)
        img.datasets.add(dataset)
        img.save()

        return Response({"detail": f"成功为图片[{img.id}]添加数据集[{dataset.name}]"}, status=status.HTTP_200_OK)


class ImageRemoveDataSetView(APIView):
    """
    为图片移除数据集
    """
    permission_classes = [IsStaffUser]
    @transaction.atomic
    def post(self, request):
        i_id = request.data.get("image_id")
        ds_id = request.data.get("dataset_id")

        if not i_id or not ds_id:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)
        
        if not Image.objects.filter(id=i_id).exists():
            return Response({"detail": "该图片不存在"},status=status.HTTP_400_BAD_REQUEST)

        dataset = DataSet.objects.select_for_update().filter(id=ds_id).first()
        if not dataset:
            return Response({"detail": "该数据集不存在"}, status=status.HTTP_400_BAD_REQUEST)

        img =  Image.objects.get(id=i_id)

        if not img.datasets.filter(pk=ds_id).exists():
            return Response({"detail": "图片不属于该数据集"}, status=status.HTTP_400_BAD_REQUEST)
        
        if ComparisonPair.objects.filter(dataset=dataset).filter(
            Q(first_image_id=i_id) | Q(second_image_id=i_id)
        ).exists():
            return Response({"detail": "图片已用于此数据集的成对比较"}, status=status.HTTP_409_CONFLICT)
        img.datasets.remove(dataset)

        return Response({"detail": f"成功为图片[{img.id}]移除数据集[{dataset.name}]"}, status=status.HTTP_200_OK)


class ImageListGetView(APIView):

    permission_classes = [IsStaffUser]

    def get(self, request):
        if not (request.query_params.get("page_size") and request.query_params.get("page")):
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)
        
        qs = Image.objects.select_related("uploader", "category", "source").prefetch_related("datasets").order_by("id")

        c_id = request.query_params.get("category_id")
        s_id = request.query_params.get("source_id")
        ds_id = request.query_params.get("dataset_id")
        search = (request.query_params.get("search") or "").strip()

        if c_id:
            qs = qs.filter(category_id=c_id)
        if s_id:
            qs = qs.filter(source_id=s_id)
        if ds_id:
            qs = qs.filter(datasets__id=ds_id)
        if search:
            qs = qs.filter(Q(original_name__icontains=search) | Q(metadata__icontains=search))
        qs = qs.distinct()

        paginator = StandardPagination()
        page_qs = paginator.paginate_queryset(qs, request, view=self)
        serializer = ImageSerializer(page_qs, many=True)

        return paginator.get_paginated_response(serializer.data)


class ImageInfoGetView(APIView):
    """
    获取一张图片在image表中的信息
    """
    permission_classes = [IsStaffUser]

    def get(self, request):
        id = request.query_params.get("image_id")

        if not id:
            return Response({"detail": "参数不全"}, status=status.HTTP_400_BAD_REQUEST)

        if not Image.objects.filter(id=id).exists():
            return Response({"detail": "该图片不存在"}, status=status.HTTP_400_BAD_REQUEST)
        
        img = Image.objects.get(id=id)

        serializer = ImageSerializer(img)

        return Response(serializer.data, status=status.HTTP_200_OK)


class ImageCrawlInfoGetView(APIView):
    """
    获取一张图片在image_crawl_info表中的信息
    """
    permission_classes = [IsStaffUser]

    def get(self, request):
        id = request.query_params.get("image_id")

        if not id:
            return Response({"detail": "参数不全"}, status=status.HTTP_400_BAD_REQUEST)

        if not Image.objects.filter(id=id).exists():
            return Response({"detail": "该图片不存在"}, status=status.HTTP_400_BAD_REQUEST)
        
        crawl = (
            ImageCrawlInfo.objects
            .select_related("image")
            .filter(image_id=id).first()
        )

        if not crawl:
            return Response({"has_data": False, "data":{}}, status=status.HTTP_200_OK) 
        
        serializer = ImageCrawlInfoSerializer(crawl)
        return Response({"has_data": True, "data": serializer.data}, status=status.HTTP_200_OK)


class ImageEXIFGetView(APIView):
    """
    获取一张图片的 EXIF 信息
    """
    permission_classes = [IsStaffUser]

    def get(self, request):
        image_id = request.query_params.get("image_id")
        if not image_id:
            return Response({"detail": "参数不全"}, status=status.HTTP_400_BAD_REQUEST)

        if not Image.objects.filter(id=image_id).exists():
            return Response({"detail": "该图片不存在"}, status=status.HTTP_400_BAD_REQUEST)

        exif = ImageEXIF.objects.select_related("image").filter(image_id=image_id).first()
        if not exif:
            return Response(
                {"has_data": False, "data": {}},
                status=status.HTTP_200_OK,
            )

        ser = ImageEXIFSerializer(exif)
        return Response(
            {"has_data": True, "data": ser.data},
            status=status.HTTP_200_OK,
        )


class ImagePreprocessInfoHWGetView(APIView):
    """
    获取一张图片的预处理信息
    """
    permission_classes = [IsStaffUser]

    def get(self, request):
        image_id = request.query_params.get("image_id")
        if not image_id:
            return Response({"detail": "参数不全"}, status=status.HTTP_400_BAD_REQUEST)

        if not Image.objects.filter(id=image_id).exists():
            return Response({"detail": "该图片不存在"}, status=status.HTTP_400_BAD_REQUEST)

        info = (
            ImagePreprocessInfoHW.objects
            .select_related("image")
            .filter(image_id=image_id)
            .first()
        )
        if not info:
            return Response(
                {"has_data": False, "data": {}},
                status=status.HTTP_200_OK,
            )

        ser = ImagePreprocessInfoHWSerializer(info)
        return Response(
            {"has_data": True, "data": ser.data},
            status=status.HTTP_200_OK,
        )


ALLOWED_ARCHIVE_EXTS = {".zip", ".tar", ".tar.gz", ".tgz"}

def is_allowed_archive(filename: str) -> bool:
    name = filename.lower()
    return (
        name.endswith(".zip")
        or name.endswith(".tar")
        or name.endswith(".tar.gz")
        or name.endswith(".tgz")
        or os.path.splitext(name)[1] in ALLOWED_ARCHIVE_EXTS
    )


class BulkUploadJobView(APIView):

    permission_classes = [IsStaffUser]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):

        # 接收参数
        upload = request.FILES.get("archive_file")
        job_type = request.data.get("job_type")
        if not upload:
            return Response({"detail": "缺少文件字段 archive_file"}, status=status.HTTP_400_BAD_REQUEST)
        if not job_type:
            return Response({"detail": "缺少文件字段 job_type"}, status=status.HTTP_400_BAD_REQUEST)
        
        if job_type not in ["IMAGE_ONLY", "IMAGE_JSON"]:
            return Response({"detail": "job_type的值不合法"}, status=status.HTTP_400_BAD_REQUEST)
        
        # 校验，文件类型、文件大小
        if not is_allowed_archive(upload.name):
            return Response({"detail": "不支持的压缩包格式（仅支持 zip）"}, status=400)

        single_limit_mb =  5 * 1024  # 默认 5 GB限制
        if upload.size and upload.size > single_limit_mb * 1024 * 1024:
            return Response({"detail": f"文件过大，超过上限 {single_limit_mb} MB"}, status=400)


        # 入库：先保存，在入库
        # —— 关键：先在 Storage 层稳定保存，并生成“短且安全”的文件名 ——
        ext = (os.path.splitext(upload.name)[1] or ".zip").lower()
        safe_name = f"{uuid.uuid4().hex}{ext}"
        storage_relpath = os.path.join("bulk_archives", safe_name)

        try:
            # 读到内存再保存（如超大文件可改用 chunks() 流式写入）
            if hasattr(upload, "multiple_chunks") and upload.multiple_chunks():
                stored_name = storage_relpath
                with default_storage.open(stored_name, "wb") as out:
                    for chunk in upload.chunks():
                        out.write(chunk)
            else:
                stored_name = default_storage.save(storage_relpath, ContentFile(upload.read()))

            # —— 再写数据库，注意这里传“字符串存储名”，不会触发二次文件操作 ——
            with transaction.atomic():
                job = BulkUploadJob.objects.create(
                    uploader=request.user if request.user.is_authenticated else None,
                    archive_file=stored_name,          # <— 传字符串！
                    status="PENDING",
                    job_type = job_type,
                )

        except Exception as e:
            traceback.print_exc()
            # 回滚文件，避免孤儿文件
            try:
                if 'stored_name' in locals() and default_storage.exists(stored_name):
                    default_storage.delete(stored_name)
            except Exception:
                pass
            return Response({"detail": f"创建任务失败：{e}"}, status=500)



        # 调度任务

        try:
            process_bulk_archive.delay(str(job.id))
        except Exception as e:
            job.status = "FAILED"
            job.message = f"调度任务失败：{e}"
            job.save(update_fields=["status", "message"])
            return Response({"detail": "后台任务调度失败，请稍后重试"}, status=503)

        return Response({"job_id": str(job.id)}, status=201)


    def get(self, request):
        """
        获取任务列表
        """
        qs = BulkUploadJob.objects.all()
        serializer = BulkUploadJobSerializer(qs, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


    def delete(self, request):
        """
        删除超过30日的任务记录
        """
        cutoff = timezone.now() - timedelta(days=30)

        qs = BulkUploadJob.objects.filter(finished_at__isnull=False, finished_at__lt=cutoff)
        count = qs.count()
        qs.delete()

        return Response({"count": count}, status=status.HTTP_200_OK)



class BulkUploadExportView(APIView):

    permission_classes = [IsStaffUser]

    def get(self, request):
        """
        导出任务日志到txt文件
        """
        job_id = request.query_params.get("job_id")

        if not job_id:
            return Response({"detail": "缺少文件字段 job_id"}, status=status.HTTP_400_BAD_REQUEST)
        
        job = BulkUploadJob.objects.filter(id=job_id).first()

        if not job:
            return Response({"detail": "该任务不存在"}, status=status.HTTP_400_BAD_REQUEST)

        if job.status not in ("SUCCESS", "FAILED"):
            return Response({"detail": "该任务未完成"}, status=status.HTTP_400_BAD_REQUEST)

        filename = f"logs_{job.id}"
        qs = BulkUploadItem.objects.filter(job=job).order_by("id")

        def line_iter():
            status = job.status or ""
            message = job.message or ""
            total = job.total_files or 0
            created = job.created_count or 0
            failed = job.failed_count or 0
            yield f"{job.id} [{status}] [{message}]：共 {total} 张照片，入库{created}张，未入库{failed}张；\n"

            for item in qs.iterator(chunk_size=1000):
                origin_name = item.original_path or ""
                result = item.result or ""
                reason = item.reason or ""
                # 一行：origin_name result Reason
                yield f"{origin_name} {result} {reason}\n"

        resp = StreamingHttpResponse(line_iter(), content_type="text/plain; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{filename}.txt"'
        return resp


IMPORT_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif"}
CSV_FILE_KEY_CANDIDATES = (
    "file_name", "filename", "image", "image_name", "file", "asset", "name", "文件名", "图片名", "图片",
)


def _decode_csv_bytes(raw_bytes: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def _parse_metadata_csv(raw_bytes: bytes):
    """Parse metadata.csv -> (by_name_map, by_stem_map, custom_columns, row_count)."""
    text = _decode_csv_bytes(raw_bytes)
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return {}, {}, [], 0
    fields = [f.strip() for f in reader.fieldnames if f and f.strip()]
    key_col = None
    lower_map = {f.lower(): f for f in fields}
    for candidate in CSV_FILE_KEY_CANDIDATES:
        if candidate.lower() in lower_map:
            key_col = lower_map[candidate.lower()]
            break
    if not key_col:
        key_col = fields[0]

    custom_cols = [f for f in fields if f != key_col]
    by_name = {}
    by_stem = {}
    row_count = 0
    for row in reader:
        raw_name = (row.get(key_col) or "").strip()
        if not raw_name:
            continue
        row_count += 1
        meta = {}
        for col in custom_cols:
            val = row.get(col)
            if val is not None:
                cleaned = val.strip()
                if cleaned != "":
                    meta[col] = cleaned
        base = Path(raw_name.replace("\\", "/")).name
        by_name[base.lower()] = meta
        by_stem[Path(base).stem.lower()] = meta
    return by_name, by_stem, custom_cols, row_count


def _lookup_csv_meta(filename: str, by_name: dict, by_stem: dict) -> dict:
    base = Path(filename.replace("\\", "/")).name
    if base.lower() in by_name:
        return dict(by_name[base.lower()])
    stem = Path(base).stem.lower()
    if stem in by_stem:
        return dict(by_stem[stem])
    return {}


class DatasetImportView(APIView):
    """
    标准数据集导入接口：
    支持两种模式（均直接归属到指定 dataset_id，无需异步队列）：
    1. ZIP 压缩包（archive）：images/ 文件夹（或根目录）图片 + 可选 metadata.csv（任意自定义列自动存入 Image.metadata）
    2. 多图直接上传（files）+ 可选 metadata_file（CSV）
    支持 dry_run=1 先预览解析结果与自定义字段。
    """

    permission_classes = [IsStaffUser]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        dataset_id = request.data.get("dataset_id")
        if not dataset_id:
            return Response({"detail": "请先选择目标数据集"}, status=status.HTTP_400_BAD_REQUEST)
        dataset = DataSet.objects.filter(pk=dataset_id).first()
        if not dataset:
            return Response({"detail": "目标数据集不存在"}, status=status.HTTP_404_NOT_FOUND)

        dry_run = str(request.data.get("dry_run", "")).lower() in ("1", "true", "yes")
        archive = request.FILES.get("archive")
        direct_files = request.FILES.getlist("files")
        metadata_file = request.FILES.get("metadata_file")

        if not archive and not direct_files:
            return Response({"detail": "请上传数据集 ZIP 包或图片文件"}, status=status.HTTP_400_BAD_REQUEST)

        by_name, by_stem, custom_cols, csv_rows = {}, {}, [], 0
        image_entries = []  # list of (display_name, raw_bytes)
        errors = []

        if archive:
            if not archive.name.lower().endswith(".zip"):
                return Response({"detail": "压缩包仅支持 .zip 格式"}, status=status.HTTP_400_BAD_REQUEST)
            try:
                archive_bytes = archive.read()
                with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as zf:
                    csv_candidate = None
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        norm = info.filename.replace("\\", "/")
                        parts = [p for p in norm.split("/") if p]
                        if not parts or any(p.startswith("__MACOSX") or p.startswith(".") for p in parts):
                            continue
                        fname = parts[-1]
                        ext = Path(fname).suffix.lower()
                        if ext == ".csv" and csv_candidate is None:
                            csv_candidate = info
                        elif ext in IMPORT_IMAGE_EXTS:
                            image_entries.append((fname, zf.read(info.filename)))
                    if csv_candidate is not None:
                        by_name, by_stem, custom_cols, csv_rows = _parse_metadata_csv(zf.read(csv_candidate.filename))
            except zipfile.BadZipFile:
                return Response({"detail": "ZIP 文件损坏或格式无效"}, status=status.HTTP_400_BAD_REQUEST)
        else:
            if metadata_file is not None:
                by_name, by_stem, custom_cols, csv_rows = _parse_metadata_csv(metadata_file.read())
            for uploaded in direct_files:
                fname = Path(uploaded.name.replace("\\", "/")).name
                ext = Path(fname).suffix.lower()
                if ext not in IMPORT_IMAGE_EXTS:
                    errors.append({"file": fname, "reason": "不支持的图片格式"})
                    continue
                image_entries.append((fname, uploaded.read()))

        if not image_entries and not errors:
            return Response({"detail": "未识别到任何有效图片文件（支持 jpg/png/webp/bmp/tiff）"}, status=status.HTTP_400_BAD_REQUEST)

        matched_meta_count = sum(1 for fname, _ in image_entries if _lookup_csv_meta(fname, by_name, by_stem))

        if dry_run:
            preview_rows = [
                {"file_name": fname, "metadata": _lookup_csv_meta(fname, by_name, by_stem)}
                for fname, _ in image_entries[:8]
            ]
            return Response({
                "dry_run": True,
                "dataset_id": dataset.pk,
                "dataset_name": dataset.name,
                "total_images": len(image_entries),
                "csv_rows": csv_rows,
                "matched_metadata": matched_meta_count,
                "metadata_keys": custom_cols,
                "preview": preview_rows,
                "errors": errors[:20],
            }, status=status.HTTP_200_OK)

        created_count = 0
        reused_count = 0
        failed_count = len(errors)

        for fname, img_bytes in image_entries:
            if len(img_bytes) > MAX_SIZE_MB * 1024 * 1024:
                failed_count += 1
                errors.append({"file": fname, "reason": f"超过 {MAX_SIZE_MB} MB 限制"})
                continue
            try:
                with PILImage.open(io.BytesIO(img_bytes)) as im:
                    im.verify()
                with PILImage.open(io.BytesIO(img_bytes)) as im:
                    width, height = im.size
                    img_format = (im.format or "").upper()
            except (UnidentifiedImageError, Exception):
                failed_count += 1
                errors.append({"file": fname, "reason": "无效图片或文件已损坏"})
                continue

            checksum = hashlib.sha256(img_bytes).hexdigest()
            row_meta = _lookup_csv_meta(fname, by_name, by_stem)
            existing = Image.objects.filter(checksum_sha256=checksum).first()

            if existing:
                existing.datasets.add(dataset)
                if row_meta:
                    merged = {**(existing.metadata or {}), **row_meta}
                    existing.metadata = merged
                    existing.save(update_fields=["metadata"])
                reused_count += 1
            else:
                new_img = Image.objects.create(
                    file=ContentFile(img_bytes, name=fname),
                    uploader=request.user,
                    original_name=fname[:255],
                    size_bytes=len(img_bytes),
                    image_format=img_format,
                    width=width,
                    height=height,
                    checksum_sha256=checksum,
                    metadata=row_meta,
                )
                new_img.datasets.add(dataset)
                created_count += 1

        return Response({
            "dry_run": False,
            "dataset_id": dataset.pk,
            "dataset_name": dataset.name,
            "total_images": len(image_entries),
            "created_count": created_count,
            "reused_count": reused_count,
            "failed_count": failed_count,
            "matched_metadata": matched_meta_count,
            "metadata_keys": custom_cols,
            "errors": errors[:50],
        }, status=status.HTTP_200_OK)


