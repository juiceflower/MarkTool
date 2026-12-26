import zipfile, time, io, json, hashlib
from pathlib import Path
from PIL import Image as PILImage, UnidentifiedImageError
from celery import shared_task
from django.utils import timezone
from django.core.files.base import ContentFile
from .models import BulkUploadJob, BulkUploadItem
from .models import Image, ImageCrawlInfo, ImageEXIF, ImagePreprocessInfoHW
from .models import ImageSource, ImageCategory, DataSet


# 进度节流：每隔 N 条或 T 秒刷新一次 job 字段，避免频繁写库
PROGRESS_FLUSH_EVERY = 20
PROGRESS_FLUSH_SECONDS = 0.5
_last_flush_ts = time.time()

def _flush_progress_if_needed(job, force=False):
    global _last_flush_ts
    now = time.time()
    if force or (job.processed_files % PROGRESS_FLUSH_EVERY == 0) or (now - _last_flush_ts >= PROGRESS_FLUSH_SECONDS):
        job.save(update_fields=["processed_files", "created_count", "failed_count"])
        job.refresh_from_db(fields=["failed_count", "processed_files", "created_count"])
        _last_flush_ts = now


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"} # 允许的图片格式
@shared_task(bind=True, ignore_result=False)
def process_bulk_archive(self, job_id: str):
    # 1） 入口
    # - 输入：job_id
    # - 目标：解压压缩包，解析数据并入库


    # 2） 读取任务
    # - 从数据库中读取BulkuploadJob
    job = BulkUploadJob.objects.get(id=job_id)
    # - 对任务的状态进行判断，防止重复执行
    if job.status == "PROCESSING":
        return {"job_id": str(job.id), "status": "ALREADY_PROCESSING"}
    if job.status in ("SUCCESS", "FAILED", "CANCELED"):
        return {"job_id": str(job.id), "status": f"TERMINAL_{job.status}"}
    # - 获取压缩包的物理路径
    archive_path = job.archive_file.path if job.archive_file else None
    if not archive_path:
        job.status = "FAILED"
        job.message = "归档文件缺失或未保存"
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "message", "finished_at"])
        return {"job_id": str(job.id), "status": "FAILED_NO_ARCHIVE"}
    # - 将任务状态置为 PROCESSING，记录start_at
    job.status = "PROCESSING"
    job.started_at = timezone.now()
    job.message = ""
    # - 初始化统计变量
    job.total_files = 0
    job.processed_files = 0
    job.created_count = 0
    job.failed_count = 0
    job.save(update_fields=[
        "status", 
        "started_at", 
        "message",
        "total_files",
        "processed_files",
        "created_count",
        "failed_count",
    ])


    # 3） 枚举压缩包内容并建立索引
    images_map = {}  # stem -> {"name": 原始条目名, "size": 大小字节, "ext": 扩展名}
    jsons_map  = {}  # stem -> {"name": 原始条目名, "size": 大小字节}
    # - 判断压缩文件类型
    lower_path = archive_path.lower()
    if lower_path.endswith(".zip"):
        with zipfile.ZipFile(archive_path, "r") as zf:
            # - - 遍历压缩包内所有文件，忽略目录条目
            for info in zf.infolist():
                if info.is_dir():
                    continue
                # - - 归一化文件名：仅取文件名（假设单层目录），去掉首尾空白
                fname = Path(info.filename.strip()).name
                if not fname:
                    continue
                ext = Path(fname).suffix.lower()
                stem = Path(fname).stem  # 保留原大小写（你已约定完全同名）
                # - - 对文件进行分类，建立图片文件和json的映射
                if ext in IMAGE_EXTS:
                    images_map[stem] = {"name": info.filename, "size": info.file_size, "ext": ext}
                elif ext == ".json":
                    jsons_map[stem] = {"name": info.filename, "size": info.file_size}
    else:
        job.status = "FAILED"
        job.message = "不支持的压缩包格式（仅支持 zip）"
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "message", "finished_at"])
        return {"job_id": str(job.id), "status": "FAILED_UNSUPPORTED_ARCHIVE"}


    # 4） 初步统计
    image_stems = set(images_map.keys())
    json_stems  = set(jsons_map.keys())
    job.total_files = len(images_map) 
    if job.job_type == "IMAGE_JSON":
        only_images = image_stems - json_stems     # 孤立图片
        only_jsons  = json_stems  - image_stems    # 孤立JSON
        image_stems = image_stems & json_stems # 图片+JSON
        job.total_files += len(only_jsons)
        job.save(update_fields=["total_files"])
        # - - 孤立的json的文件，记录错误信息
        for stem in sorted(only_jsons):
            entry = jsons_map[stem]
            BulkUploadItem.objects.create(
                job=job,
                original_path=entry["name"],
                result="FAILED",
                reason="孤立 JSON（缺少同名图片）",
            )
            job.failed_count += 1
            job.processed_files += 1
            _flush_progress_if_needed(job)
        # - - 孤立图片，记录错误信息
        for stem in sorted(only_images):
            entry = images_map[stem]
            BulkUploadItem.objects.create(
                job=job,
                original_path=entry["name"],
                result="FAILED",
                reason="孤立 图片（缺少同名JSON）",
            )
            job.failed_count += 1
            job.processed_files += 1
            _flush_progress_if_needed(job)
    job.save(update_fields=["total_files", "processed_files", "failed_count"])


    # 5）图片处理
    with zipfile.ZipFile(archive_path, "r") as zf:
        # - 对于初步筛选的图片
        for item in image_stems:
            img_entry = images_map[item]
            json_entry = jsons_map.get(item)
            # - - 读入图片二进制，做基本校验：文件有效性
            img_bytes = zf.read(img_entry["name"])
            try:
                buf = io.BytesIO(img_bytes)
                with PILImage.open(buf) as im:
                    width, height = im.size
                    img_format = (im.format or "").upper()
            except UnidentifiedImageError:
                BulkUploadItem.objects.create(
                    job=job, original_path=img_entry["name"], result="FAILED",
                    reason="无效图片或文件已损坏",
                )
                job.failed_count += 1
                job.processed_files += 1
                _flush_progress_if_needed(job)
                continue
            # - - 读入json文本，解析为dict
            meta_dict = {}
            if job.job_type == "IMAGE_JSON":
                try:
                    raw = zf.read(json_entry["name"])
                    meta_dict = json.loads(raw.decode("utf-8"))
                except Exception as e:
                    BulkUploadItem.objects.create(
                        job=job, original_path=img_entry["name"], result="FAILED",
                        reason=f"JSON 解析失败: {e}",
                    )
                    job.failed_count += 1
                    job.processed_files += 1
                    _flush_progress_if_needed(job)
                    continue
            # - - 计算图片SHA256，用于去重
            checksum = hashlib.sha256(img_bytes).hexdigest()
            existing = None
            try:
                existing = Image.objects.get(checksum_sha256=checksum)
            except Image.DoesNotExist:
                existing = None
            # - - 入库
            try:
                if existing:
                    # 去重命中：不新建，按“未入库图片”计入 failed_count
                    BulkUploadItem.objects.create(
                        job=job,
                        original_path=img_entry["name"],
                        result="FAILED",
                        reason="重复图片（按校验和去重）",
                        image=existing,
                    )
                    job.failed_count += 1
                else:
                    # - - - 创建Image记录
                    content = ContentFile(img_bytes, name=Path(img_entry["name"]).name)
                    new_img = Image.objects.create(
                        file=content,
                        uploader=job.uploader, 
                        original_name=Path(img_entry["name"]).name[:255],
                        checksum_sha256 = checksum,
                    )
                    # - - - 将JSON中的元信息写入对应的表
                    if job.job_type == "IMAGE_JSON":
                        original_url = meta_dict.get("original_url")
                        download_url = meta_dict.get("download_url")
                        title = meta_dict.get("title")
                        views = meta_dict.get("views")
                        downloads = meta_dict.get("downloads")
                        tags = meta_dict.get("tags")

                        camera = meta_dict.get("camera")
                        iso = meta_dict.get("iso")
                        shutter_speed = meta_dict.get("shutter_speed")
                        lens = meta_dict.get("lens")

                        exposure = meta_dict.get("exposure")
                        dynamic_range = meta_dict.get("dynamic_range")
                        contrast = meta_dict.get("contrast")
                        semantics = meta_dict.get("semantics")

                        if original_url:
                            ImageCrawlInfo.objects.create(image=new_img, original_url=original_url, download_url=download_url,
                                                    title=title, views=views, downloads=downloads, tags=tags)
                        if camera:
                            ImageEXIF.objects.create(image=new_img, camera=camera, iso=iso, shutter_speed=shutter_speed, lens=lens)
                        if semantics:
                            ImagePreprocessInfoHW.objects.create(image=new_img, exposure=exposure, dynamic_range=dynamic_range, contrast=contrast, semantics=semantics)
                        
                        category_name = meta_dict.get("category")
                        source_name = meta_dict.get("source")
                        datasets_name = meta_dict.get("datasets")

                        category = None
                        source = None
                        datasets = None
                        if category_name:
                            category = ImageCategory.objects.filter(name=category_name).first()
                        if source_name:
                            source = ImageSource.objects.filter(name=source_name).first()
                        if datasets_name:
                            datasets =  DataSet.objects.filter(name=datasets_name).first()

                        if category:
                            new_img.category = category
                        if source:
                            new_img.source = source
                        if datasets:
                            new_img.datasets.add(datasets)
                        new_img.save()
                        

                        
                    # - - - 增加BulkUploadItem
                    BulkUploadItem.objects.create(
                        job=job,
                        result="CREATED",
                        reason="",
                        original_path=img_entry["name"],
                        image=new_img,
                    )
                    job.created_count += 1
            except Exception as e:
                BulkUploadItem.objects.create(
                    job=job,
                    original_path=img_entry["name"],
                    result="FAILED",
                    reason=f"入库异常：{e}",
                )
                job.failed_count += 1
            job.processed_files += 1
            _flush_progress_if_needed(job)    
        _flush_progress_if_needed(job, force=True)


    # 6） 完成与收尾
    job.status = "SUCCESS"
    job.message = "完成" if job.failed_count == 0 else f"完成（含错误项 {job.failed_count} 条）"
    job.finished_at = timezone.now()
    job.save(update_fields=[
        "processed_files",
        "created_count",
        "failed_count",
        "finished_at",
        "status",
        "message",
    ])
