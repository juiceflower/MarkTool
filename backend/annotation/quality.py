from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
import json
from math import hypot, sqrt
from statistics import fmean
from unicodedata import normalize

from rest_framework.exceptions import ValidationError

from .models import AnnotationRecord, UserTask, UserTaskSample
from .workflow import normalize_answer, task_samples, task_templates

FINISHED = ("COMPLETED", "REVIEWED")
RULE_VERSION = 1
MAX_ROUNDS_PER_SAMPLE = 3
MAX_NEW_VOTES = 3


def normalized_observation(template, observation, dimensions):
    if observation["record_id"] is None:
        return "MISSING", None
    try:
        answer = normalize_answer(template, observation["answers"])
    except (ValidationError, KeyError):
        return "INVALID", None
    if not answer:
        return "MISSING", None
    kind = template["annotation_type"]
    if kind == "PREFERENCE" and answer == ["SKIP"]:
        return "SKIPPED", None
    if kind == "QA":
        return "VALID", " ".join(normalize("NFKC", answer[0]).casefold().split())
    if kind == "MULTI":
        return "VALID", frozenset(answer)
    if kind == "RATING":
        return "VALID", float(answer[0])
    if kind == "BBOX":
        boxes = tuple(
            (float(b["x"]), float(b["y"]), float(b["w"]), float(b["h"]), b.get("label", ""))
            for b in answer
        )
        return "VALID", boxes
    if kind == "POINT":
        if answer and isinstance(answer[0], dict):
            pts = tuple((float(p["x"]), float(p["y"])) for p in answer)
            return "VALID", pts
        if observation["coordinate_space"] != "IMAGE" or not all(dimensions):
            return "UNSCORED", None
        x, y = map(int, answer)
        if not (0 <= x < dimensions[0] and 0 <= y < dimensions[1]):
            return "INVALID", None
        return "VALID", ((x / dimensions[0], y / dimensions[1]),)
    return "VALID", answer[0]


def _box_iou(a, b):
    if a[4] != b[4]:
        return 0.0
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[0] + a[2], b[0] + b[2])
    y2 = min(a[1] + a[3], b[1] + b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    if inter <= 0:
        return 0.0
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union > 0 else 0.0


def _greedy_match_mean(left_items, right_items, pair_score):
    if not left_items and not right_items:
        return 1.0
    if not left_items or not right_items:
        return 0.0
    pairs = []
    for i, a in enumerate(left_items):
        for j, b in enumerate(right_items):
            pairs.append((pair_score(a, b), i, j))
    pairs.sort(reverse=True)
    used_l, used_r = set(), set()
    total = 0.0
    for score, i, j in pairs:
        if i in used_l or j in used_r:
            continue
        used_l.add(i)
        used_r.add(j)
        total += score
    return total / max(len(left_items), len(right_items))


def similarity(kind, left, right, config):
    if kind == "MULTI":
        return len(left & right) / len(left | right)
    if kind == "RATING":
        return max(0, 1 - abs(left - right) / (float(config["max"]) - float(config["min"])))
    if kind == "BBOX":
        return _greedy_match_mean(left, right, _box_iou)
    if kind == "POINT":
        return _greedy_match_mean(
            left, right, lambda a, b: max(0.0, 1.0 - hypot(a[0] - b[0], a[1] - b[1]) / sqrt(2))
        )
    return int(left == right)


def describe_template(template, observations, dimensions):
    entries = []
    votes = []
    peers = defaultdict(list)
    voters = set()
    kind = template["annotation_type"]
    for observation in observations:
        status, value = normalized_observation(template, observation, dimensions)
        user_id = observation["user_id"]
        if status == "VALID":
            if user_id in voters:
                status = "DUPLICATE"
            else:
                voters.add(user_id)
                votes.append((len(entries), value))
        entry = {**observation, "status": status, "agreement": None, "uncertainty": None}
        entries.append(entry)

    scores = []
    round_scores = defaultdict(list)
    for (left_id, left), (right_id, right) in combinations(votes, 2):
        score = similarity(kind, left, right, template["config"])
        peers[left_id].append(score)
        peers[right_id].append(score)
        scores.append(score)
        round_number = entries[left_id]["round_number"]
        if round_number == entries[right_id]["round_number"]:
            round_scores[round_number].append(score)

    for index, scores_for_record in peers.items():
        agreement = fmean(scores_for_record)
        entries[index]["agreement"] = round(agreement, 4)
        entries[index]["uncertainty"] = round(1 - agreement, 4)

    categorical = kind in ("SINGLE", "PREFERENCE", "QA")
    def aggregate(similarities, values):
        if not similarities:
            return None
        if categorical:
            return Counter(values).most_common(1)[0][1] / len(values)
        return fmean(similarities)

    agreement = aggregate(scores, [value for _, value in votes])
    by_round = defaultdict(Counter)
    round_votes = defaultdict(list)
    for entry in entries:
        by_round[entry["round_number"]][entry["status"]] += 1
    for index, value in votes:
        round_votes[entries[index]["round_number"]].append(value)
    round_results = {}
    for number, counts in by_round.items():
        local = aggregate(round_scores[number], round_votes[number])
        round_results[number] = {
            "counts": dict(counts), "votes": len(round_votes[number]),
            "agreement": round(local, 4) if local is not None else None,
            "uncertainty": round(1 - local, 4) if local is not None else None,
        }
    metrics = {
        "template_id": template["id"],
        "question": template["question"],
        "annotation_type": kind,
        "metric": {
            "SINGLE": "modal_share", "PREFERENCE": "modal_share", "QA": "normalized_exact_match",
            "MULTI": "mean_jaccard", "RATING": "normalized_score_closeness",
            "POINT": "normalized_point_closeness", "BBOX": "mean_box_iou",
        }.get(kind, "unsupported"),
        "votes": len(votes),
        "agreement": round(agreement, 4) if agreement is not None else None,
        "uncertainty": round(1 - agreement, 4) if agreement is not None else None,
        "counts": dict(Counter(entry["status"] for entry in entries)),
        "round_metrics": round_results,
    }
    return metrics, entries


def collect_observations(root, rounds, sample_ids, template_ids):
    history = defaultdict(list)
    observations = defaultdict(list)
    for task in rounds:
        targeted = sample_ids if task.pk == root.pk else sample_ids.intersection({task.reannotation_sample_id})
        if not targeted:
            continue
        sample, links = task_samples(task)
        included = set(links.filter(**{sample + "_id__in": targeted}).values_list(sample + "_id", flat=True))
        sample_key = sample + "_id"
        for sample_id in targeted:
            history[sample_id].append({
                "task_id": task.pk, "round_number": task.round_number,
                "status": task.status, "included": sample_id in included,
            })
        if task.status not in FINISHED or not included:
            continue

        assignments = list(
            UserTask.objects.filter(task=task, status="COMPLETED", is_excluded=False)
            .order_by("id")
            .values_list("id", "user_id", "user__username")
        )
        assignment_ids = [row[0] for row in assignments]
        # 若某 UserTask 使用切包模式，仅统计分给该用户的常规样本（自动跳过未分配样本与暗埋黄金题）
        packet_regular = defaultdict(set)
        packet_has_rows = set()
        for ut_id, sid, is_gold in UserTaskSample.objects.filter(
            user_task_id__in=assignment_ids
        ).values_list("user_task_id", sample_key, "is_gold"):
            packet_has_rows.add(ut_id)
            if not is_gold and sid is not None:
                packet_regular[ut_id].add(sid)

        records = {
            (row[sample_key], row["user_task_id"], row["template_id"]): row
            for row in AnnotationRecord.objects.filter(
                user_task__task=task,
                user_task__status="COMPLETED",
                user_task__is_excluded=False,
                template_id__in=template_ids,
                **{sample_key + "__in": included},
            ).values("id", sample_key, "user_task_id", "template_id", "answers", "coordinate_space")
        }
        for sample_id in included:
            for assignment_id, user_id, username in assignments:
                if assignment_id in packet_has_rows and sample_id not in packet_regular[assignment_id]:
                    continue
                for template_id in template_ids:
                    record = records.get((sample_id, assignment_id, template_id))
                    observations[sample_id, template_id].append({
                        "sample_id": sample_id, "template_id": template_id, "task_id": task.pk,
                        "round_number": task.round_number, "user_task_id": assignment_id,
                        "user_id": user_id, "username": username,
                        "record_id": record["id"] if record else None,
                        "answers": record["answers"] if record else [],
                        "coordinate_space": record["coordinate_space"] if record else "",
                    })
    return history, observations


def evaluate(root, rounds, rules, sample_id=None):
    kind, links = task_samples(root)
    if sample_id is not None:
        links = links.filter(**{kind + "_id": sample_id})
    samples = {getattr(link, kind + "_id"): getattr(link, kind) for link in links}
    templates = task_templates(root)
    history, observations = collect_observations(root, rounds, set(samples), [item["id"] for item in templates])
    sample_results = []
    record_results = []
    annotators = {}

    for sample_id, sample in samples.items():
        dimensions = (sample.width, sample.height) if kind == "image" else (None, None)
        label = sample.original_name or f"图片 #{sample_id}" if kind == "image" else (
            f"图片对 #{sample_id}（#{sample.first_image_id} / #{sample.second_image_id}）"
        )
        metrics = []
        inputs = [history[sample_id]]
        reasons = set()
        needed = 0
        for template in templates:
            votes = observations[sample_id, template["id"]]
            inputs.append(votes)
            metric, entries = describe_template(template, votes, dimensions)
            metrics.append(metric)
            record_results.extend(entries)
            for entry in entries:
                user = annotators.setdefault(entry["user_id"], {
                    "user_id": entry["user_id"], "username": entry["username"],
                    "counts": Counter(), "scores": [],
                })
                user["counts"][entry["status"]] += 1
                if entry["agreement"] is not None:
                    user["scores"].append(entry["agreement"])
            if metric["votes"] < rules["min_votes"]:
                reasons.add("INSUFFICIENT_VOTES")
                needed = max(needed, rules["min_votes"] - metric["votes"])
            if metric["agreement"] is not None and metric["agreement"] < rules["agreement_threshold"]:
                reasons.add("LOW_AGREEMENT")
                needed = max(needed, 1)

        sample_rounds = history[sample_id][1:]
        blocked = None
        if any(item["status"] not in FINISHED and item["included"] for item in sample_rounds):
            blocked = "ROUND_IN_PROGRESS"
        elif len(sample_rounds) >= rules["max_rounds"]:
            blocked = "ROUND_LIMIT"

        agreements = [metric["agreement"] for metric in metrics if metric["agreement"] is not None]
        votes = min((metric["votes"] for metric in metrics), default=0)
        fingerprint = sha256(json.dumps([rules, dimensions, templates, inputs], sort_keys=True).encode()).hexdigest()
        sample_results.append({
            "sample_id": sample_id, "label": label, "votes": votes,
            "agreement": min(agreements, default=None),
            "uncertainty": max((metric["uncertainty"] for metric in metrics if metric["uncertainty"] is not None), default=None),
            "templates": metrics, "rounds": history[sample_id],
            "suggestion": {"reasons": sorted(reasons), "additional_votes": min(needed, MAX_NEW_VOTES), "blocked": blocked}
            if reasons else None,
            "source_version": fingerprint,
        })

    for annotator in annotators.values():
        scores = annotator.pop("scores")
        annotator["compared_records"] = len(scores)
        annotator["agreement"] = round(fmean(scores), 4) if scores else None
        annotator["uncertainty"] = round(1 - fmean(scores), 4) if scores else None
        annotator["counts"] = dict(annotator["counts"])

    return {
        "samples": sample_results,
        "records": record_results,
        "annotators": list(annotators.values()),
    }
