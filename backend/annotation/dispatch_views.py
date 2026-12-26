import random
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from image.models import DataSet, Image
from user.utils import IsStaffUser

from .batching import (
    annotator_historical_gold_stats,
    evaluate_task_gold_summary,
    plan_batches,
)
from .models import (
    AnnotationTask,
    AnnotationTemplate,
    AnnotatorProfile,
    ComparisonPair,
    GoldSample,
    LabeledImage,
    SampleAdjudication,
    TaskTargetImage,
    TaskTargetPair,
    UserTask,
    UserTaskSample,
)
from .serializers import AnnotationTaskSerializer, ImageCurrentUserTaskSerializer
from .workflow import normalize_answer, task_samples, task_templates

User = get_user_model()


def _serialize_gold_sample(gs, request=None):
    ctx = {"request": request} if request else {}
    if gs.sample_type == "PAIR" and gs.pair_id:
        pair = gs.pair
        media = {
            "sample_type": "PAIR",
            "sides": [
                {**ImageCurrentUserTaskSerializer(pair.first_image, context=ctx).data, "side": "FIRST"},
                {**ImageCurrentUserTaskSerializer(pair.second_image, context=ctx).data, "side": "SECOND"},
            ],
        }
        sample_id = gs.pair_id
        label = f"图片对 #{gs.pair_id}（{pair.first_image.original_name or f'#{pair.first_image_id}'} / {pair.second_image.original_name or f'#{pair.second_image_id}'}）"
    else:
        img = gs.image
        media = {
            "sample_type": "IMAGE",
            **(ImageCurrentUserTaskSerializer(img, context=ctx).data if img else {}),
        }
        sample_id = gs.image_id
        label = (img.original_name if img else None) or f"图片 #{gs.image_id}"

    return {
        "id": gs.pk,
        "dataset_id": gs.dataset_id,
        "sample_type": gs.sample_type,
        "sample_id": sample_id,
        "image_id": gs.image_id,
        "pair_id": gs.pair_id,
        "label": label,
        "media": media,
        "expected_answers": gs.expected_answers,
        "note": gs.note,
        "is_active": gs.is_active,
        "created_by": gs.created_by.username if gs.created_by else None,
        "created_at": gs.created_at,
        "updated_at": gs.updated_at,
    }


def _validate_expected_answers(dataset_id, expected_answers):
    if not isinstance(expected_answers, dict) or not expected_answers:
        raise ValidationError("请至少为一道题目配置黄金标准或容差区间")
    templates = {
        str(t.id): {
            "id": t.id,
            "annotation_type": t.annotation_type,
            "question": t.question,
            "options": t.options,
            "config": t.config,
        }
        for t in AnnotationTemplate.objects.filter(dataset_id=dataset_id, is_active=True)
    }
    cleaned = {}
    for raw_tid, rule in expected_answers.items():
        tid = str(raw_tid)
        if tid not in templates:
            raise ValidationError(f"模板 {tid} 不属于当前数据集或已停用")
        if not isinstance(rule, dict):
            raise ValidationError(f"模板 {tid} 的黄金规则格式无效")
        tpl = templates[tid]
        kind = tpl["annotation_type"]

        if kind == "RATING":
            if "min" in rule or "max" in rule:
                try:
                    low = float(rule.get("min", tpl["config"].get("min", 0)))
                    high = float(rule.get("max", tpl["config"].get("max", 10)))
                except (TypeError, ValueError):
                    raise ValidationError("评分容差上下限必须为数值")
                if low > high:
                    raise ValidationError("评分容差下限不能大于上限")
                cleaned[tid] = {"min": round(low, 4), "max": round(high, 4)}
            elif rule.get("values"):
                vals = normalize_answer(tpl, rule["values"])
                tol = float(rule.get("tolerance", 0.5))
                cleaned[tid] = {"values": vals, "tolerance": max(0.0, round(tol, 4))}
            else:
                raise ValidationError("评分黄金题需填写允许区间（min/max）或标准分")
        elif kind in ("SINGLE", "PREFERENCE"):
            raw_vals = rule.get("values") or []
            if not isinstance(raw_vals, list) or not raw_vals:
                raise ValidationError("请至少选择一个允许的标准答案")
            valid_vals = []
            for v in raw_vals:
                valid_vals.extend(normalize_answer(tpl, [v]))
            cleaned[tid] = {"values": list(dict.fromkeys(valid_vals))}
        elif kind == "MULTI":
            vals = normalize_answer(tpl, rule.get("values") or [])
            if not vals:
                raise ValidationError("多选黄金题请至少选择一个标准标签")
            cleaned[tid] = {"values": vals, "min_jaccard": float(rule.get("min_jaccard", 0.6))}
        elif kind == "BBOX":
            vals = normalize_answer(tpl, rule.get("values") or [])
            cleaned[tid] = {"values": vals, "min_iou": float(rule.get("min_iou", 0.5))}
        elif kind == "POINT":
            vals = normalize_answer(tpl, rule.get("values") or [])
            cleaned[tid] = {"values": vals, "min_closeness": float(rule.get("min_closeness", 0.8))}
        elif kind == "QA":
            keywords = [str(k).strip() for k in (rule.get("keywords") or []) if str(k).strip()]
            vals = [str(v).strip() for v in (rule.get("values") or []) if str(v).strip()]
            if not keywords and not vals:
                raise ValidationError("文本黄金题需配置期望关键词或标准文本")
            cleaned[tid] = {"keywords": keywords} if keywords else {"values": vals}
    return cleaned


class GoldSampleView(APIView):
    """数据集黄金校准样本 CRUD"""

    permission_classes = [IsStaffUser]

    def get(self, request):
        dataset_id = request.query_params.get("dataset_id")
        if not dataset_id:
            raise ValidationError("缺少参数 dataset_id")
        qs = (
            GoldSample.objects.filter(dataset_id=dataset_id, is_active=True)
            .select_related("image", "pair__first_image", "pair__second_image", "created_by")
            .order_by("-updated_at", "-id")
        )
        sample_type = request.query_params.get("sample_type")
        if sample_type in ("IMAGE", "PAIR"):
            qs = qs.filter(sample_type=sample_type)
        items = [_serialize_gold_sample(gs, request=request) for gs in qs]
        return Response({"count": len(items), "results": items})

    @transaction.atomic
    def post(self, request):
        dataset_id = request.data.get("dataset_id")
        dataset = DataSet.objects.filter(pk=dataset_id).first()
        if not dataset:
            raise ValidationError("数据集不存在")

        sample_type = request.data.get("sample_type") or "IMAGE"
        if sample_type not in ("IMAGE", "PAIR"):
            raise ValidationError("sample_type 仅支持 IMAGE 或 PAIR")

        expected_answers = _validate_expected_answers(dataset.pk, request.data.get("expected_answers"))
        note = (request.data.get("note") or "").strip()

        if sample_type == "PAIR":
            pair_id = request.data.get("pair_id")
            if pair_id:
                pair = ComparisonPair.objects.filter(pk=pair_id, dataset=dataset).first()
                if not pair:
                    raise ValidationError("图片对不属于当前数据集")
            else:
                img1 = request.data.get("first_image_id")
                img2 = request.data.get("second_image_id")
                try:
                    a, b = int(img1), int(img2)
                except (TypeError, ValueError):
                    raise ValidationError("请提供两张不同的图片以组成黄金图片对")
                if a == b:
                    raise ValidationError("图片对的两张图片不能相同")
                first_id, second_id = (a, b) if a < b else (b, a)
                count = Image.objects.filter(pk__in=[first_id, second_id], datasets=dataset).count()
                if count != 2:
                    raise ValidationError("所选图片必须属于当前数据集")
                pair, _ = ComparisonPair.objects.get_or_create(
                    dataset=dataset, first_image_id=first_id, second_image_id=second_id
                )
            gs, _ = GoldSample.objects.update_or_create(
                dataset=dataset,
                pair=pair,
                defaults={
                    "sample_type": "PAIR",
                    "image": None,
                    "expected_answers": expected_answers,
                    "note": note,
                    "is_active": True,
                    "created_by": request.user,
                },
            )
        else:
            image_id = request.data.get("image_id")
            image = Image.objects.filter(pk=image_id, datasets=dataset).first()
            if not image:
                raise ValidationError("图片不属于当前数据集")
            gs, _ = GoldSample.objects.update_or_create(
                dataset=dataset,
                image=image,
                defaults={
                    "sample_type": "IMAGE",
                    "pair": None,
                    "expected_answers": expected_answers,
                    "note": note,
                    "is_active": True,
                    "created_by": request.user,
                },
            )

        return Response(_serialize_gold_sample(gs, request=request), status=status.HTTP_200_OK)

    @transaction.atomic
    def delete(self, request, gold_id=None):
        gid = gold_id or request.data.get("gold_id") or request.query_params.get("gold_id")
        gs = GoldSample.objects.filter(pk=gid, is_active=True).first()
        if not gs:
            raise NotFound("黄金样本不存在")
        gs.is_active = False
        gs.save(update_fields=["is_active"])
        return Response({"detail": "已移除黄金校准样本"})


class PromoteAdjudicationToGoldView(APIView):
    """将已终审裁定的高质量样本一键转为数据集黄金校准题"""

    permission_classes = [IsStaffUser]

    @transaction.atomic
    def post(self, request, task_id):
        task = AnnotationTask.objects.select_related("dataset").filter(pk=task_id).first()
        if not task:
            raise NotFound("任务不存在")
        root = task.parent_task or task
        try:
            sample_id = int(request.data.get("sample_id"))
        except (TypeError, ValueError):
            raise ValidationError("缺少有效的 sample_id")
        rating_tolerance = float(request.data.get("rating_tolerance", 0.5))
        sample_key = "pair_id" if root.sample_type == "PAIR" else "image_id"
        adj = SampleAdjudication.objects.filter(task=root, **{sample_key: sample_id}).first()
        if not adj or not adj.decisions:
            raise ValidationError("请先对该样本完成终审裁定，再转为黄金校准题")

        tpl_map = {str(t["id"]): t for t in task_templates(root)}
        expected = {}
        for tid, vals in adj.decisions.items():
            tpl = tpl_map.get(str(tid))
            if not tpl or not vals:
                continue
            kind = tpl["annotation_type"]
            if kind == "RATING":
                val = float(vals[0])
                cfg_min = float(tpl["config"].get("min", val))
                cfg_max = float(tpl["config"].get("max", val))
                expected[str(tid)] = {
                    "min": round(max(cfg_min, val - rating_tolerance), 4),
                    "max": round(min(cfg_max, val + rating_tolerance), 4),
                }
            elif kind in ("SINGLE", "PREFERENCE", "MULTI", "BBOX", "POINT", "QA"):
                expected[str(tid)] = {"values": vals}

        if not expected:
            raise ValidationError("终审结果无法转换为黄金题规则")

        note = (request.data.get("note") or adj.note or f"来自任务「{root.name}」终审裁定").strip()
        defaults = {
            "sample_type": root.sample_type,
            "expected_answers": expected,
            "note": note,
            "is_active": True,
            "created_by": request.user,
        }
        if root.sample_type == "PAIR":
            gs, _ = GoldSample.objects.update_or_create(
                dataset=root.dataset, pair_id=sample_id, defaults={**defaults, "image": None}
            )
        else:
            gs, _ = GoldSample.objects.update_or_create(
                dataset=root.dataset, image_id=sample_id, defaults={**defaults, "pair": None}
            )
        return Response(_serialize_gold_sample(gs, request=request), status=status.HTTP_200_OK)


def _auto_select_regular_image_ids(task, count, exclude_gold_ids=()):
    """为 PENDING 单图任务自动抽取未占用且未标注的常规图片（优先避开黄金题）"""
    occupied_ids = set(
        TaskTargetImage.objects.filter(
            task__dataset=task.dataset,
            task__status__in=["PENDING", "READY", "ONGOING", "COMPLETED"],
        ).values_list("image_id", flat=True)
    )
    labeled_ids = set(
        LabeledImage.objects.filter(dataset=task.dataset).values_list("image_id", flat=True)
    )
    base_qs = Image.objects.filter(datasets=task.dataset)
    if task.category_id:
        base_qs = base_qs.filter(category_id=task.category_id)
    excluded = occupied_ids | labeled_ids | set(exclude_gold_ids)
    candidates = list(base_qs.exclude(id__in=excluded).values_list("id", flat=True))
    if len(candidates) < count:
        # 若避开占用后不足，放宽到数据集内非黄金题图片，便于重复多维实验
        fallback = list(
            base_qs.exclude(id__in=set(exclude_gold_ids) | set(candidates)).values_list("id", flat=True)
        )
        random.shuffle(fallback)
        candidates.extend(fallback)
    random.shuffle(candidates)
    return candidates[:count]


def _auto_select_regular_pairs(task, count, exclude_gold_pair_ids=()):
    """为 PENDING 成对任务自动生成不重复的常规图片对"""
    imgs = list(Image.objects.filter(datasets=task.dataset).values_list("id", flat=True))
    if len(imgs) < 2:
        raise ValidationError("数据集内至少需要 2 张图片才能生成成对对比样本")
    existing_gold_pairs = set(
        ComparisonPair.objects.filter(pk__in=exclude_gold_pair_ids).values_list("first_image_id", "second_image_id")
    )
    all_pairs = []
    for i in range(len(imgs)):
        for j in range(i + 1, len(imgs)):
            a, b = (imgs[i], imgs[j]) if imgs[i] < imgs[j] else (imgs[j], imgs[i])
            if (a, b) not in existing_gold_pairs:
                all_pairs.append((a, b))
    random.shuffle(all_pairs)
    chosen = all_pairs[:count]
    if not chosen:
        raise ValidationError("没有可生成的非黄金图片对")
    pairs = [
        ComparisonPair.objects.get_or_create(
            dataset=task.dataset, first_image_id=a, second_image_id=b
        )[0]
        for a, b in chosen
    ]
    return [p.pk for p in pairs]


class TaskDispatchView(APIView):
    """
    统一分包与静态重叠指派接口：
    - GET: 返回任务样本、全部可选标注员（含负载与历史黄金题通过率）、可用黄金题与当前分包状态
    - POST (preview=True): 预览分包矩阵（每人常规题数/黄金题数/总量）
    - POST (preview=False): 原子确认样本、自动切包（含独立 Shuffle 与黄金题混排）并派发任务
    """

    permission_classes = [IsStaffUser]

    def get(self, request, task_id):
        task = AnnotationTask.objects.select_related("dataset", "category", "creator").filter(pk=task_id).first()
        if not task:
            raise NotFound("任务不存在")

        kind, links = task_samples(task)
        target_sample_ids = [getattr(link, f"{kind}_id") for link in links]
        target_samples = []
        for link in links:
            if kind == "pair":
                pair = link.pair
                target_samples.append({
                    "id": pair.pk,
                    "label": f"图片对 #{pair.pk}",
                    "sides": [
                        {**ImageCurrentUserTaskSerializer(pair.first_image, context={"request": request}).data, "side": "FIRST"},
                        {**ImageCurrentUserTaskSerializer(pair.second_image, context={"request": request}).data, "side": "SECOND"},
                    ],
                })
            else:
                img_data = ImageCurrentUserTaskSerializer(link.image, context={"request": request}).data
                target_samples.append({**img_data, "label": img_data.get("original_name") or f"图片 #{link.image_id}"})

        # 可选标注员（所有活跃非管理员账号，优先显示已绑定该数据集的人员）
        users = list(
            User.objects.filter(is_active=True, is_staff=False)
            .select_related("annotator_profile")
            .order_by("id")
        )
        bound_user_ids = set(
            AnnotatorProfile.objects.filter(datasets=task.dataset).values_list("user_id", flat=True)
        )
        hist_stats = annotator_historical_gold_stats([u.id for u in users])
        available_annotators = []
        for u in users:
            profile = getattr(u, "annotator_profile", None)
            st = hist_stats.get(u.id, {})
            available_annotators.append({
                "user_id": u.id,
                "username": u.username,
                "email": u.email,
                "dataset_bound": u.id in bound_user_ids,
                "completed_tasks": profile.completed_tasks if profile else 0,
                "timeout_tasks": profile.timeout_tasks if profile else 0,
                "active_tasks": st.get("active_tasks", 0),
                "active_samples": st.get("active_samples", 0),
                "gold_answered": st.get("gold_answered", 0),
                "gold_pass_rate": st.get("gold_pass_rate"),
            })
        available_annotators.sort(key=lambda r: (not r["dataset_bound"], r["active_samples"], r["user_id"]))

        # 可用黄金校准题
        gold_qs = (
            GoldSample.objects.filter(dataset=task.dataset, sample_type=task.sample_type, is_active=True)
            .select_related("image", "pair__first_image", "pair__second_image", "created_by")
            .order_by("-updated_at")
        )
        target_set = set(target_sample_ids)
        gold_items = []
        for gs in gold_qs:
            serialized = _serialize_gold_sample(gs, request=request)
            serialized["conflicts_with_regular"] = serialized["sample_id"] in target_set
            gold_items.append(serialized)

        dataset_image_count = Image.objects.filter(datasets=task.dataset).count()
        dispatched_packets = evaluate_task_gold_summary(task) if task.user_tasks.exists() else []

        return Response({
            "task": {
                **AnnotationTaskSerializer(task).data,
                "batch_config": task.batch_config or {},
                "templates": task_templates(task),
            },
            "dataset_image_count": dataset_image_count,
            "target_sample_count": len(target_samples),
            "target_samples": target_samples,
            "available_annotators": available_annotators,
            "gold_samples": gold_items,
            "eligible_gold_count": sum(1 for g in gold_items if not g["conflicts_with_regular"]),
            "dispatched_packets": dispatched_packets,
        })

    @transaction.atomic
    def post(self, request, task_id):
        preview = bool(request.data.get("preview", False))
        task = (
            AnnotationTask.objects.select_for_update().select_related("dataset").filter(pk=task_id).first()
            if not preview
            else AnnotationTask.objects.select_related("dataset").filter(pk=task_id).first()
        )
        if not task:
            raise NotFound("任务不存在")
        if task.status not in ("PENDING", "READY"):
            raise ValidationError("当前任务已派发或已结束，不能重复派发")

        templates = task_templates(task)
        if not templates:
            raise ValidationError("当前任务没有可用标注模板，请先配置模板")

        user_ids = request.data.get("user_ids") or []
        if not isinstance(user_ids, list) or not user_ids:
            raise ValidationError("请至少勾选 1 位参与标注员")
        valid_users = {
            u.id: u.username
            for u in User.objects.filter(pk__in=user_ids, is_active=True, is_staff=False)
        }
        ordered_user_ids = [int(uid) for uid in dict.fromkeys(user_ids) if int(uid) in valid_users]
        if len(ordered_user_ids) != len(set(int(uid) for uid in user_ids)):
            raise ValidationError("包含无效或非活跃的标注员账号")

        overlap = int(request.data.get("overlap") or task.annotator_count or 1)
        gold_per_user = int(request.data.get("gold_per_user") or 0)
        shuffle_per_user = bool(request.data.get("shuffle_per_user", True))
        seed = request.data.get("seed")

        gold_qs = list(
            GoldSample.objects.filter(dataset=task.dataset, sample_type=task.sample_type, is_active=True)
            .order_by("id")
        )
        gold_target_ids = {
            (gs.pair_id if gs.sample_type == "PAIR" else gs.image_id)
            for gs in gold_qs
        }

        kind, existing_links = task_samples(task)
        existing_ids = [getattr(link, f"{kind}_id") for link in existing_links]

        # 确定本次常规样本集合
        explicit_pairs = request.data.get("pairs")
        explicit_sample_ids = request.data.get("sample_ids")

        if existing_ids:
            regular_sample_ids = existing_ids
        elif task.sample_type == "IMAGE":
            if explicit_sample_ids:
                chosen = list(
                    Image.objects.filter(pk__in=explicit_sample_ids, datasets=task.dataset)
                    .values_list("id", flat=True)
                )
                if not chosen:
                    raise ValidationError("所选图片不属于当前数据集")
                regular_sample_ids = chosen
            else:
                regular_sample_ids = _auto_select_regular_image_ids(
                    task, max(1, int(task.image_count or 1)), exclude_gold_ids=gold_target_ids
                )
            if not regular_sample_ids:
                raise ValidationError("数据集内没有可分配的图片")
        else:
            # PAIR
            if explicit_pairs:
                if preview:
                    # 预览模式不落库，用虚拟顺序 ID 演示分包数
                    regular_sample_ids = list(range(1, len(explicit_pairs) + 1))
                else:
                    created_pairs = []
                    for item in explicit_pairs:
                        try:
                            a, b = int(item[0]), int(item[1])
                        except (TypeError, ValueError, IndexError):
                            raise ValidationError("图片对格式应为 [first_id, second_id]")
                        if a == b:
                            raise ValidationError("图片对不能包含同一张图片")
                        first_id, second_id = (a, b) if a < b else (b, a)
                        pair, _ = ComparisonPair.objects.get_or_create(
                            dataset=task.dataset, first_image_id=first_id, second_image_id=second_id
                        )
                        created_pairs.append(pair.pk)
                    regular_sample_ids = list(dict.fromkeys(created_pairs))
            else:
                if preview:
                    total_imgs = Image.objects.filter(datasets=task.dataset).count()
                    max_pairs = total_imgs * (total_imgs - 1) // 2
                    target_n = min(max(1, int(task.image_count or 1)), max_pairs)
                    if target_n < 1:
                        raise ValidationError("数据集内至少需要 2 张图片才能生成成对任务")
                    regular_sample_ids = list(range(1, target_n + 1))
                else:
                    regular_sample_ids = _auto_select_regular_pairs(
                        task, max(1, int(task.image_count or 1)), exclude_gold_pair_ids=gold_target_ids
                    )

        # 如果是 preview 且为 PAIR 自动生成模式，避免虚拟 ID 与真实 gold pair_id 撞号
        plan_golds = gold_qs
        if preview and not existing_ids and task.sample_type == "PAIR":
            # 用负向偏移或仅检查数量
            eligible_only = [
                gs for gs in gold_qs
            ]
            # 构造浅包装避免和 1..N 虚拟 ID 撞号
            class _PreviewGold:
                def __init__(self, gs, idx):
                    self.pk = gs.pk
                    self.sample_type = gs.sample_type
                    self.pair_id = -100000 - idx
                    self.image_id = None
            plan_golds = [_PreviewGold(gs, i) for i, gs in enumerate(eligible_only)]

        plan = plan_batches(
            sample_ids=regular_sample_ids,
            user_ids=ordered_user_ids,
            overlap=overlap,
            gold_samples=plan_golds,
            gold_per_user=gold_per_user,
            shuffle_per_user=shuffle_per_user,
            seed=seed,
        )

        # 补充用户名信息供前端预览表渲染
        preview_packets = [
            {
                "user_id": p["user_id"],
                "username": valid_users[p["user_id"]],
                "regular_count": p["regular_count"],
                "gold_count": p["gold_count"],
                "total_count": p["total_count"],
            }
            for p in plan["packets"]
        ]

        if preview:
            return Response({
                "preview": True,
                "summary": plan["summary"],
                "packets": preview_packets,
            })

        # 正式落库：绑定任务常规样本 + 创建 UserTask & UserTaskSample
        if not existing_ids:
            if task.sample_type == "PAIR":
                TaskTargetPair.objects.bulk_create(
                    [TaskTargetPair(task=task, pair_id=sid) for sid in regular_sample_ids],
                    ignore_conflicts=True,
                )
            else:
                TaskTargetImage.objects.bulk_create(
                    [TaskTargetImage(task=task, image_id=sid) for sid in regular_sample_ids],
                    ignore_conflicts=True,
                )

        try:
            for p in plan["packets"]:
                uid = p["user_id"]
                profile, _ = AnnotatorProfile.objects.get_or_create(user_id=uid)
                profile.datasets.add(task.dataset)
                if task.category_id:
                    profile.categories.add(task.category)
                profile.has_task = True
                profile.save(update_fields=["has_task"])

                ut = UserTask.objects.create(task=task, user_id=uid, status="ONGOING")
                rows = []
                for item in p["items"]:
                    if task.sample_type == "PAIR":
                        rows.append(
                            UserTaskSample(
                                user_task=ut,
                                pair_id=item["sample_id"],
                                order_index=item["order_index"],
                                is_gold=item["is_gold"],
                                gold_sample_id=item["gold_sample_id"],
                            )
                        )
                    else:
                        rows.append(
                            UserTaskSample(
                                user_task=ut,
                                image_id=item["sample_id"],
                                order_index=item["order_index"],
                                is_gold=item["is_gold"],
                                gold_sample_id=item["gold_sample_id"],
                            )
                        )
                UserTaskSample.objects.bulk_create(rows)
        except IntegrityError as exc:
            raise ValidationError("并发派发冲突，请刷新后重试") from exc

        task.image_count = len(regular_sample_ids)
        task.annotator_count = len(ordered_user_ids)
        task.status = "ONGOING"
        if task.template_snapshot is None:
            task.template_snapshot = templates
        task.batch_config = {
            "overlap": overlap,
            "gold_per_user": gold_per_user,
            "shuffle_per_user": shuffle_per_user,
            "seed": plan["summary"]["seed"],
            "selected_user_ids": ordered_user_ids,
            "total_regular_samples": len(regular_sample_ids),
        }
        task.save(update_fields=["image_count", "annotator_count", "status", "template_snapshot", "batch_config"])

        return Response({
            "detail": f"派发成功：已将 {len(regular_sample_ids)} 个样本（重叠度 {overlap}）均匀切包派发给 {len(ordered_user_ids)} 位标注员",
            "preview": False,
            "summary": plan["summary"],
            "packets": preview_packets,
            "task": AnnotationTaskSerializer(task).data,
        }, status=status.HTTP_200_OK)


class ToggleAnnotatorExcludeView(APIView):
    """L1 人员质检：一键屏蔽或恢复异常标注员记录（不影响原始数据，重跑 L2 自动过滤）"""

    permission_classes = [IsStaffUser]

    @transaction.atomic
    def post(self, request, task_id, user_task_id):
        task = AnnotationTask.objects.filter(pk=task_id).first()
        if not task:
            raise NotFound("任务不存在")
        root_id = task.parent_task_id or task.pk
        ut = UserTask.objects.select_for_update().select_related("user").filter(
            pk=user_task_id, task_id=root_id
        ).first()
        if not ut:
            raise NotFound("未找到该标注员任务记录")

        is_excluded = bool(request.data.get("is_excluded", not ut.is_excluded))
        reason = (request.data.get("reason") or "").strip()
        if is_excluded and not reason:
            reason = "L1 黄金题质检未通过"
        ut.is_excluded = is_excluded
        ut.exclude_reason = reason if is_excluded else ""
        ut.save(update_fields=["is_excluded", "exclude_reason"])

        return Response({
            "user_task_id": ut.pk,
            "user_id": ut.user_id,
            "username": ut.user.username,
            "is_excluded": ut.is_excluded,
            "exclude_reason": ut.exclude_reason,
            "detail": f"已{'屏蔽' if ut.is_excluded else '恢复'}标注员 {ut.user.username} 的记录",
        })
