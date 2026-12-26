from collections import defaultdict
from math import hypot, sqrt
import random
from unicodedata import normalize

from rest_framework.exceptions import ValidationError

from .models import AnnotationRecord, GoldSample, UserTask, UserTaskSample
from .quality import _box_iou, _greedy_match_mean
from .workflow import normalize_answer, task_templates


def plan_batches(
    sample_ids,
    user_ids,
    overlap=1,
    gold_samples=(),
    gold_per_user=0,
    shuffle_per_user=True,
    seed=None,
):
    """
    自动切包与重叠静态指派规划器：
    - 保证每个常规样本被恰好 `overlap` 位不同标注员覆盖（同一人绝不重复拿到同一样本）
    - 负载均衡：任意两位标注员分到的常规样本数相差不超过 1
    - 支持无感暗埋黄金校准题（自动避开常规样本 ID 避免唯一约束冲突）
    - 支持每人独立随机打乱顺序（Per-User Shuffle），消除美学标注的顺序锚定效应
    """
    unique_samples = list(dict.fromkeys(int(sid) for sid in sample_ids))
    unique_users = list(dict.fromkeys(int(uid) for uid in user_ids))
    overlap = int(overlap)
    gold_per_user = int(gold_per_user or 0)

    if not unique_samples:
        raise ValidationError("至少需要 1 个常规标注样本")
    if not unique_users:
        raise ValidationError("请至少勾选 1 位参与标注员")
    if overlap < 1:
        raise ValidationError("每样本重叠人数（Overlap）至少为 1")
    if overlap > len(unique_users):
        raise ValidationError(
            f"每样本需要 {overlap} 人标注，但仅勾选了 {len(unique_users)} 位标注员，请增加人员或调低重叠度"
        )
    if gold_per_user < 0:
        raise ValidationError("每人暗埋黄金题数不能为负数")

    regular_set = set(unique_samples)
    eligible_golds = []
    for gs in gold_samples:
        target_id = gs.pair_id if gs.sample_type == "PAIR" else gs.image_id
        if target_id is not None and target_id not in regular_set:
            eligible_golds.append((gs, int(target_id)))

    if gold_per_user > len(eligible_golds):
        raise ValidationError(
            f"当前可用且不与常规样本冲突的黄金题仅 {len(eligible_golds)} 道，无法为每人暗埋 {gold_per_user} 道"
        )

    actual_seed = int(seed) if seed is not None else random.SystemRandom().randint(1, 999999)
    rng = random.Random(actual_seed)

    # 打乱常规样本后，按最小负载贪心分配给 K 位不同标注员（保证极差 <= 1）
    ordered_samples = list(unique_samples)
    rng.shuffle(ordered_samples)

    per_user_regular = {uid: [] for uid in unique_users}
    load_count = {uid: 0 for uid in unique_users}

    for sid in ordered_samples:
        # 按当前负载升序，同负载随机打散，取前 overlap 位不同用户
        tie_order = list(unique_users)
        rng.shuffle(tie_order)
        tie_order.sort(key=lambda u: load_count[u])
        chosen = tie_order[:overlap]
        for uid in chosen:
            per_user_regular[uid].append(sid)
            load_count[uid] += 1

    # 黄金题分配 + 每人独立 Shuffle
    packets = []
    for idx, uid in enumerate(unique_users):
        items = [
            {"sample_id": sid, "is_gold": False, "gold_sample_id": None}
            for sid in per_user_regular[uid]
        ]
        if gold_per_user > 0:
            user_gold_pool = list(eligible_golds)
            user_rng = random.Random(actual_seed * 1009 + idx * 37 + uid)
            user_rng.shuffle(user_gold_pool)
            for gs, target_id in user_gold_pool[:gold_per_user]:
                items.append({
                    "sample_id": target_id,
                    "is_gold": True,
                    "gold_sample_id": gs.pk,
                })

        if shuffle_per_user:
            order_rng = random.Random(actual_seed * 7919 + uid * 131)
            order_rng.shuffle(items)

        for order_idx, item in enumerate(items):
            item["order_index"] = order_idx

        packets.append({
            "user_id": uid,
            "regular_count": len(per_user_regular[uid]),
            "gold_count": gold_per_user,
            "total_count": len(items),
            "items": items,
        })

    regular_counts = [p["regular_count"] for p in packets]
    return {
        "summary": {
            "total_regular_samples": len(unique_samples),
            "overlap": overlap,
            "total_regular_slots": len(unique_samples) * overlap,
            "annotator_count": len(unique_users),
            "gold_per_user": gold_per_user,
            "available_gold_count": len(eligible_golds),
            "min_regular_per_user": min(regular_counts),
            "max_regular_per_user": max(regular_counts),
            "shuffle_per_user": bool(shuffle_per_user),
            "seed": actual_seed,
        },
        "packets": packets,
    }


def _match_gold_rule(template, actual_answers, rule):
    """按题型判定单条标注答案是否命中黄金题标准或容差区间"""
    if not actual_answers:
        return False
    kind = template["annotation_type"]
    try:
        cleaned = normalize_answer(template, actual_answers)
    except ValidationError:
        return False
    if not cleaned:
        return False

    if kind == "RATING":
        val = float(cleaned[0])
        if "min" in rule or "max" in rule:
            low = float(rule.get("min", -1e12))
            high = float(rule.get("max", 1e12))
            return low <= val <= high
        expected_vals = [float(v) for v in (rule.get("values") or [])]
        tol = float(rule.get("tolerance", 0.0))
        return any(abs(val - ev) <= tol + 1e-9 for ev in expected_vals)

    if kind in ("SINGLE", "PREFERENCE"):
        allowed = set(rule.get("values") or [])
        return cleaned[0] in allowed

    if kind == "MULTI":
        expected = set(rule.get("values") or [])
        actual = set(cleaned)
        if not expected:
            return True
        jaccard = len(actual & expected) / len(actual | expected)
        return jaccard >= float(rule.get("min_jaccard", 0.6))

    if kind == "BBOX":
        expected_boxes = [
            (float(b["x"]), float(b["y"]), float(b["w"]), float(b["h"]), b.get("label", ""))
            for b in (rule.get("values") or [])
            if isinstance(b, dict)
        ]
        actual_boxes = [
            (float(b["x"]), float(b["y"]), float(b["w"]), float(b["h"]), b.get("label", ""))
            for b in cleaned
            if isinstance(b, dict)
        ]
        if not expected_boxes:
            return True
        iou = _greedy_match_mean(actual_boxes, expected_boxes, _box_iou)
        return iou >= float(rule.get("min_iou", 0.5))

    if kind == "POINT":
        expected_pts = [
            (float(p["x"]), float(p["y"]))
            for p in (rule.get("values") or [])
            if isinstance(p, dict)
        ]
        actual_pts = [
            (float(p["x"]), float(p["y"]))
            for p in cleaned
            if isinstance(p, dict)
        ]
        if not expected_pts:
            return True
        score = _greedy_match_mean(
            actual_pts,
            expected_pts,
            lambda a, b: max(0.0, 1.0 - hypot(a[0] - b[0], a[1] - b[1]) / sqrt(2)),
        )
        return score >= float(rule.get("min_closeness", 0.8))

    if kind == "QA":
        text = " ".join(normalize("NFKC", cleaned[0]).casefold().split())
        keywords = [str(k).strip().casefold() for k in (rule.get("keywords") or []) if str(k).strip()]
        if keywords:
            return any(kw in text for kw in keywords)
        expected = [" ".join(normalize("NFKC", str(v)).casefold().split()) for v in (rule.get("values") or [])]
        return text in expected if expected else True

    return False


def evaluate_user_task_gold(assignment, templates=None):
    """计算单个 UserTask 在其暗埋黄金题上的 L1 通过率"""
    task = assignment.task
    if templates is None:
        templates = task_templates(task)
    tpl_map = {str(t["id"]): t for t in templates}
    kind = "pair" if task.sample_type == "PAIR" else "image"
    sample_key = f"{kind}_id"

    gold_links = list(
        UserTaskSample.objects.filter(user_task=assignment, is_gold=True)
        .select_related("gold_sample", "image", "pair__first_image", "pair__second_image")
        .order_by("order_index", "id")
    )
    if not gold_links:
        return {
            "gold_total": 0,
            "gold_answered": 0,
            "gold_passed": 0,
            "pass_rate": None,
            "status": "NONE",
            "details": [],
        }

    gold_sample_target_ids = [getattr(link, sample_key) for link in gold_links]
    rec_map = defaultdict(dict)
    for row in AnnotationRecord.objects.filter(
        user_task=assignment,
        **{f"{sample_key}__in": gold_sample_target_ids},
    ).values(sample_key, "template_id", "answers"):
        rec_map[row[sample_key]][str(row["template_id"])] = row["answers"]

    details = []
    answered_count = 0
    passed_count = 0

    for link in gold_links:
        sid = getattr(link, sample_key)
        gs = link.gold_sample
        expected_map = (gs.expected_answers if gs else None) or {}
        relevant_tids = [tid for tid in expected_map.keys() if tid in tpl_map]
        user_answers = rec_map.get(sid, {})

        if not relevant_tids:
            # 黄金题未配置匹配当前任务的题型规则时，不计入失败
            continue

        has_any_answer = any(bool(user_answers.get(tid)) for tid in relevant_tids)
        if has_any_answer:
            answered_count += 1

        checks = []
        all_ok = has_any_answer
        for tid in relevant_tids:
            tpl = tpl_map[tid]
            rule = expected_map[tid]
            ans = user_answers.get(tid, [])
            ok = _match_gold_rule(tpl, ans, rule) if has_any_answer else False
            if not ok:
                all_ok = False
            checks.append({
                "template_id": int(tid),
                "question": tpl["question"],
                "expected": rule,
                "actual": ans,
                "passed": ok,
            })

        if all_ok:
            passed_count += 1

        label = (
            f"图片对 #{sid}"
            if kind == "pair"
            else (link.image.original_name if link.image else f"图片 #{sid}")
        )
        details.append({
            "sample_id": sid,
            "gold_sample_id": gs.pk if gs else None,
            "label": label,
            "note": gs.note if gs else "",
            "answered": has_any_answer,
            "passed": all_ok,
            "checks": checks,
        })

    pass_rate = round(passed_count / answered_count, 4) if answered_count > 0 else None
    if answered_count == 0:
        qc_status = "PENDING"
    elif pass_rate >= 0.8:
        qc_status = "PASS"
    elif pass_rate >= 0.6:
        qc_status = "WARN"
    else:
        qc_status = "FAIL"

    return {
        "gold_total": len(details),
        "gold_answered": answered_count,
        "gold_passed": passed_count,
        "pass_rate": pass_rate,
        "status": qc_status,
        "details": details,
    }


def evaluate_task_gold_summary(root):
    """汇总整个任务下每位标注员的 L1 黄金题质检结果与屏蔽状态"""
    templates = task_templates(root)
    assignments = list(
        UserTask.objects.filter(task=root)
        .select_related("user", "task")
        .order_by("id")
    )
    items = []
    for ut in assignments:
        qc = evaluate_user_task_gold(ut, templates=templates)
        packet_qs = UserTaskSample.objects.filter(user_task=ut)
        has_packet = packet_qs.exists()
        regular_count = packet_qs.filter(is_gold=False).count() if has_packet else root.image_count
        items.append({
            "user_task_id": ut.pk,
            "user_id": ut.user_id,
            "username": ut.user.username,
            "task_status": ut.status,
            "is_excluded": ut.is_excluded,
            "exclude_reason": ut.exclude_reason,
            "regular_count": regular_count,
            **qc,
        })
    return items


def annotator_historical_gold_stats(user_ids):
    """统计一组标注员在历史所有任务中的平均黄金题通过率与在手活跃任务数"""
    if not user_ids:
        return {}
    stats = {
        uid: {
            "gold_answered": 0,
            "gold_passed": 0,
            "gold_pass_rate": None,
            "active_tasks": 0,
            "active_samples": 0,
        }
        for uid in user_ids
    }
    ongoing_uts = list(
        UserTask.objects.filter(user_id__in=user_ids, status="ONGOING")
        .select_related("task")
    )
    for ut in ongoing_uts:
        stats[ut.user_id]["active_tasks"] += 1
        cnt = UserTaskSample.objects.filter(user_task=ut).count()
        stats[ut.user_id]["active_samples"] += cnt if cnt > 0 else (ut.task.image_count or 0)

    # 仅扫描含黄金题的 UserTask，避免全表开销
    gold_ut_ids = list(
        UserTaskSample.objects.filter(user_task__user_id__in=user_ids, is_gold=True)
        .values_list("user_task_id", flat=True)
        .distinct()
    )
    if gold_ut_ids:
        uts = UserTask.objects.filter(pk__in=gold_ut_ids).select_related("task")
        for ut in uts:
            qc = evaluate_user_task_gold(ut)
            stats[ut.user_id]["gold_answered"] += qc["gold_answered"]
            stats[ut.user_id]["gold_passed"] += qc["gold_passed"]

    for uid, row in stats.items():
        if row["gold_answered"] > 0:
            row["gold_pass_rate"] = round(row["gold_passed"] / row["gold_answered"], 4)
    return stats
