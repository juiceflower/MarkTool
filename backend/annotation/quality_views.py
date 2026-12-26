from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from user.utils import IsStaffUser

from .models import AnnotationTask, QualityRun, SampleAdjudication, TaskTargetImage, TaskTargetPair
from .quality import FINISHED, MAX_ROUNDS_PER_SAMPLE, RULE_VERSION, evaluate
from .serializers import AnnotationTaskSerializer, ImageCurrentUserTaskSerializer
from .workflow import assign_annotators, normalize_answer, prior_sample_assignees, task_samples, task_templates


class Conflict(APIException):
    status_code = 409


class RulesInput(serializers.Serializer):
    min_votes = serializers.IntegerField(min_value=2, max_value=20, default=3)
    agreement_threshold = serializers.FloatField(min_value=0, max_value=1, default=0.6)

    def validate_agreement_threshold(self, value):
        if not 0 <= value <= 1:
            raise ValidationError("一致性阈值必须在 0 至 1 之间")
        return value


class ConfirmInput(serializers.Serializer):
    run_id = serializers.IntegerField(min_value=1)
    sample_id = serializers.IntegerField(min_value=1)
    annotator_count = serializers.IntegerField(min_value=1, max_value=3, required=False)


def root_task(task_id, lock=False):
    task = AnnotationTask.objects.only("id", "parent_task_id").filter(pk=task_id).first()
    if not task:
        raise NotFound("任务不存在")
    queryset = AnnotationTask.objects.select_for_update() if lock else AnnotationTask.objects.all()
    return queryset.get(pk=task.parent_task_id or task.pk)


def task_rounds(root, lock=False):
    queryset = root.reannotation_rounds.order_by("id")
    if lock:
        queryset = queryset.select_for_update()
    return [root, *queryset]


def serialize_adjudication(adj):
    return {
        "id": adj.pk,
        "sample_id": adj.pair_id if adj.pair_id is not None else adj.image_id,
        "decisions": adj.decisions,
        "note": adj.note,
        "adjudicator": adj.adjudicator.username if adj.adjudicator else None,
        "updated_at": adj.updated_at,
    }


def sample_media_map(root):
    kind, links = task_samples(root)
    media = {}
    for link in links:
        if kind == "pair":
            pair = link.pair
            media[str(pair.pk)] = {
                "sample_type": "PAIR",
                "sides": [
                    {**ImageCurrentUserTaskSerializer(pair.first_image).data, "side": "FIRST"},
                    {**ImageCurrentUserTaskSerializer(pair.second_image).data, "side": "SECOND"},
                ],
            }
        else:
            img = link.image
            media[str(img.pk)] = {
                "sample_type": "IMAGE",
                **ImageCurrentUserTaskSerializer(img).data,
            }
    return media


class TaskQualityView(APIView):
    permission_classes = [IsStaffUser]

    def get(self, request, task_id):
        root = root_task(task_id)
        runs = root.quality_runs.order_by("-pk")
        requested = request.query_params.get("run_id")
        if requested is not None and not requested.isdecimal():
            raise ValidationError("质检批次 ID 无效")
        run = runs.filter(pk=requested).first() if requested is not None else runs.first()
        if requested is not None and not run:
            raise NotFound("质检批次不存在")

        adjudications = {
            str(adj.pair_id if adj.pair_id is not None else adj.image_id): serialize_adjudication(adj)
            for adj in root.adjudications.select_related("adjudicator").all()
        }

        return Response({
            "task": AnnotationTaskSerializer(root).data,
            "templates": task_templates(root),
            "runs": list(runs.values("id", "created_at", "created_by_id", "rules")),
            "selected_run_id": run.pk if run else None,
            "result": run.result if run else None,
            "adjudications": adjudications,
            "sample_media": sample_media_map(root),
            "rounds": list(root.reannotation_rounds.order_by("round_number").values(
                "id", "round_number", "status", "reannotation_sample_id", "quality_run_id", "annotator_count",
            )),
        })

    @transaction.atomic
    def post(self, request, task_id):
        root = root_task(task_id, lock=True)
        if root.status not in FINISHED:
            raise ValidationError("任务完成后才能运行质检")
        if not task_templates(root):
            raise ValidationError("该任务没有可评估的模板")
        params = RulesInput(data=request.data)
        params.is_valid(raise_exception=True)
        rules = {**params.validated_data, "version": RULE_VERSION, "max_rounds": MAX_ROUNDS_PER_SAMPLE}
        result = evaluate(root, task_rounds(root, lock=True), rules)
        if not result["samples"]:
            raise ValidationError("该任务没有可评估的样本")
        result["template_version"] = AnnotationTaskSerializer(root).get_template_version(root)
        run = QualityRun.objects.create(task=root, created_by=request.user, rules=rules, result=result)
        return Response({"id": run.pk}, status=201)


class SampleAdjudicationView(APIView):
    """管理员对单个分歧样本进行终审裁定（Ground Truth）"""

    permission_classes = [IsStaffUser]

    def get(self, request, task_id):
        root = root_task(task_id)
        items = {
            str(adj.pair_id if adj.pair_id is not None else adj.image_id): serialize_adjudication(adj)
            for adj in root.adjudications.select_related("adjudicator").all()
        }
        return Response({"task_id": root.pk, "adjudications": items})

    @transaction.atomic
    def post(self, request, task_id):
        root = root_task(task_id, lock=True)
        sample_id = request.data.get("sample_id")
        decisions = request.data.get("decisions")
        note = (request.data.get("note") or "").strip()

        try:
            sample_id = int(sample_id)
        except (TypeError, ValueError):
            raise ValidationError("请提供有效的 sample_id")
        if not isinstance(decisions, dict) or not decisions:
            raise ValidationError("decisions 必须是模板 ID 到答案列表的非空对象")

        kind, links = task_samples(root)
        sample_key = f"{kind}_id"
        if not links.filter(**{sample_key: sample_id}).exists():
            raise NotFound("该样本不属于当前任务")

        templates = {item["id"]: item for item in task_templates(root)}
        normalized = {}
        for key, values in decisions.items():
            try:
                template_id = int(key)
            except (TypeError, ValueError):
                raise ValidationError(f"无效的模板 ID：{key}")
            if template_id not in templates:
                raise ValidationError(f"模板 {key} 不属于当前任务")
            cleaned = normalize_answer(templates[template_id], values)
            if cleaned:
                normalized[str(template_id)] = cleaned

        if not normalized:
            raise ValidationError("请至少填写一项有效的终审裁定结果")

        adj, _ = SampleAdjudication.objects.update_or_create(
            task=root,
            **{sample_key: sample_id},
            defaults={"decisions": normalized, "note": note, "adjudicator": request.user},
        )
        return Response(serialize_adjudication(adj), status=200)

    @transaction.atomic
    def delete(self, request, task_id):
        root = root_task(task_id, lock=True)
        sample_id = request.data.get("sample_id") or request.query_params.get("sample_id")
        try:
            sample_id = int(sample_id)
        except (TypeError, ValueError):
            raise ValidationError("请提供有效的 sample_id")
        sample_key = "pair_id" if root.sample_type == "PAIR" else "image_id"
        deleted, _ = SampleAdjudication.objects.filter(task=root, **{sample_key: sample_id}).delete()
        if not deleted:
            raise NotFound("未找到该样本的终审裁定")
        return Response({"detail": "已撤销终审裁定"}, status=200)


class ConfirmReannotationView(APIView):
    permission_classes = [IsStaffUser]

    @transaction.atomic
    def post(self, request, task_id):
        params = ConfirmInput(data=request.data)
        params.is_valid(raise_exception=True)
        run_id = params.validated_data["run_id"]
        sample_id = params.validated_data["sample_id"]
        root = root_task(task_id, lock=True)
        run = root.quality_runs.filter(pk=run_id).first()
        if not run:
            raise NotFound("质检批次不存在")
        prior = root.reannotation_rounds.filter(quality_run=run, reannotation_sample_id=sample_id).first()
        if prior:
            return Response(AnnotationTaskSerializer(prior).data)
        if root.quality_runs.order_by("-pk").values_list("pk", flat=True).first() != run.pk:
            raise Conflict("只能确认最新质检批次的建议")

        previous = next((item for item in run.result["samples"] if item["sample_id"] == sample_id), None)
        if not previous or not previous["suggestion"] or previous["suggestion"]["blocked"]:
            raise ValidationError("该样本没有可确认的复标建议")

        rounds = task_rounds(root, lock=True)
        current = evaluate(root, rounds, run.rules, sample_id=sample_id)["samples"]
        if not current or current[0]["source_version"] != previous["source_version"]:
            raise Conflict("样本或复标轮次已变化，请重新运行质检")

        recommended = previous["suggestion"]["additional_votes"]
        count = params.validated_data.get("annotator_count", recommended)
        if count > recommended:
            raise ValidationError("本轮追加人数不能超过建议人数")
        number = max(task.round_number for task in rounds) + 1
        prefix = f"复标轮次 {number} · "
        task = AnnotationTask.objects.create(
            parent_task=root, quality_run=run, round_number=number, reannotation_sample_id=sample_id,
            name=prefix + root.name[:128 - len(prefix)], description=root.description,
            dataset=root.dataset, category=root.category, creator=request.user,
            sample_type=root.sample_type, template_snapshot=task_templates(root),
            image_count=1, annotator_count=count, status="ONGOING",
        )
        if task.sample_type == "PAIR":
            TaskTargetPair.objects.create(task=task, pair_id=sample_id)
        else:
            TaskTargetImage.objects.create(task=task, image_id=sample_id)
        try:
            assign_annotators(task, count, prior_sample_assignees(task, sample_id))
        except IntegrityError as exc:
            raise Conflict("分配发生并发冲突，请重试") from exc
        return Response(AnnotationTaskSerializer(task).data, status=201)
