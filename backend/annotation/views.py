import os, io, tempfile, json
from pathlib import Path
from datetime import datetime
from zipfile import ZipFile, ZIP_DEFLATED
from collections import defaultdict, Counter
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from slugify import slugify

from django.http import StreamingHttpResponse, HttpResponse
from django.utils.encoding import escape_uri_path
from django.utils import timezone
from django.utils.timezone import now
from django.contrib.auth import get_user_model
from django.db import transaction, IntegrityError
from django.db.models import F, Q
from django.db.models.functions import Random
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated

from user.utils import IsStaffUser, StandardPagination
from user.models import UserInfo
from image.models import DataSet, ImageCategory, Image, ImagePreprocessInfoHW
from image.serializers import ImageSerializer

from .models import AnnotatorProfile, AnnotationTask, TaskTargetImage
from .models import LabeledImage, UserTask, AnnotationTemplate
from .models import AnnotationRecord, ComparisonPair, SampleAdjudication, TaskTargetPair
from .serializers import AnnotatorProfileSerializer, AnnotationTaskSerializer
from .serializers import UserTaskSerializer, UserTaskSelfSerializer, AnnotationTemplateSerializer
from .serializers import ImageCurrentUserTaskSerializer
from .workflow import (
    assign_annotators, assignment_sample_ids_map, assignment_sample_links,
    completion_map, normalize_answer, prior_sample_assignees, task_samples, task_templates,
    validate_template,
)
from .batching import evaluate_user_task_gold


def pair_data(link, assignment_id=None):
    pair = link.pair
    sides = [
        {**ImageCurrentUserTaskSerializer(pair.first_image).data, "side": "FIRST"},
        {**ImageCurrentUserTaskSerializer(pair.second_image).data, "side": "SECOND"},
    ]
    if assignment_id is not None:
        key = f"{assignment_id}:{pair.pk}".encode()
        if sha256(key).digest()[0] % 2:
            sides.reverse()
    return {
        "id": pair.pk,
        "pair_id": pair.pk,
        "original_name": f"{pair.first_image.original_name or pair.first_image_id} / "
                         f"{pair.second_image.original_name or pair.second_image_id}",
        "file_url": sides[0]["file_url"],
        "sides": sides,
        "rejected": getattr(link, "rejected", False),
    }


def pair_ids(data, task):
    if not isinstance(data, list) or len(data) != task.image_count:
        raise ValidationError(f"需要配置 {task.image_count} 个图片对")
    pairs = []
    for pair in data:
        if (not isinstance(pair, list) or len(pair) != 2
                or any(type(value) is not int or value < 1 for value in pair) or pair[0] == pair[1]):
            raise ValidationError("每个图片对需要两个不同的图片 ID")
        pairs.append(tuple(sorted(pair)))
    if len(set(pairs)) != len(pairs):
        raise ValidationError("存在重复的图片对")
    image_ids = {image_id for pair in pairs for image_id in pair}
    if Image.objects.filter(datasets=task.dataset, id__in=image_ids).count() != len(image_ids):
        raise ValidationError("图片对的两张图片都必须属于任务数据集")
    return pairs


class AnnotatorProfileView(APIView):
    
    permission_classes = [IsStaffUser]

    def get(self, request):
        if request.query_params.get("batch") == "1":
            search = (request.query_params.get("search") or "").strip()
            include_staff = request.query_params.get("include_staff") == "1"
            UserModel = get_user_model()
            users_qs = UserModel.objects.all().order_by("id")
            if not include_staff:
                users_qs = users_qs.filter(is_staff=False)
            if search:
                users_qs = users_qs.filter(
                    Q(username__icontains=search) | Q(email__icontains=search)
                )
            users = list(users_qs)
            user_ids = [u.id for u in users]

            profile_map = {
                p.user_id: p
                for p in AnnotatorProfile.objects
                .filter(user_id__in=user_ids)
                .select_related("user")
                .prefetch_related("datasets", "categories")
            }

            completed_user_tasks = Counter(
                UserTask.objects.filter(user_id__in=user_ids, status="COMPLETED")
                .values_list("user_id", flat=True)
            )
            ongoing_user_tasks = Counter(
                UserTask.objects.filter(user_id__in=user_ids, status="ONGOING")
                .values_list("user_id", flat=True)
            )
            submitted_samples = defaultdict(set)
            for uid, ut_id, img_id, pair_id in AnnotationRecord.objects.filter(
                user_task__user_id__in=user_ids,
                user_task__status="COMPLETED",
            ).values_list("user_task__user_id", "user_task_id", "image_id", "pair_id"):
                sample_key = ("pair", pair_id) if pair_id is not None else ("image", img_id)
                submitted_samples[uid].add((ut_id, sample_key))

            results = []
            for user_obj in users:
                profile = profile_map.get(user_obj.id)
                if not profile and not include_staff:
                    continue
                serialized = AnnotatorProfileSerializer(profile).data if profile else {
                    "user": user_obj.id,
                    "username": user_obj.username,
                    "has_task": False,
                    "completed_tasks": 0,
                    "timeout_tasks": 0,
                    "failed_photos": 0,
                    "datasets": [],
                    "categories": [],
                }
                sample_count = len(submitted_samples[user_obj.id])
                results.append({
                    **serialized,
                    "id": user_obj.id,
                    "username": user_obj.username,
                    "email": user_obj.email,
                    "is_staff": user_obj.is_staff,
                    "status": user_obj.is_active,
                    "has_task": bool((profile.has_task if profile else False) or ongoing_user_tasks[user_obj.id] > 0),
                    "completed_user_tasks": completed_user_tasks[user_obj.id],
                    "submitted_samples": max((profile.completed_tasks or 0) if profile else 0, sample_count),
                })
            return Response({"count": len(results), "results": results}, status=status.HTTP_200_OK)

        user_id = request.query_params.get("user_id")
        if not user_id:
            return Response({"detail": "缺少参数：user_id"}, status=status.HTTP_400_BAD_REQUEST)

        profile = (AnnotatorProfile.objects
                   .select_related("user")
                   .prefetch_related("datasets", "categories")
                   .filter(user_id=user_id)
                   .first())
        
        if not profile:
            return Response({"detail": "未找到该用户的标注者信息"}, status=status.HTTP_404_NOT_FOUND)

        serializer = AnnotatorProfileSerializer(profile)

        return Response(serializer.data, status=status.HTTP_200_OK)

    
    def post(self, request):

        user_id = request.data.get("user_id")
        dataset_id = request.data.get("dataset_id")
        category_id = request.data.get("category_id")
        if not user_id:
            return Response({"detail": "缺少参数：user_id"}, status=status.HTTP_400_BAD_REQUEST)

        if not dataset_id and not category_id:
            return Response({"detail": "缺少必要参数"}, status=status.HTTP_400_BAD_REQUEST)

        
        profile = (AnnotatorProfile.objects
                   .select_related("user")
                   .prefetch_related("datasets", "categories")
                   .filter(user_id=user_id)
                   .first())
        
        if not profile:
            return Response({"detail": "未找到该用户的标注者信息"}, status=status.HTTP_404_NOT_FOUND)

        ds = None
        if dataset_id:
            ds = DataSet.objects.filter(id=dataset_id).first()
            if not ds:
                return Response({"detail": "该数据集不存在"}, status=status.HTTP_400_BAD_REQUEST)
            profile.datasets.add(ds)

        cat = None
        if category_id:
            cat = ImageCategory.objects.filter(id=category_id).first()
            if not cat:
                return Response({"detail": "分类不存在"}, status=status.HTTP_400_BAD_REQUEST)
            profile.categories.add(cat)

        profile.save()

        return Response({"detail": f"为用户{user_id}增加了{f"数据集【{ds.name}】," if ds else ""} {f"分类【{cat.name}】" if cat else ""}"}, status=status.HTTP_200_OK)
    

    def delete(self, request):
        user_id = request.data.get("user_id")
        dataset_id = request.data.get("dataset_id")
        category_id = request.data.get("category_id")

        if not user_id:
            return Response({"detail": "缺少参数：user_id"}, status=status.HTTP_400_BAD_REQUEST)

        if not dataset_id and not category_id:
            return Response({"detail": "缺少必要参数：至少提供 dataset_id 或 category_id"},
                            status=status.HTTP_400_BAD_REQUEST)

        profile = (AnnotatorProfile.objects
                   .select_related("user")
                   .prefetch_related("datasets", "categories")
                   .filter(user_id=user_id)
                   .first())
        if not profile:
            return Response({"detail": "未找到该用户的标注者信息"}, status=status.HTTP_404_NOT_FOUND)

        # 校验并移除数据集
        ds = None
        if dataset_id:
            ds = DataSet.objects.filter(id=dataset_id).first()
            if not ds:
                return Response({"detail": "数据集不存在"}, status=status.HTTP_400_BAD_REQUEST)
            profile.datasets.remove(ds)

        # 校验并移除分类
        cat = None
        if category_id:
            cat = ImageCategory.objects.filter(id=category_id).first()
            if not cat:
                return Response({"detail": "分类不存在"}, status=status.HTTP_400_BAD_REQUEST)
            profile.categories.remove(cat)

        # 返回简要信息
        return Response({"detail": f"为用户{user_id}移除了{f"数据集【{ds.name}】," if ds else ""} {f"分类【{cat.name}】" if cat else ""}"}, status=status.HTTP_200_OK)


class AnnotatorProfileSelfView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        user = request.user

        profile = (AnnotatorProfile.objects
                   .select_related("user")
                   .prefetch_related("datasets", "categories")
                   .filter(user_id=user.id)
                   .first())
        
        if not profile:
            return Response({"detail": "未找到该用户的标注者信息"}, status=status.HTTP_404_NOT_FOUND)

        serializer = AnnotatorProfileSerializer(profile)

        return Response(serializer.data, status=status.HTTP_200_OK)
        

class AnnotationTaskView(APIView):

    permission_classes = [IsStaffUser]

    def post(self, request):

        name = request.data.get("name")
        description = request.data.get("description")
        dataset_id = request.data.get("dataset_id")
        image_count = request.data.get("image_count")
        annotator_count = request.data.get("annotator_count")

        if not name or not description or not dataset_id or not image_count or not annotator_count:
            return Response(
                {"detail": "缺少必要参数"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        dataset = DataSet.objects.filter(id=dataset_id).first()
        if not dataset:
            return Response(
                {"detail": "数据集不存在"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        sample_type = request.data.get("sample_type", "IMAGE")
        if sample_type not in ("IMAGE", "PAIR"):
            raise ValidationError("不支持的样本类型")

        template_ids = request.data.get("template_ids")
        custom_templates = request.data.get("custom_templates")
        snapshot = None

        with transaction.atomic():
            if template_ids is not None or custom_templates is not None:
                chosen = []
                seen_ids = set()
                if template_ids is not None:
                    if not isinstance(template_ids, list):
                        raise ValidationError("template_ids 必须是列表")
                    existing = {
                        t.id: t
                        for t in AnnotationTemplate.objects.filter(dataset=dataset, id__in=template_ids)
                    }
                    for tid in template_ids:
                        tpl = existing.get(tid)
                        if not tpl or tpl.id in seen_ids:
                            continue
                        if sample_type == "PAIR" and tpl.annotation_type in ("POINT", "BBOX"):
                            raise ValidationError("成对任务不支持单图坐标点或画框题型")
                        if sample_type == "IMAGE" and tpl.annotation_type == "PREFERENCE":
                            raise ValidationError("单图任务不支持成对偏好题型")
                        seen_ids.add(tpl.id)
                        chosen.append(dict(AnnotationTemplateSerializer(tpl).data))

                if custom_templates is not None:
                    if not isinstance(custom_templates, list):
                        raise ValidationError("custom_templates 必须是列表")
                    for raw_tpl in custom_templates:
                        if not isinstance(raw_tpl, dict):
                            raise ValidationError("自定义模板格式无效")
                        validated = validate_template(raw_tpl)
                        kind = validated["annotation_type"]
                        if sample_type == "PAIR" and kind in ("POINT", "BBOX"):
                            raise ValidationError("成对任务不支持单图坐标点或画框题型")
                        if sample_type == "IMAGE" and kind == "PREFERENCE":
                            raise ValidationError("单图任务不支持成对偏好题型")
                        created_tpl = AnnotationTemplate.objects.create(
                            dataset=dataset,
                            is_active=bool(raw_tpl.get("save_to_dataset", False)),
                            **validated,
                        )
                        chosen.append(dict(AnnotationTemplateSerializer(created_tpl).data))

                if not chosen:
                    raise ValidationError("请至少为任务选择或添加一道标注题目")
                if sample_type == "PAIR" and not any(item["annotation_type"] == "PREFERENCE" for item in chosen):
                    raise ValidationError("成对比较任务至少需要包含一道成对偏好题")
                snapshot = chosen

            task = AnnotationTask.objects.create(
                name=name,
                description=description,
                dataset=dataset,
                sample_type=sample_type,
                image_count=image_count,
                annotator_count=annotator_count,
                template_snapshot=snapshot,
                creator=request.user,
            )

        return Response(
            {
                "id": task.id,
                "name": task.name,
                "sample_type": task.sample_type,
                "description": task.description,
                "dataset": task.dataset.id,
                "category": task.category.id if task.category else None,
                "image_count": task.image_count,
                "annotator_count": task.annotator_count,
                "status": task.status,
                "deadline": task.deadline,
                "creator": task.creator.id if task.creator else None,
                "created_at": task.created_at,
                "templates": task.template_snapshot,
            },
            status=status.HTTP_201_CREATED,
        )

    
    def get(self, request):
        task_id = request.query_params.get("task_id")
        if task_id:
            task = AnnotationTask.objects.select_related("dataset", "category", "creator").filter(pk=task_id).first()
            if not task:
                raise NotFound("任务不存在")
            data = AnnotationTaskSerializer(task).data
            data["templates"] = task_templates(task)
            return Response(data)


        if not (request.query_params.get("page_size") and request.query_params.get("page")):
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)

        qs = (AnnotationTask.objects
              .select_related("dataset", "category", "creator")
              .all())

        # --- 过滤条件 ---
        q = request.query_params.get("name")
        if q:
            qs = qs.filter(name__icontains=q)

        dataset_id = request.query_params.get("dataset_id")
        if dataset_id:
            qs = qs.filter(dataset_id=dataset_id)

        category_id = request.query_params.get("category_id")
        if category_id:
            qs = qs.filter(category_id=category_id)

        status_param = request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)

        # 默认按创建时间倒序
        qs = qs.order_by("-created_at", "-id")

        # --- 分页 ---
        paginator = StandardPagination()

        page_qs = paginator.paginate_queryset(qs, request, view=self)
        serializer = AnnotationTaskSerializer(page_qs, many=True)
        return paginator.get_paginated_response(serializer.data)


    @transaction.atomic
    def put(self, request):
        task_id = request.data.get("task_id")
        category_id = request.data.get("category_id")
        image_count = request.data.get("image_count")
        annotator_count = request.data.get("annotator_count")

        if not task_id:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)
        if not category_id and not image_count and not annotator_count:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)
        
        task = AnnotationTask.objects.select_for_update().filter(id=task_id).first()
        if not task:
            return Response({"detail": "未找到该任务"}, status=status.HTTP_404_NOT_FOUND)

        if category_id:
            category = ImageCategory.objects.filter(id=category_id).first()
            if not category:
                return Response({"detail": "未找到该分类"}, status=status.HTTP_404_NOT_FOUND)
            if task.status != "PENDING":
                return Response({"detail": "无法为该任务设置分类"}, status=status.HTTP_400_BAD_REQUEST)
            task.category = category
        
        if image_count:
            if task.status != "PENDING":
                return Response({"detail": "无法为该任务设置标注图片数"}, status=status.HTTP_400_BAD_REQUEST)
            task.image_count = image_count
        
        if annotator_count:
            if task.status != "PENDING" and task.status != "READY":
                return Response({"detail": "无法为该任务设置标注人数"}, status=status.HTTP_400_BAD_REQUEST)
            task.annotator_count = annotator_count
        
        task.save()

        return Response(
            {
                "id": task.id,
                "name": task.name,
                "description": task.description,
                "dataset": task.dataset.id,
                "category": task.category.id if task.category else None,
                "image_count": task.image_count,
                "annotator_count": task.annotator_count,
                "status": task.status,
                "deadline": task.deadline,
                "creator": task.creator.id if task.creator else None,
                "created_at": task.created_at,
            },
            status=status.HTTP_200_OK,
        )


class TaskTargetImageView(APIView):

    permission_classes = [IsStaffUser]

    @transaction.atomic
    def post(self, request):

        task_id = request.data.get("task_id")

        if not task_id:
            return Response({"detail": "缺少参数：task_id"}, status=status.HTTP_400_BAD_REQUEST)
        
        task = AnnotationTask.objects.select_for_update().filter(id=task_id).first()

        if not task:
            return Response({"detail": "未找到该任务"}, status=status.HTTP_404_NOT_FOUND)

        if task.status != "PENDING":
            return Response({"detail": "无法为该任务分配图片"}, status=status.HTTP_400_BAD_REQUEST)
        if not task.dataset:
            return Response({"detail": "该任务未设置数据集"}, status=status.HTTP_404_NOT_FOUND)
        if task.image_count < 1:
            return Response({"detail": "该任务的图片数设置不正确"}, status=status.HTTP_400_BAD_REQUEST)

        DataSet.objects.select_for_update().get(pk=task.dataset_id)
        templates = task_templates(task)
        if task.sample_type == "PAIR":
            if not templates:
                raise ValidationError("请先为数据集配置成对偏好模板")
            pairs = [
                ComparisonPair.objects.get_or_create(
                    dataset=task.dataset, first_image_id=first, second_image_id=second
                )[0]
                for first, second in pair_ids(request.data.get("pairs"), task)
            ]
            TaskTargetPair.objects.bulk_create([TaskTargetPair(task=task, pair=pair) for pair in pairs])
            if task.template_snapshot is None:
                task.template_snapshot = templates
            task.status = "READY"
            task.save(update_fields=["template_snapshot", "status"])
            return Response({"detail": "图片对已配置", "task_status": task.status, "total_in_task": len(pairs)})

        if "pairs" in request.data:
            raise ValidationError("单图任务不能添加图片对")

        # 排除同数据集中：已被任何任务占用 / 已标注完成的图片
        used_ids = TaskTargetImage.objects.filter(
            task__dataset=task.dataset
        ).values_list("image_id", flat=True)

        labeled_ids = LabeledImage.objects.filter(
            dataset=task.dataset
        ).values_list("image_id", flat=True)

        available_qs = (
            Image.objects.filter(datasets=task.dataset)
            .exclude(id__in=used_ids)
            .exclude(id__in=labeled_ids)
            .distinct()
        )
        if task.category_id:
            available_qs = available_qs.filter(category_id=task.category_id)

        selected_ids = []
        per_cat_counts = {}
        BASE_CATS = ["A", "B", "C"]
        total_need = task.image_count

        # 若未指定分类且数据集恰好使用 A/B/C 分类，保留均衡抽取；否则直接从整个数据集随机抽取
        if not task.category_id and available_qs.filter(category__name__in=BASE_CATS).exists():
            per = total_need // 3
            rem = total_need % 3
            targets = {"A": per, "B": per, "C": per}
            for cat in BASE_CATS:
                if rem <= 0:
                    break
                targets[cat] += 1
                rem -= 1
            per_cat_counts = {c: 0 for c in BASE_CATS}
            for cat in BASE_CATS:
                need = targets[cat]
                if need <= 0:
                    continue
                picked = list(
                    available_qs.filter(category__name=cat)
                    .exclude(id__in=selected_ids)
                    .order_by(Random())
                    .values_list("id", flat=True)[:need]
                )
                selected_ids.extend(picked)
                per_cat_counts[cat] += len(picked)

        # 不足部分从当前数据集其余可用图片补齐（不强制限制 A/B/C）
        if len(selected_ids) < total_need:
            shortage = total_need - len(selected_ids)
            fill_ids = list(
                available_qs.exclude(id__in=selected_ids)
                .order_by(Random())
                .values_list("id", flat=True)[:shortage]
            )
            selected_ids.extend(fill_ids)

        selected_ids = selected_ids[:total_need]

        if not selected_ids:
            return Response(
                {"detail": "没有可分配的图片（数据集内图片均已被占用或已标注完成）"},
                status=status.HTTP_200_OK
            )

        # 写入并置为 READY
        to_create = [TaskTargetImage(task=task, image_id=iid) for iid in selected_ids]
        with transaction.atomic():
            TaskTargetImage.objects.bulk_create(to_create, ignore_conflicts=True)
            after = TaskTargetImage.objects.filter(task=task).count()
            task.status = "READY"
            if task.template_snapshot is None:
                task.template_snapshot = templates
            task.save(update_fields=["status", "template_snapshot"])

        return Response(
            {
                "detail": "图片分配完成",
                "task_id": task.id,
                "total_selected": len(selected_ids),
                "selected_per_category": per_cat_counts,
                "total_in_task": after,
            },
            status=status.HTTP_200_OK,
        )


    def get(self, request):
        task_id = request.query_params.get("task_id")

        if not task_id:
            return Response({"detail": "缺少参数：task_id"}, status=status.HTTP_400_BAD_REQUEST)
        
        task = AnnotationTask.objects.filter(id=task_id).first()

        if not task:
            return Response({"detail": "未找到该任务"}, status=status.HTTP_404_NOT_FOUND)

        if task.sample_type == "PAIR":
            _, links = task_samples(task, include_rejected=True)
            pairs = [pair_data(link) for link in links]
            return Response({"count": len(pairs), "results": pairs})

        qs = (TaskTargetImage.objects
              .filter(task_id=task_id)
              .select_related("image")
              .order_by("id"))

        images = [tti.image for tti in qs]  # 提取 Image 对象
        serializer = ImageSerializer(images, many=True)
        return Response({"count":len(images), "results":serializer.data}, status=status.HTTP_200_OK)


class UserTaskView(APIView):

    permission_classes = [IsStaffUser]

    @transaction.atomic
    def post(self, request):

        task_id = request.data.get("task_id")

        if not task_id:
            return Response({"detail": "缺少参数：task_id"}, status=status.HTTP_400_BAD_REQUEST)
        
        task = AnnotationTask.objects.select_for_update().filter(id=task_id).first()

        if not task:
            return Response({"detail": "未找到该任务"}, status=status.HTTP_404_NOT_FOUND)

        if task.status != "READY":
            return Response({"detail": "无法为该任务分配用户"}, status=status.HTTP_400_BAD_REQUEST)
        if not task.dataset:
            return Response({"detail": "该任务未设置数据集"}, status=status.HTTP_404_NOT_FOUND)
        if task.annotator_count < 1:
            return Response({"detail": "该任务的标注人数设置不正确"}, status=status.HTTP_400_BAD_REQUEST)
        _, targets = task_samples(task)
        if not targets.exists():
            raise ValidationError("任务没有可分配的样本")

        try:
            with transaction.atomic():
                user_ids = assign_annotators(task, task.annotator_count)

                task.status = "ONGOING"
                if task.template_snapshot is None:
                    task.template_snapshot = task_templates(task)
                task.save(update_fields=["status", "template_snapshot"])

                assigned_profiles = (AnnotatorProfile.objects
                                     .select_related("user")
                                     .filter(user_id__in=user_ids)
                                     .order_by("user_id"))

                data = AnnotatorProfileSerializer(assigned_profiles, many=True, context={"request": request}).data

                return Response({
                    "detail": f"已为任务{task.id}分配{task.annotator_count}标注者",
                    "annotators": data
                    }, status=status.HTTP_200_OK)

        
        except IntegrityError:
            return Response({"detail": "并发冲突，请重试"}, status=status.HTTP_409_CONFLICT)


    def get(self, request):

        task_id = request.query_params.get("task_id")
        if not task_id:
            return Response({"detail": "缺少参数：task_id"}, status=status.HTTP_400_BAD_REQUEST)

        task = (
            AnnotationTask.objects
            .select_related("dataset")
            .filter(id=task_id)
            .first()
        )
        if not task:
            return Response({"detail": "未找到该任务"}, status=status.HTTP_404_NOT_FOUND)

        qs = list(
            UserTask.objects
            .filter(task_id=task_id)
            .select_related("user", "task")
            .order_by("id")
        )

        base_items = UserTaskSerializer(qs, many=True).data
        ut_obj_map = {ut.pk: ut for ut in qs}
        user_task_ids = [row["id"] for row in base_items]
        templates = task_templates(task)

        _, required, completed = completion_map(task, user_task_ids)
        per_ut_ids = assignment_sample_ids_map(task, user_task_ids)
        results = []
        for item in base_items:
            my_ids = per_ut_ids.get(item["id"], [])
            item["completed_images"] = sum(completed[item["id"], sample_id] == required for sample_id in my_ids)
            item["total_images"] = len(my_ids)
            ut_obj = ut_obj_map.get(item["id"])
            item["gold_qc"] = evaluate_user_task_gold(ut_obj, templates=templates) if ut_obj else None
            results.append(item)

        return Response({
            "task_id": int(task_id),
            "status": task.status,
            "count": len(results),
            "results": results
        }, status=status.HTTP_200_OK)


class UserTaskSelfView(APIView):

    permission_classes = [IsAuthenticated]
    
    def get(self, request):

        user = request.user

        profile = AnnotatorProfile.objects.filter(user_id=user.id).first()
        if not profile:
            return Response({"detail": "当前用户信息异常"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        has_task = profile.has_task

        # 全部任务（按分配时间倒序，稳定次序用 id 倒序）
        qs = (UserTask.objects
              .filter(user_id=user.id)
              .select_related("task", "task__dataset", "task__category")
              .only(
                  "id", "status", "assigned_at",
                  "task__id", "task__name", "task__description",
                  "task__dataset_id", "task__dataset__name",
                  "task__category_id", "task__category__name",
              )
              .order_by("-assigned_at", "-id"))

        tasks_ser = UserTaskSelfSerializer(qs, many=True)

        # 当前进行中的任务
        current_task = None
        if has_task:
            current = (UserTask.objects
                       .filter(user_id=user.id, status="ONGOING")
                       .select_related("task", "task__dataset", "task__category")
                       .only(
                           "id", "status", "assigned_at",
                           "task__id", "task__name", "task__description",
                           "task__dataset_id", "task__dataset__name",
                           "task__category_id", "task__category__name",
                       )
                       .order_by("-assigned_at", "-id")
                       .first())
            if current:
                current_task = UserTaskSelfSerializer(current)

        return Response({
            "has_task": has_task,
            "current_task": current_task.data if current_task else None,
            "count": qs.count(),
            "tasks": tasks_ser.data,
        }, status=status.HTTP_200_OK)


class AnnotationTemplateView(APIView):
    permission_classes = [IsStaffUser]

    @transaction.atomic
    def post(self, request):
        dataset = DataSet.objects.select_for_update().filter(pk=request.data.get("dataset_id")).first()
        if not dataset:
            raise ValidationError("数据集不存在")
        template = AnnotationTemplate.objects.create(dataset=dataset, **validate_template(request.data))
        return Response(AnnotationTemplateSerializer(template).data)

    def get(self, request):
        dataset_id = request.query_params.get("dataset_id")
        if not DataSet.objects.filter(pk=dataset_id).exists():
            raise ValidationError("数据集不存在")
        templates = AnnotationTemplate.objects.filter(dataset_id=dataset_id, is_active=True).order_by("id")
        data = AnnotationTemplateSerializer(templates, many=True).data
        return Response({"count": len(data), "results": data})

    @transaction.atomic
    def put(self, request):
        template = self.lock_template(request.data.get("template_id"))
        payload = {
            "annotation_type": template.annotation_type,
            "question": request.data.get("question", template.question),
            "options": request.data.get("options", template.options),
            "config": request.data.get("config", template.config),
        }
        for key, value in validate_template(payload).items():
            setattr(template, key, value)
        template.save(update_fields=["question", "options", "config"])
        return Response(AnnotationTemplateSerializer(template).data)

    @transaction.atomic
    def delete(self, request, template_id=None):
        template = self.lock_template(template_id or request.data.get("template_id"))
        template.is_active = False
        template.save(update_fields=["is_active"])
        return Response({"detail": "模板已停用"})

    def lock_template(self, template_id):
        dataset_id = AnnotationTemplate.objects.filter(pk=template_id).values_list("dataset_id", flat=True).first()
        if not dataset_id:
            raise NotFound("模板不存在")
        DataSet.objects.select_for_update().get(pk=dataset_id)
        template = AnnotationTemplate.objects.select_for_update().filter(pk=template_id, is_active=True).first()
        if not template:
            raise NotFound("模板不存在或已停用")
        return template


def active_assignment(request, source, lock=False, allow_readonly=False):
    assignment_id = source.get("user_task_id")
    if not assignment_id:
        raise ValidationError("缺少 user_task_id")
    try:
        assignment = UserTask.objects.select_related("task__dataset", "task__category").get(pk=assignment_id)
    except (UserTask.DoesNotExist, ValueError, TypeError):
        raise NotFound("用户任务不存在")
    if assignment.user_id != request.user.id:
        raise PermissionDenied("无权访问该用户任务")
    if lock:
        # All mutations lock the parent before the assignment, including timeout handling.
        task = AnnotationTask.objects.select_for_update().get(pk=assignment.task_id)
        try:
            assignment = UserTask.objects.select_for_update().get(pk=assignment_id, task=task)
        except UserTask.DoesNotExist:
            raise NotFound("用户任务不存在")
        assignment.task = task
    editable = assignment.status == "ONGOING" and assignment.task.status == "ONGOING"
    if not editable and not (allow_readonly and assignment.status in ("COMPLETED", "TIMED_OUT", "ONGOING")):
        raise ValidationError("任务当前不可标注")
    return assignment


class CurrentUserTaskView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        assignment = active_assignment(request, request.query_params, allow_readonly=True)
        task = assignment.task
        readonly = not (assignment.status == "ONGOING" and task.status == "ONGOING")
        sample, links = assignment_sample_links(assignment, include_rejected=readonly)
        _, required, completed = completion_map(task, [assignment.pk])
        my_ids = [getattr(link, sample + "_id") for link in links]
        semantics = dict(ImagePreprocessInfoHW.objects.filter(image_id__in=my_ids).values_list("image_id", "semantics")) if sample == "image" else {}
        samples = []
        for link in links:
            if sample == "pair":
                row = pair_data(link, assignment.pk)
            else:
                row = ImageCurrentUserTaskSerializer(link.image).data
                row["semantics"] = semantics.get(link.image_id)
            done = completed[assignment.pk, row["id"]]
            row["annotation"] = {
                "completed": done == required,
                "completed_template_ids": sorted(done),
                "total_templates": len(required),
                "done_count": len(done),
            }
            samples.append(row)
        return Response({
            "user_task": {"id": assignment.pk, "status": assignment.status, "assigned_at": assignment.assigned_at},
            "readonly": readonly,
            "task": {
                "id": task.pk,
                "name": task.name,
                "description": task.description,
                "dataset_name": task.dataset.name,
                "category_name": task.category.name if task.category_id else None,
                "status": task.status,
                "sample_type": task.sample_type,
                "template_version": AnnotationTaskSerializer(task).get_template_version(task),
            },
            "templates": task_templates(task),
            "images": samples,
            "summary": {
                "total_images": len(samples),
                "completed_images": sum(row["annotation"]["completed"] for row in samples),
            },
        })

    @transaction.atomic
    def post(self, request):
        assignment = active_assignment(request, request.data, lock=True)
        task = assignment.task
        _, required, completed = completion_map(task, [assignment.pk])
        ids = assignment_sample_ids_map(task, [assignment.pk]).get(assignment.pk, [])
        if not ids or any(completed[assignment.pk, sample_id] != required for sample_id in ids):
            raise ValidationError("存在未完成的标注样本")
        assignment.status = "COMPLETED"
        assignment.save(update_fields=["status"])
        if not UserTask.objects.filter(user_id=assignment.user_id, status="ONGOING").exists():
            AnnotatorProfile.objects.filter(user_id=assignment.user_id).update(has_task=False)
        if not UserTask.objects.filter(task=task, status="ONGOING").exists():
            task.status = "COMPLETED"
            task.save(update_fields=["status"])
        return Response({"detail": "任务提交成功"})


class AnnotationRecordView(APIView):
    permission_classes = [IsAuthenticated]

    def sample_filter(self, assignment, source, include_rejected=False):
        kind, links = assignment_sample_links(assignment, include_rejected=include_rejected)
        other = "pair" if kind == "image" else "image"
        sample_key = kind + "_id"
        sample_id = source.get(sample_key)
        if not sample_id or source.get(other + "_id") is not None:
            raise ValidationError(f"请提供 {sample_key}")
        try:
            belongs = links.filter(**{sample_key: sample_id}).exists()
        except (ValueError, TypeError):
            belongs = False
        if not belongs:
            raise ValidationError("样本不属于当前任务")
        return {sample_key: sample_id}

    def records(self, assignment, sample_filter, templates, include_metadata=False):
        rows = {
            template_id: (answers, coordinate_space)
            for template_id, answers, coordinate_space in AnnotationRecord.objects.filter(
                user_task=assignment, template_id__in=templates, **sample_filter,
            ).values_list("template_id", "answers", "coordinate_space")
        }
        answers = {str(template_id): rows.get(template_id, ([], ""))[0] for template_id in templates}
        if not include_metadata:
            return answers
        return {"records": answers, "point_spaces": {str(key): row[1] for key, row in rows.items() if row[1]}}

    def get(self, request):
        assignment = active_assignment(request, request.query_params, allow_readonly=True)
        readonly = not (assignment.status == "ONGOING" and assignment.task.status == "ONGOING")
        sample_filter = self.sample_filter(assignment, request.query_params, include_rejected=readonly)
        templates = {template["id"] for template in task_templates(assignment.task)}
        return Response(self.records(assignment, sample_filter, templates, request.query_params.get("metadata") == "1"))

    @transaction.atomic
    def post(self, request):
        assignment = active_assignment(request, request.data, lock=True)
        sample_filter = self.sample_filter(assignment, request.data)
        templates = {template["id"]: template for template in task_templates(assignment.task)}
        records = request.data.get("records")
        if not isinstance(records, dict):
            raise ValidationError("records 必须是模板 ID 到答案列表的对象")

        normalized = {}
        for key, values in records.items():
            try:
                template_id = int(key)
            except (TypeError, ValueError):
                raise ValidationError(f"模板 ID 无效：{key}")
            if template_id not in templates or template_id in normalized:
                raise ValidationError(f"模板 {key} 不属于当前任务版本或重复")
            try:
                normalized[template_id] = normalize_answer(templates[template_id], values)
            except ValidationError as error:
                raise ValidationError({"detail": f"模板 {key}：{error.detail[0]}"})

        point_spaces = request.data.get("point_spaces", {})
        if not isinstance(point_spaces, dict):
            raise ValidationError("point_spaces 必须是模板 ID 到坐标系的对象")
        image_points = set()
        for key, space in point_spaces.items():
            point_id = next((tid for tid in normalized if str(tid) == key), None)
            if (space != "IMAGE" or point_id is None or templates[point_id]["annotation_type"] != "POINT"
                    or not normalized[point_id] or "image_id" not in sample_filter):
                raise ValidationError("坐标系只能用于已提交的单图片坐标题")
            image_points.add(point_id)
        if image_points:
            width, height = Image.objects.values_list("width", "height").get(pk=sample_filter["image_id"])
            for template_id in image_points:
                x, y = map(int, normalized[template_id])
                if not width or not height or not (0 <= x < width and 0 <= y < height):
                    raise ValidationError("坐标不在原图范围内")

        for template_id, answers in normalized.items():
            AnnotationRecord.objects.update_or_create(
                user_task=assignment, template_id=template_id, **sample_filter,
                defaults={"answers": answers, "coordinate_space": "IMAGE" if template_id in image_points else ""},
            )
        return Response(self.records(assignment, sample_filter, templates))


class AnnotationTaskReviewView(APIView):

    permission_classes = [IsStaffUser]

    def post(self, request):
        """
        AnnotationTask任务提交
        """
        task_id = request.data.get("task_id")
        if not task_id:
            return Response({"detail": "缺少参数：task_id"}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            # 行级锁，防并发重复提交/状态竞争
            task = (AnnotationTask.objects
                    .select_for_update()
                    .filter(id=task_id)
                    .first())

            if not task:
                return Response({"detail": "未找到该任务"}, status=status.HTTP_404_NOT_FOUND)

            if task.status != "COMPLETED":
                return Response({"detail": "该任务当前状态不可提交"}, status=status.HTTP_400_BAD_REQUEST)

            kind, links = task_samples(task)
            sample_ids = list(links.values_list(kind + "_id", flat=True))
            total_imgs_in_task = len(sample_ids)
            created_count = 0
            if kind == "image":
                existing_ids = set(LabeledImage.objects.filter(
                    dataset=task.dataset, image_id__in=sample_ids
                ).values_list("image_id", flat=True))
                new_images = [
                    LabeledImage(image_id=image_id, dataset=task.dataset)
                    for image_id in sample_ids if image_id not in existing_ids
                ]
                LabeledImage.objects.bulk_create(new_images, ignore_conflicts=True)
                created_count = len(new_images)

            annotator_user_ids = list(
                UserTask.objects.filter(task_id=task.id, status="COMPLETED").values_list("user_id", flat=True)
            )

            annotators_updated = 0
            if annotator_user_ids and total_imgs_in_task >= 0:
                profiles = (AnnotatorProfile.objects
                            .select_for_update()
                            .filter(user_id__in=annotator_user_ids))
                for pf in profiles:
                    # 若允许 TaskTargetImage 为空，则 total_imgs_in_task 可能为 0，此时只会把 has_task 置 False
                    pf.completed_tasks = (pf.completed_tasks or 0) + total_imgs_in_task
                    pf.has_task = False
                AnnotatorProfile.objects.bulk_update(profiles, ["completed_tasks", "has_task"])
                annotators_updated = profiles.count()

            task.status = "REVIEWED"
            task.save(update_fields=["status"])

            return Response({
                "detail": "提交成功",
                "task": {"id": task.id, "status": task.status},
                "labeled_images_created": created_count,
                "annotators_updated": annotators_updated,
                "total_images_in_task": total_imgs_in_task,
            }, status=status.HTTP_200_OK)

    @transaction.atomic
    def delete(self, request):
        task = AnnotationTask.objects.select_for_update().filter(pk=request.data.get("task_id")).first()
        if not task:
            raise NotFound("任务不存在")
        if task.status != "COMPLETED":
            raise ValidationError("仅已完成状态的任务可以排除样本")
        kind, links = task_samples(task)
        sample_key = kind + "_id"
        sample_id = request.data.get(sample_key)
        if not sample_id:
            raise ValidationError(f"缺少 {sample_key}")
        link = links.filter(**{sample_key: sample_id}).first()
        if not link:
            raise NotFound("样本不属于此任务或已被排除")

        if kind == "pair":
            link.rejected = True
            link.save(update_fields=["rejected"])
            return Response({"detail": "已排除图片对，保留原始标注", "pair_id": link.pair_id})

        user_ids = AnnotationRecord.objects.filter(
            user_task__task=task, image_id=link.image_id,
        ).values_list("user_task__user_id", flat=True).distinct()
        affected = AnnotatorProfile.objects.filter(user_id__in=user_ids).update(
            failed_photos=F("failed_photos") + 1,
        )
        link.delete()
        return Response({"detail": "已排除图片，保留原始标注", "image_id": sample_id,
                         "removed_links": 1, "affected_users": affected})

    def put(self, request):
        # Restore a pair before the task review is finalized.
        with transaction.atomic():
            task = AnnotationTask.objects.select_for_update().filter(pk=request.data.get("task_id")).first()
            if not task or task.sample_type != "PAIR" or task.status != "COMPLETED":
                raise ValidationError("只能恢复待审核任务中的图片对")
            pair_id = request.data.get("pair_id")
            updated = task.target_pairs.filter(pair_id=pair_id, rejected=True).update(rejected=False)
            if not updated:
                raise NotFound("未找到已排除的图片对")
        return Response({"detail": "已恢复图片对"})

    def get(self, request):
        task = AnnotationTask.objects.select_related("dataset", "category").filter(
            pk=request.query_params.get("task_id")
        ).first()
        if not task:
            raise NotFound("任务不存在")
        if task.status not in ("COMPLETED", "REVIEWED"):
            raise ValidationError("任务尚未完成")
        kind, links = task_samples(task, include_rejected=True)
        sample_key = kind + "_id"
        sample_id = request.query_params.get(sample_key)
        if not sample_id:
            raise ValidationError(f"缺少 {sample_key}")
        link = links.filter(**{sample_key: sample_id}).first()
        if not link:
            raise NotFound("样本不属于此任务")

        templates = task_templates(task)
        records = AnnotationRecord.objects.select_related("user_task__user").filter(
            user_task__task=task, template_id__in=[template["id"] for template in templates],
            **{sample_key: sample_id},
        ).order_by("id")
        grouped = {}
        for record in records:
            user = record.user_task.user
            group = grouped.setdefault(record.user_task_id, {
                "user_task_id": record.user_task_id,
                "annotator_user_id": user.pk,
                "annotator_user_name": user.get_username(),
                "records": [],
            })
            group["records"].append(self.serialize_record(record))

        data = pair_data(link) if kind == "pair" else self.serialize_image_basic(link.image)
        data["annotations_by_user_task"] = list(grouped.values())

        root_id = task.parent_task_id or task.pk
        adj = SampleAdjudication.objects.select_related("adjudicator").filter(
            task_id=root_id, **{sample_key: sample_id}
        ).first()
        adjudication = {
            "decisions": adj.decisions,
            "note": adj.note,
            "adjudicator": adj.adjudicator.username if adj.adjudicator else None,
            "updated_at": adj.updated_at,
        } if adj else None

        return Response({
            "task": AnnotationTaskSerializer(task).data,
            "templates": templates,
            "image": data,
            "adjudication": adjudication,
        })

    def serialize_record(self, rec: AnnotationRecord):
        return {
            "id": rec.id,
            "template_id": rec.template_id,
            "answers": rec.answers or [],
            "coordinate_space": rec.coordinate_space,
            "updated_at": rec.updated_at,
        }


    def serialize_image_basic(self, img: Image):
        url = img.file.url if getattr(img.file, "url", None) else str(img.file)
        return {
            "id": img.id,
            "original_name": getattr(img, "original_name", None),
            "file": url,
            "file_url": url,
            "size_bytes": getattr(img, "size_bytes", None),
            "image_format": getattr(img, "image_format", None),
            "width": getattr(img, "width", None),
            "height": getattr(img, "height", None),
            "metadata": getattr(img, "metadata", None) or {},
        }


class AnnotationTaskAutoReview(APIView):

    permission_classes = [IsStaffUser]

    CONSISTENCY_THRESHOLD = 0.6

    @transaction.atomic
    def post(self, request):

        task_id = request.data.get("task_id")
        confirm_delete = bool(request.data.get("confirm_delete", False))
        if not task_id:
            return Response({"detail": "缺少参数：task_id"}, status=status.HTTP_400_BAD_REQUEST)

        task = AnnotationTask.objects.select_for_update().filter(id=task_id).first()
        if not task:
            return Response({"detail": "未找到该任务"}, status=status.HTTP_404_NOT_FOUND)
        if task.sample_type == "PAIR":
            raise ValidationError("成对比较任务使用人工审核")
        if task.status != "COMPLETED":
            return Response({"detail": "任务状态必须为已完成（COMPLETED）才能审核"}, status=status.HTTP_400_BAD_REQUEST)

        tti_qs = TaskTargetImage.objects.filter(task_id=task_id).order_by("id")
        image_ids = list(tti_qs.values_list("image_id", flat=True))
        total_images = len(image_ids)

        if total_images == 0:
            return Response({
                "task_id": task_id,
                "total_images": 0,
                "qualified_images": 0,
                "unqualified_images": 0,
                "unqualified_image_ids": [],
                "performed_deletion": False,
                "unqualified_info": []
            }, status=status.HTTP_200_OK)
        
        template_ids = [template["id"] for template in task_templates(task) if template["annotation_type"] == "SINGLE"]
        if not template_ids:
            # 没有 SINGLE 模板则全部视为合格
            return Response({
                "task_id": task_id,
                "total_images": total_images,
                "qualified_images": total_images,
                "unqualified_images": 0,
                "unqualified_image_ids": [],
                "performed_deletion": False,
                "unqualified_info": []
            }, status=status.HTTP_200_OK)

        # 拉取该任务下这些图片的所有 SINGLE 标注记录
        rec_qs = (AnnotationRecord.objects
                  .filter(user_task__task_id=task_id,
                          image_id__in=image_ids,
                          template_id__in=template_ids)
                  .select_related("user_task")
                  .only("image_id", "template_id", "answers", "user_task__user_id")
                  .order_by("id"))

        # 计票 & 参与者
        votes = defaultdict(lambda: defaultdict(Counter))  # image -> template -> Counter(option)
        participants = defaultdict(set)  # image -> {user_id, ...}
        for rec in rec_qs:
            vote_option = None
            if rec.answers:
                for a in rec.answers:
                    if a is not None and str(a).strip() != "":
                        vote_option = str(a)
                        break
            if vote_option is None:
                continue
            votes[rec.image_id][rec.template_id][vote_option] += 1
            if rec.user_task and rec.user_task.user_id:
                participants[rec.image_id].add(rec.user_task.user_id)

         # 判定每张图是否合格 & 收集不合格信息
        qualified_count = 0
        unqualified_image_ids = []
        unqualified_info = []

        for img_id in image_ids:
            image_ok = True
            failed_options = []  # 收集不合格模板的“最高票选项”（或无票）

            for tid in template_ids:
                counter = votes[img_id].get(tid, Counter())
                total_votes = sum(counter.values())

                if total_votes > 0:
                    top_option, top_count = counter.most_common(1)[0]
                    consistency = float(Decimal(top_count / total_votes).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))
                else:
                    top_option, top_count, consistency = None, 0, 0.0

                qualified = (total_votes > 0) and (consistency >= self.CONSISTENCY_THRESHOLD)
                if not qualified:
                    image_ok = False
                    failed_options.append({
                        "template_id": tid,
                        "top_option": top_option,
                        "top_count": top_count,
                        "total_votes": total_votes,
                        "consistency": consistency
                    })

            if image_ok:
                qualified_count += 1
            else:
                unqualified_image_ids.append(img_id)
                unqualified_info.append({
                    "image_id": img_id,
                    "failed_options": failed_options
                })

        # 删除不合格图片 & 更新 failed_photos
        performed_deletion = False
        if unqualified_image_ids and confirm_delete:
            with transaction.atomic():
                # 删除 TaskTargetImage
                deleted_count, _ = TaskTargetImage.objects.filter(
                    task_id=task_id, image_id__in=unqualified_image_ids
                ).delete()
                performed_deletion = deleted_count > 0

                # 按 “人×失败图片数” 增量更新 failed_photos
                if performed_deletion:
                    inc = Counter()
                    for img_id in unqualified_image_ids:
                        for uid in participants.get(img_id, set()):
                            inc[uid] += 1
                    if inc:
                        profiles = (AnnotatorProfile.objects
                                    .select_for_update()
                                    .filter(user_id__in=list(inc.keys())))
                        pf_map = {p.user_id: p for p in profiles}
                        for uid, step in inc.items():
                            p = pf_map.get(uid)
                            if p:
                                AnnotatorProfile.objects.filter(pk=p.pk).update(
                                    failed_photos=F("failed_photos") + step
                                )

        return Response({
            "task_id": task_id,
            "total_images": total_images,
            "qualified_images": qualified_count,
            "unqualified_images": len(unqualified_image_ids),
            "unqualified_image_ids": unqualified_image_ids,
            "performed_deletion": performed_deletion,
            "unqualified_info": unqualified_info
        }, status=status.HTTP_200_OK)


class TaskTimeoutReassignView(APIView):

    permission_classes = [IsStaffUser]


    def post(self, request):
        task_id = request.data.get("task_id")

        if not task_id:
            return Response({"detail": "缺少参数：task_id"}, status=status.HTTP_400_BAD_REQUEST)

        # 非原子部分先做存在性查询（可选）
        task = AnnotationTask.objects.filter(id=task_id).first()
        if not task:
            return Response({"detail": "未找到该任务"}, status=status.HTTP_404_NOT_FOUND)

        if task.status != "ONGOING":
            return Response({"detail": "任务状态必须为进行中（ONGOING）才能执行超时处理"}, status=status.HTTP_400_BAD_REQUEST)

        if not task.dataset:
            return Response({"detail": "该任务未设置数据集"}, status=status.HTTP_404_NOT_FOUND)

        try:
            with transaction.atomic():
                # 再次在事务里锁定任务行，避免并发状态改变
                task = (AnnotationTask.objects
                        .select_for_update()
                        .filter(id=task_id)
                        .first())

                if not task or task.status != "ONGOING":
                    raise ValidationError("任务已结束")

                # 锁定所有未完成用户任务（视为超时集合）
                timed_out_qs = (UserTask.objects
                                .select_for_update()
                                .filter(task_id=task.id, status="ONGOING"))

                timed_out_user_ids = list(timed_out_qs.values_list("user_id", flat=True))
                timed_out_count = len(timed_out_user_ids)

                if timed_out_count == 0:
                    return Response({
                        "detail": "没有未完成的用户任务，无需处理",
                        "removed": 0,
                        "assigned": 0
                    }, status=status.HTTP_200_OK)

                # 任务中当前所有用户（用于候选排除，包含已完成者）
                existing_user_ids = set(
                    UserTask.objects.filter(task_id=task.id).values_list("user_id", flat=True)
                )

                if task.parent_task_id:
                    existing_user_ids.update(prior_sample_assignees(task, task.reannotation_sample_id))
                try:
                    user_ids = assign_annotators(task, timed_out_count, existing_user_ids)
                except ValidationError as error:
                    return Response({
                        "detail": "可用标注者不足，未进行任何操作",
                        "needed": timed_out_count,
                        "available": int(error.detail["available"]),
                    })

                AnnotatorProfile.objects.filter(user_id__in=timed_out_user_ids).update(
                    timeout_tasks=F("timeout_tasks") + 1, has_task=False,
                )
                removed_count = timed_out_qs.filter(user_id__in=timed_out_user_ids).update(status="TIMED_OUT")

                return Response({
                    "detail": f"超时处理完成：移除未完成 {removed_count} 人，已补充分配 {len(user_ids)} 人",
                    "removed_user_ids": timed_out_user_ids,
                    "assigned_user_ids": user_ids
                }, status=status.HTTP_200_OK)

        except IntegrityError:
            return Response({"detail": "并发冲突，请重试"}, status=status.HTTP_409_CONFLICT)


def archive_image_names(images):
    names = {}
    for image in images:
        storage_ext = Path(image.file.name or "").suffix.lower()
        original = Path(image.original_name or "")
        stem = slugify(original.stem).replace("-", "_") if image.original_name else str(image.pk)
        names[image.pk] = (stem or f"image_{image.pk}", original.suffix or storage_ext or ".jpg")

    used_stems = {stem for stem, _ in names.values()}
    duplicates = Counter(stem for stem, _ in names.values())
    result = {}
    for image_id, (stem, extension) in sorted(names.items()):
        if duplicates[stem] > 1:
            stem = f"{stem}_{image_id}"
            while stem in used_stems:
                stem += "_"
            used_stems.add(stem)
        result[image_id] = stem + extension
    return result


class DatasetImagesExportZipView(APIView):

    permission_classes = [IsStaffUser]

    CHUNK_SIZE = 30 * 1024 * 1024 * 1024  # 30GB

    def get(self, request):

        dataset_id = request.query_params.get("dataset_id")
        category_id = request.query_params.get("category_id")
        if not dataset_id:
            return Response({"detail": "缺少参数：dataset_id"}, status=status.HTTP_400_BAD_REQUEST)

        dataset = DataSet.objects.filter(id=dataset_id).first()
        if not dataset:
            return Response({"detail": "未找到该数据集"}, status=status.HTTP_404_NOT_FOUND)

        # 查询该数据集下的所有图片（按你的关系调整：ManyToMany 为 datasets=dataset；如果是外键则为 dataset=dataset）
        qs = Image.objects.filter(datasets=dataset).only("id", "file", "original_name", "image_format")

        file_names = archive_image_names(qs.iterator(chunk_size=1000))
        cat_obj = None
        if category_id:
            # 如果 Image 有外键 category
            qs = qs.filter(category_id=category_id)
            cat_obj = ImageCategory.objects.filter(id=category_id).only("name").first()
            if not cat_obj:
                return Response({"detail": "未找到该分类"}, status=status.HTTP_404_NOT_FOUND)

        total = qs.count()
        if total == 0:
            if category_id:
                return Response({"detail": "该数据集在所选分类下暂无图片可导出"}, status=status.HTTP_404_NOT_FOUND)
            return Response({"detail": "该数据集暂无图片可导出"}, status=status.HTTP_404_NOT_FOUND)


        # 生成下载文件名
        ds_name = getattr(dataset, "name", f"dataset_{dataset.id}")
        safe_name = slugify(ds_name) or f"dataset_{dataset.id}"
        cat_part = ""
        if cat_obj:
            cat_safe = slugify(getattr(cat_obj, "name", f"category_{category_id}")) or f"category_{category_id}"
            cat_part = f"_{cat_safe}"

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        zip_filename = f"{safe_name}{cat_part}_{total}_images_{ts}.zip"


        # 使用临时文件写ZIP，避免内存占用过高
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".zip")
        tmp_path = tmp.name
        tmp.close()  # 将由 ZipFile 重新打开写入

        try:
            with ZipFile(tmp_path, mode="w", compression=ZIP_DEFLATED, compresslevel=6) as zf:
                # 逐个写入图片文件
                for img in qs.iterator(chunk_size=500):
                    arcname = file_names[img.pk]

                    try:
                        # 以二进制方式读取并写入 zip
                        img.file.open("rb")
                        # 为了不把整张图读入内存，分块读取到 BytesIO 再逐块写 zip
                        # 注意：ZipFile 不支持直接分块写入，只能一次性传入数据
                        # 所以这里把文件读入 BytesIO（内存中），适用于中等大小文件；
                        # 如果图片特别大，建议使用 zipstream 方案（下文给出）
                        data = img.file.read()
                        zf.writestr(arcname, data)
                    finally:
                        try:
                            img.file.close()
                        except Exception:
                            pass

            # 定义一个生成器：分块读取临时文件并在传输结束后删除
            def file_iterator(path, chunk_size=self.CHUNK_SIZE):
                with open(path, "rb") as f:
                    while True:
                        chunk = f.read(chunk_size)
                        if not chunk:
                            break
                        yield chunk
                # 读完后删除临时文件
                try:
                    os.remove(path)
                except FileNotFoundError:
                    pass
                except Exception:
                    # 如果这里删除失败，不影响下载；可加后台清理任务兜底
                    pass

            resp = StreamingHttpResponse(file_iterator(tmp_path), content_type="application/zip")
            # 兼容中文文件名
            quoted_name = escape_uri_path(zip_filename)
            resp["Content-Disposition"] = f"attachment; filename=\"{zip_filename.encode('utf-8').decode('latin-1')}\"; filename*=UTF-8''{quoted_name}"
            resp["Content-Length"] = os.path.getsize(tmp_path)
            return resp

        except Exception as e:
            # 失败时清理临时文件
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass
            return Response({"detail": f"导出失败：{e}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DatasetImagesMetaExportView(APIView):
    """
    导出：数据集中所有图片的爬取信息 / EXIF / 预处理信息
    """
    permission_classes = [IsStaffUser]

    def get_export_image_name(self, img) -> str:
        # 典型做法：zip 导出图片时直接使用存储文件的 basename 作为文件名
        # e.g. media/images/uuid.jpg -> uuid.jpg
        return os.path.basename(img.file.name)

    def serialize_image_meta(self, img):
        """
        组装单张图片的三块信息。如果某块缺失，返回空字段。
        """
        crawl = getattr(img, "crawl_info", None)
        exif = getattr(img, "exif", None)
        prep = getattr(img, "preprocess_info", None)

        def dt(v):
            return v.isoformat(sep=" ") if v else None

        return {
            "image_name": self.get_export_image_name(img),  # 用文件名做唯一对应
            # 下面三个块字段名与模型对应；无则为空
            "crawl_info": {
                "original_url": getattr(crawl, "original_url", None),
                "download_url": getattr(crawl, "download_url", None),
                "title": getattr(crawl, "title", None),
                "views": getattr(crawl, "views", None) if crawl else None,
                "downloads": getattr(crawl, "downloads", None) if crawl else None,
                "tags": getattr(crawl, "tags", None) if crawl else None,  # list 原样输出
                "crawled_at": dt(getattr(crawl, "crawled_at", None)) if crawl else None,
            } if crawl else None,
            "exif": {
                "camera": getattr(exif, "camera", None),
                "iso": getattr(exif, "iso", None),
                "shutter_speed": getattr(exif, "shutter_speed", None),
                "lens": getattr(exif, "lens", None),
            } if exif else None,
            "preprocess": {
                "exposure": getattr(prep, "exposure", None),
                "dynamic_range": getattr(prep, "dynamic_range", None),
                "contrast": getattr(prep, "contrast", None),
                "semantics": getattr(prep, "semantics", None),
            } if prep else None,
        }

    def get(self, request):
        dataset_id = request.query_params.get("dataset_id")
        category_id = request.query_params.get("category_id")
        if not dataset_id:
            return Response({"detail": "缺少参数：dataset_id"}, status=status.HTTP_400_BAD_REQUEST)

        dataset = DataSet.objects.filter(id=dataset_id).first()
        if not dataset:
            return Response({"detail": "未找到该数据集"}, status=status.HTTP_404_NOT_FOUND)

        qs = Image.objects.filter(datasets=dataset)

        cat_obj = None
        if category_id:
            cat_obj = ImageCategory.objects.filter(id=category_id).only("name").first()
            if not cat_obj:
                return Response({"detail": "未找到该分类"}, status=status.HTTP_404_NOT_FOUND)
            qs = qs.filter(category_id=category_id)

        total = qs.count()
        if total == 0:
            if category_id:
                return Response({"detail": "该数据集在所选分类下暂无图片可导出"}, status=status.HTTP_404_NOT_FOUND)
            return Response({"detail": "该数据集暂无图片可导出"}, status=status.HTTP_404_NOT_FOUND)

        # 预取一对一，避免 N+1
        qs = qs.select_related("crawl_info", "exif", "preprocess_info").order_by("id")

        # 生成 zip 到内存（若数据极大，建议改为流式 zip）
        buf = io.BytesIO()
        # ZIP_DEFLATED 需要 zlib；一般环境默认有
        with ZipFile(buf, mode="w", compression=ZIP_DEFLATED) as zf:
            for img in qs.iterator(chunk_size=1000):
                img_name = self.get_export_image_name(img)        # e.g.  uuid.jpg
                json_name = os.path.splitext(img_name)[0] + ".json"  # e.g. uuid.json

                payload = self.serialize_image_meta(img)
                # 用 UTF-8 编码写入 zip
                zf.writestr(json_name, json.dumps(payload, ensure_ascii=False, indent=2))

        buf.seek(0)
       
        ds_name = getattr(dataset, "name", f"dataset_{dataset.id}")
        safe_name = slugify(ds_name) or f"dataset_{dataset.id}"
        cat_part = ""
        if cat_obj:
            cat_safe = slugify(getattr(cat_obj, "name", f"category_{category_id}")) or f"category_{category_id}"
            cat_part = f"_{cat_safe}"

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        zip_filename = f"{safe_name}{cat_part}_meta_json_{total}_images_{ts}.zip"

        resp = HttpResponse(buf.getvalue(), content_type="application/zip")
        resp["Content-Disposition"] = f'attachment; filename="{zip_filename}"'
        return resp


class DatasetAnnotationsExportView(APIView):
    """
    导出指定数据集内【已完成标注】图片的标注信息（每图一个 JSON，与图片同名），并打包 ZIP 返回
    """
    permission_classes = [IsStaffUser]

    def get(self, request):
        dataset = DataSet.objects.filter(pk=request.query_params.get("dataset_id")).first()
        if not dataset:
            raise NotFound("数据集不存在")
        category_id = request.query_params.get("category_id")
        category = ImageCategory.objects.filter(pk=category_id).first() if category_id else None
        if category_id and not category:
            raise NotFound("分类不存在")
        include_meta = request.query_params.get("include_image_meta", "1") in ("1", "true", "True")

        labeled = LabeledImage.objects.filter(dataset=dataset).select_related("image").order_by("id")
        target_pairs = TaskTargetPair.objects.filter(
            task__dataset=dataset, task__status="REVIEWED",
            pair__dataset=dataset, rejected=False,
        ).select_related("pair__first_image", "pair__second_image", "task").order_by("id")
        if category:
            labeled = labeled.filter(image__category=category)
            target_pairs = target_pairs.filter(task__category=category)
        images = {item.image_id: item.image for item in labeled}
        pairs = {link.pair_id: link for link in target_pairs}
        file_names = archive_image_names(
            Image.objects.filter(datasets=dataset).only("id", "file", "original_name").iterator(chunk_size=1000)
        )
        if not images and not pairs:
            raise NotFound("没有已审核的样本可导出")

        valid_targets = set(TaskTargetImage.objects.filter(
            task__dataset=dataset, task__status="REVIEWED", image_id__in=images,
        ).values_list("task_id", "image_id"))
        valid_pairs = {(link.task_id, link.pair_id) for link in target_pairs}
        records = AnnotationRecord.objects.filter(
            Q(image_id__in=images) | Q(pair_id__in=pairs),
            user_task__task__dataset=dataset,
            user_task__task__status="REVIEWED",
            user_task__status="COMPLETED",
            template__dataset=dataset,
        ).select_related("user_task__task", "user_task__user__userinfo").order_by("id")

        by_sample = defaultdict(list)
        versions = defaultdict(dict)
        by_task = {}
        for record in records:
            assignment = record.user_task
            task = assignment.task
            if record.image_id is not None:
                if (task.pk, record.image_id) not in valid_targets:
                    continue
                key = ("IMAGE", record.image_id)
            else:
                if (task.pk, record.pair_id) not in valid_pairs:
                    continue
                key = ("PAIR", record.pair_id)
            if task.pk not in by_task:
                by_task[task.pk] = {item["id"]: item for item in task_templates(task)}
            template = by_task[task.pk].get(record.template_id)
            if not template:
                continue
            versions[key][task.pk] = list(by_task[task.pk].values())
            user = assignment.user
            profile = getattr(user, "userinfo", None)
            by_sample[key].append({
                "id": record.pk,
                "task_id": task.pk,
                "parent_task_id": task.parent_task_id,
                "round_number": task.round_number,
                "coordinate_space": record.coordinate_space,
                "user_task_id": assignment.pk,
                "template_id": record.template_id,
                "template": template,
                "answers": record.answers,
                "user": {"id": user.pk, "username": user.username, "email": user.email, "info": {
                    "gender": profile.gender if profile else "U",
                    "is_art_related": profile.is_art_related if profile else False,
                    "company": profile.company if profile else None,
                    "age": profile.age if profile else None,
                }},
                "created_at": timezone.localtime(record.created_at).isoformat(),
                "updated_at": timezone.localtime(record.updated_at).isoformat(),
            })

        adjudication_map = {}
        for adj in SampleAdjudication.objects.filter(
            Q(image_id__in=images) | Q(pair_id__in=pairs),
            task__dataset=dataset,
        ).select_related("adjudicator").order_by("updated_at"):
            key = ("PAIR", adj.pair_id) if adj.pair_id is not None else ("IMAGE", adj.image_id)
            adjudication_map[key] = {
                "task_id": adj.task_id,
                "decisions": adj.decisions,
                "note": adj.note,
                "adjudicator": adj.adjudicator.username if adj.adjudicator else None,
                "updated_at": timezone.localtime(adj.updated_at).isoformat(),
            }

        buffer = io.BytesIO()
        exported_at = timezone.localtime(timezone.now()).isoformat()
        with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
            for kind, samples in (("IMAGE", images), ("PAIR", pairs)):
                for sample_id, sample in samples.items():
                    key = (kind, sample_id)
                    sample_records = by_sample[key]
                    # The legacy list remains available, while each record and task
                    # also carries its exact historical template version.
                    templates = {
                        template["id"]: template
                        for version in versions[key].values() for template in version
                    }
                    payload = {
                        "sample_type": kind,
                        "templates": list(templates.values()),
                        "task_templates": versions[key],
                        "records": sample_records,
                        "adjudication": adjudication_map.get(key),
                        "meta": {"exported_at": exported_at, "record_count": len(sample_records)},
                    }
                    if kind == "IMAGE":
                        image = {"id": sample.pk, "name": self._resolve_image_name(sample),
                                 "dataset_id": dataset.pk, "category_id": sample.category_id,
                                 "archive_name": file_names.get(sample.pk),
                                 "metadata": sample.metadata or {}}
                        if include_meta:
                            image.update(size_bytes=sample.size_bytes, width=sample.width,
                                         height=sample.height, image_format=sample.image_format)
                        payload["image"] = image
                        # Keep the legacy JSON name unless it collides with another image.
                        filename = self._json_name_for_image(sample)
                        if filename in archive.NameToInfo:
                            filename = f"images/{sample.pk}.json"
                    else:
                        pair = sample.pair
                        payload["pair"] = {
                            "id": pair.pk, "dataset_id": dataset.pk,
                            "first_image_id": pair.first_image_id,
                            "second_image_id": pair.second_image_id,
                            "first_image_name": file_names.get(pair.first_image_id),
                            "second_image_name": file_names.get(pair.second_image_id),
                        }
                        filename = f"pairs/{pair.pk}.json"
                    archive.writestr(filename, json.dumps(payload, ensure_ascii=False, indent=2))

        name = slugify(dataset.name) or f"dataset_{dataset.pk}"
        response = HttpResponse(buffer.getvalue(), content_type="application/zip")
        response["Content-Disposition"] = f'attachment; filename="{name}_annotations.zip"'
        return response

    # —— 命名辅助：务必与“导出图片功能”的命名策略保持一致 ——
    def _resolve_image_name(self, image: Image) -> str:
        """
        与“导出图片功能”保持**同名策略**：
        - 若你的图片导出使用了 image.original_name，则优先 original_name；
        - 否则回退到存储路径 basename；
        """
        # 若你的 Image 模型有 original_name / export_name 等，请在此优先使用
        name = getattr(image, "original_name", None)
        if name:
            return Path(name).name
        # 存储名（形如 images/<uuid>.jpg）
        storage_name = Path(getattr(image.file, "name", "") or "").name
        return storage_name or f"image_{image.id}.jpg"

    def _json_name_for_image(self, image: Image) -> str:
        img_name = self._resolve_image_name(image)      # e.g. "abc.jpg"
        stem = Path(img_name).stem                       # "abc"
        return f"{stem}.json"