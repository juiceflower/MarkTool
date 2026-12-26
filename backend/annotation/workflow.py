from collections import defaultdict
from decimal import Decimal, InvalidOperation

from django.db.models.functions import Random

from rest_framework.exceptions import ValidationError

from .models import (
    AnnotationRecord, AnnotationTemplate, AnnotatorProfile,
    TaskTargetImage, TaskTargetPair, UserTask, UserTaskSample,
)
from .serializers import AnnotationTemplateSerializer


def decimal_value(value):
    if isinstance(value, bool) or len(str(value)) > 30:
        raise ValidationError("评分必须是有效数值")
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValidationError("评分必须是有效数值")
    if not number.is_finite() or abs(number) > 10**9 or number.as_tuple().exponent < -6:
        raise ValidationError("评分绝对值最多为十亿，小数最多六位")
    return number


def decimal_text(number):
    return format(number.normalize(), "f") if number else "0"


def clean_string_list(raw, field_name="选项"):
    if raw is None:
        return []
    if isinstance(raw, str):
        raw = raw.replace("，", ",").split(",")
    if not isinstance(raw, list) or any(not isinstance(v, str) for v in raw):
        raise ValidationError(f"{field_name}必须为字符串列表")
    cleaned = [value.strip() for value in raw if value.strip()]
    if len(set(cleaned)) != len(cleaned):
        raise ValidationError(f"{field_name}不能包含重复项")
    return cleaned


def validate_template(data):
    annotation_type = data.get("annotation_type")
    if not isinstance(annotation_type, str) or annotation_type not in dict(AnnotationTemplate.TYPE_CHOICES):
        raise ValidationError("不支持的标注题型")
    question = data.get("question")
    if not isinstance(question, str) or not question.strip() or len(question.strip()) > 256:
        raise ValidationError("题目必须为 1 至 256 个字符")
    options = data.get("options", [])
    config = data.get("config", {})
    if not isinstance(config, dict):
        raise ValidationError("题型配置必须是对象")
    instructions = config.get("instructions", "")
    if not isinstance(instructions, str) or len(instructions) > 2000:
        raise ValidationError("标注说明最多 2000 个字符")
    normalized_config = {}
    if instructions.strip():
        normalized_config["instructions"] = instructions.strip()
    if config.get("required") is False:
        normalized_config["required"] = False

    if annotation_type in ("SINGLE", "MULTI"):
        options = clean_string_list(options, "选项")
        if len(options) < 2:
            raise ValidationError("至少需要两个不同的选项")
    else:
        options = []

    if annotation_type == "RATING":
        mode = config.get("mode")
        if mode is not None and mode not in ("integer", "custom"):
            raise ValidationError("评分模式仅支持 integer 或 custom")
        low = decimal_value(config.get("min"))
        high = decimal_value(config.get("max"))
        if high <= low:
            raise ValidationError("评分上限必须大于下限")

        if mode == "custom":
            raw_precision = config.get("precision", 2)
            try:
                precision = int(raw_precision)
            except (TypeError, ValueError):
                raise ValidationError("小数精度必须是 0 至 4 的整数")
            if not 0 <= precision <= 4:
                raise ValidationError("小数精度必须是 0 至 4 的整数")
            normalized_config.update(mode="custom", min=decimal_text(low), max=decimal_text(high), precision=precision)
            raw_step = config.get("step")
            if raw_step not in (None, "", 0, "0"):
                step = decimal_value(raw_step)
                if step <= 0 or (high - low) % step:
                    raise ValidationError("自定义步长必须为正且整除评分区间")
                normalized_config["step"] = decimal_text(step)
        elif mode == "integer":
            if low != int(low) or high != int(high):
                raise ValidationError("整数评分模式的上下限必须为整数")
            step = decimal_value(config.get("step", "1"))
            if step <= 0 or step != int(step) or (high - low) % step:
                raise ValidationError("整数评分步长必须为正整数且整除评分区间")
            normalized_config.update(mode="integer", min=decimal_text(low), max=decimal_text(high), step=decimal_text(step))
            scale_labels = config.get("scale_labels")
            if isinstance(scale_labels, dict):
                cleaned_labels = {
                    str(k).strip(): str(v).strip()[:40]
                    for k, v in scale_labels.items()
                    if str(k).strip() and str(v).strip()
                }
                if cleaned_labels:
                    normalized_config["scale_labels"] = cleaned_labels
        else:
            step = decimal_value(config.get("step"))
            if step <= 0 or (high - low) % step:
                raise ValidationError("评分上限必须大于下限，且区间必须是正步长的整数倍")
            normalized_config.update(min=decimal_text(low), max=decimal_text(high), step=decimal_text(step))

    elif annotation_type == "PREFERENCE":
        if config.get("allow_tie") is False:
            normalized_config["allow_tie"] = False
        if config.get("allow_skip") is False:
            normalized_config["allow_skip"] = False

    elif annotation_type == "BBOX":
        labels = clean_string_list(config.get("labels", []), "画框类别")
        try:
            max_boxes = int(config.get("max_boxes", 10))
        except (TypeError, ValueError):
            raise ValidationError("最大画框数量必须是 1 至 50 的整数")
        if not 1 <= max_boxes <= 50:
            raise ValidationError("最大画框数量必须是 1 至 50 的整数")
        normalized_config["max_boxes"] = max_boxes
        if labels:
            normalized_config["labels"] = labels

    elif annotation_type == "POINT":
        labels = clean_string_list(config.get("labels", []), "坐标点类别")
        try:
            max_points = int(config.get("max_points", 1))
        except (TypeError, ValueError):
            raise ValidationError("最大坐标点数量必须是 1 至 50 的整数")
        if not 1 <= max_points <= 50:
            raise ValidationError("最大坐标点数量必须是 1 至 50 的整数")
        if max_points > 1:
            normalized_config["max_points"] = max_points
        if labels:
            normalized_config["labels"] = labels

    elif annotation_type == "QA":
        if config.get("multiline") is False:
            normalized_config["multiline"] = False
        if config.get("max_length") not in (None, ""):
            try:
                max_len = int(config["max_length"])
            except (TypeError, ValueError):
                raise ValidationError("最大字数必须是 1 至 5000 的整数")
            if not 1 <= max_len <= 5000:
                raise ValidationError("最大字数必须是 1 至 5000 的整数")
            normalized_config["max_length"] = max_len
        placeholder = config.get("placeholder", "")
        if isinstance(placeholder, str) and placeholder.strip():
            normalized_config["placeholder"] = placeholder.strip()[:200]

    return {
        "annotation_type": annotation_type,
        "question": question.strip(),
        "options": options,
        "config": normalized_config,
    }


def _unit_float(value, name):
    if isinstance(value, bool):
        raise ValidationError(f"{name} 必须为数值")
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{name} 必须为数值")
    if num != num or num in (float("inf"), float("-inf")):
        raise ValidationError(f"{name} 必须为有限数值")
    return num


def normalize_answer(template, values):
    if values is None or values == []:
        return []
    if not isinstance(values, list):
        raise ValidationError("答案必须是列表")

    kind = template["annotation_type"]
    config = template.get("config") or {}

    if kind == "RATING":
        if len(values) != 1:
            raise ValidationError("评分题仅接受一个数值")
        number = decimal_value(values[0])
        low = decimal_value(config["min"])
        high = decimal_value(config["max"])
        if number < low or number > high:
            raise ValidationError("评分超出允许范围")
        if config.get("mode") == "custom":
            precision = int(config.get("precision", 2))
            exponent = number.normalize().as_tuple().exponent
            if exponent < -precision:
                raise ValidationError(f"评分最多保留 {precision} 位小数")
            if config.get("step"):
                step = decimal_value(config["step"])
                if step > 0 and (number - low) % step:
                    raise ValidationError("评分不符合步长要求")
        else:
            step = decimal_value(config.get("step", "1"))
            if (number - low) % step:
                raise ValidationError("评分不符合范围或步长")
        return [decimal_text(number)]

    if kind == "BBOX":
        max_boxes = int(config.get("max_boxes", 10))
        allowed_labels = config.get("labels") or []
        if len(values) > max_boxes:
            raise ValidationError(f"最多可标注 {max_boxes} 个矩形框")
        boxes = []
        for item in values:
            if not isinstance(item, dict):
                raise ValidationError("矩形框格式无效")
            x = _unit_float(item.get("x"), "x")
            y = _unit_float(item.get("y"), "y")
            w = _unit_float(item.get("w"), "w")
            h = _unit_float(item.get("h"), "h")
            if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 and 0 < h <= 1):
                raise ValidationError("矩形框坐标必须在 [0, 1] 归一化范围内")
            if x + w > 1.005 or y + h > 1.005:
                raise ValidationError("矩形框超出图片边界")
            w = min(w, 1.0 - x)
            h = min(h, 1.0 - y)
            label = str(item.get("label") or "").strip()
            if allowed_labels and label not in allowed_labels:
                raise ValidationError(f"画框类别无效：{label or '未选择'}")
            box = {"x": round(x, 4), "y": round(y, 4), "w": round(w, 4), "h": round(h, 4)}
            if label:
                box["label"] = label
            boxes.append(box)
        return boxes

    if kind == "POINT":
        if values and isinstance(values[0], dict):
            max_points = int(config.get("max_points", 10))
            allowed_labels = config.get("labels") or []
            if len(values) > max_points:
                raise ValidationError(f"最多可标注 {max_points} 个坐标点")
            points = []
            for item in values:
                if not isinstance(item, dict):
                    raise ValidationError("坐标点格式无效")
                x = _unit_float(item.get("x"), "x")
                y = _unit_float(item.get("y"), "y")
                if not (0 <= x <= 1 and 0 <= y <= 1):
                    raise ValidationError("归一化坐标点必须在 [0, 1] 范围内")
                label = str(item.get("label") or "").strip()
                if allowed_labels and label not in allowed_labels:
                    raise ValidationError(f"坐标点类别无效：{label or '未选择'}")
                pt = {"x": round(x, 4), "y": round(y, 4)}
                if label:
                    pt["label"] = label
                points.append(pt)
            return points
        if len(values) != 2:
            raise ValidationError("坐标题需要两个坐标")
        try:
            return [str(int(str(value))) for value in values]
        except ValueError:
            raise ValidationError("坐标必须为整数")

    if any(not isinstance(value, str) for value in values):
        raise ValidationError("答案必须为文本")
    cleaned = list(dict.fromkeys(value.strip() for value in values if value.strip()))
    if (kind != "MULTI" and len(values) != 1) or kind not in ("SINGLE", "MULTI", "QA", "PREFERENCE"):
        raise ValidationError("答案数量或题型无效")
    if kind in ("SINGLE", "MULTI") and template.get("options"):
        if any(value not in template["options"] for value in cleaned):
            raise ValidationError("答案包含未配置的选项")
    if kind == "PREFERENCE":
        allowed = {"FIRST", "SECOND"}
        if config.get("allow_tie", True) is not False:
            allowed.add("TIE")
        if config.get("allow_skip", True) is not False:
            allowed.add("SKIP")
        if len(cleaned) != 1 or cleaned[0] not in allowed:
            raise ValidationError("偏好选项不在当前题目允许范围内")
    if kind == "QA" and config.get("max_length") and cleaned:
        max_len = int(config["max_length"])
        if len(cleaned[0]) > max_len:
            raise ValidationError(f"文本不能超过 {max_len} 个字符")
    return cleaned


def task_templates(task):
    if task.template_snapshot is not None:
        return task.template_snapshot
    templates = AnnotationTemplate.objects.filter(dataset_id=task.dataset_id, is_active=True).order_by("id")
    if task.sample_type == "PAIR":
        templates = templates.filter(annotation_type="PREFERENCE")
    else:
        templates = templates.exclude(annotation_type="PREFERENCE")
    return list(AnnotationTemplateSerializer(templates, many=True).data)


def task_samples(task, include_rejected=False):
    if task.sample_type == "PAIR":
        links = TaskTargetPair.objects.filter(task=task)
        if not include_rejected:
            links = links.filter(rejected=False)
        return "pair", links.select_related("pair__first_image", "pair__second_image").order_by("id")
    return "image", TaskTargetImage.objects.filter(task=task).select_related("image").order_by("id")


def assignment_sample_links(assignment, include_rejected=False):
    """
    获取单个标注员任务（UserTask）专属的样本列表（按个人 Shuffle 后的 order_index 排序）。
    兼容旧任务：若未生成 UserTaskSample 切包记录，自动回退为任务全部常规样本。
    """
    task = assignment.task
    kind = "pair" if task.sample_type == "PAIR" else "image"
    qs = UserTaskSample.objects.filter(user_task=assignment)
    if qs.exists():
        if kind == "pair":
            if not include_rejected:
                rejected_pair_ids = set(
                    TaskTargetPair.objects.filter(task=task, rejected=True).values_list("pair_id", flat=True)
                )
                if rejected_pair_ids:
                    qs = qs.exclude(pair_id__in=rejected_pair_ids)
            return kind, qs.select_related("pair__first_image", "pair__second_image").order_by("order_index", "id")
        return kind, qs.select_related("image").order_by("order_index", "id")
    return task_samples(task, include_rejected=include_rejected)


def _has_answer(answers):
    if not isinstance(answers, list) or not answers:
        return False
    return any(isinstance(value, dict) or (value is not None and str(value).strip()) for value in answers)


def completion_map(task, assignment_ids):
    sample, links = task_samples(task)
    ids = list(links.values_list(sample + "_id", flat=True))
    templates = task_templates(task)
    required = {t["id"] for t in templates if (t.get("config") or {}).get("required", True) is not False}
    if not required:
        required = {t["id"] for t in templates}
    all_ids = set(ids)
    packet_rows = list(
        UserTaskSample.objects.filter(user_task_id__in=assignment_ids)
        .order_by("order_index", "id")
        .values_list("user_task_id", sample + "_id")
    )
    for _, sid in packet_rows:
        if sid is not None:
            all_ids.add(sid)
    completed = defaultdict(set)
    for assignment, sample_id, template, answers in AnnotationRecord.objects.filter(
        user_task_id__in=assignment_ids,
        template_id__in=required,
        **{sample + "_id__in": all_ids},
    ).values_list("user_task_id", sample + "_id", "template_id", "answers"):
        if _has_answer(answers):
            completed[assignment, sample_id].add(template)
    return ids, required, completed


def assignment_sample_ids_map(task, assignment_ids):
    """返回每个 user_task_id 各自应完成的 sample_id 列表（兼容切包与旧整包模式）"""
    sample, links = task_samples(task)
    fallback_ids = list(links.values_list(sample + "_id", flat=True))
    by_ut = defaultdict(list)
    for ut_id, sid in (
        UserTaskSample.objects.filter(user_task_id__in=assignment_ids)
        .order_by("order_index", "id")
        .values_list("user_task_id", sample + "_id")
    ):
        if sid is not None:
            by_ut[ut_id].append(sid)
    return {ut_id: (by_ut[ut_id] if ut_id in by_ut else fallback_ids) for ut_id in assignment_ids}


def assign_annotators(task, count, excluded_users=()):
    candidates = AnnotatorProfile.objects.filter(
        has_task=False, datasets=task.dataset, user__is_active=True, user__is_staff=False,
    ).exclude(user_id__in=excluded_users).exclude(user__tasks__status="ONGOING")
    if task.category_id:
        candidates = candidates.filter(categories=task.category_id)
    users = list(candidates.select_for_update(of=("self",), skip_locked=True).order_by(Random())
                 .values_list("user_id", flat=True)[:count])
    if len(users) < count:
        raise ValidationError({"detail": f"符合条件的空闲标注者不足，需要 {count} 人，当前可用 {len(users)} 人",
                               "available": len(users)})
    UserTask.objects.bulk_create([UserTask(task=task, user_id=user_id) for user_id in users])
    AnnotatorProfile.objects.filter(user_id__in=users).update(has_task=True)
    return users


def prior_sample_assignees(task, sample_id):
    root_id = task.parent_task_id or task.pk
    round_ids = task.__class__.objects.filter(
        parent_task_id=root_id, reannotation_sample_id=sample_id,
    ).values_list("id", flat=True)
    return set(UserTask.objects.filter(task_id__in=round_ids).values_list("user_id", flat=True)) | set(
        UserTask.objects.filter(task_id=root_id).values_list("user_id", flat=True)
    )
