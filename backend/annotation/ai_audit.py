import base64
from collections import Counter
import io
import json
import os
import re
from statistics import fmean
import time
import urllib.error
import urllib.request

from PIL import Image as PILImage, ImageStat
from rest_framework.exceptions import ValidationError

from .workflow import normalize_answer, task_templates


ROOT_CAUSE_LABELS = {
    "AMBIGUOUS_SAMPLE": "样本本身视觉边界模糊/难分高下",
    "GUIDELINE_AMBIGUITY": "题目口径或判分标准存在歧义",
    "ANNOTATOR_ERROR": "个别标注员疑似误标或敷衍",
}

ACTION_LABELS = {
    "ADJUDICATE": "建议管理员直接终审裁定",
    "REANNOTATE": "建议补充规范后追加复标",
    "TIE_OR_DISCARD": "建议判平局或剔除低质样本",
}


def get_ai_runtime_config():
    api_key = (os.getenv("AI_API_KEY") or "").strip()
    provider_env = (os.getenv("AI_PROVIDER") or "").strip().lower()
    if provider_env == "mock" or not api_key:
        return {
            "provider": "mock",
            "configured": False,
            "base_url": os.getenv("AI_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1").rstrip("/"),
            "api_key": "",
            "vision_model": os.getenv("AI_VISION_MODEL", "qwen2.5-vl-72b-instruct"),
            "text_model": os.getenv("AI_TEXT_MODEL") or os.getenv("AI_VISION_MODEL", "qwen-plus"),
            "timeout": int(os.getenv("AI_TIMEOUT_SECONDS", "60")),
        }
    return {
        "provider": "openai_compatible",
        "configured": True,
        "base_url": os.getenv("AI_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1").rstrip("/"),
        "api_key": api_key,
        "vision_model": os.getenv("AI_VISION_MODEL", "qwen2.5-vl-72b-instruct"),
        "text_model": os.getenv("AI_TEXT_MODEL") or os.getenv("AI_VISION_MODEL", "qwen-plus"),
        "timeout": int(os.getenv("AI_TIMEOUT_SECONDS", "60")),
    }


def _encode_image_data_url(image_obj, max_side=768):
    """压缩图片长边并转为 JPEG Data URL，大幅节省多模态 Vision Token"""
    if not image_obj or not image_obj.file:
        return None
    try:
        with image_obj.file.open("rb") as fh:
            img = PILImage.open(fh)
            img = img.convert("RGB")
            w, h = img.size
            longest = max(w, h)
            if longest > max_side:
                scale = max_side / float(longest)
                img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), PILImage.Resampling.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=82, optimize=True)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{b64}"
    except Exception:
        return None


def _basic_image_stats(image_obj):
    """提取基础图像客观特征（分辨率、亮度、对比度），用于本地演示分析与辅助提示"""
    if not image_obj or not image_obj.file:
        return {"width": getattr(image_obj, "width", None), "height": getattr(image_obj, "height", None)}
    try:
        with image_obj.file.open("rb") as fh:
            img = PILImage.open(fh).convert("L")
            w, h = img.size
            stat = ImageStat.Stat(img)
            return {
                "width": w,
                "height": h,
                "mean_brightness": round(stat.mean[0], 1),
                "contrast_std": round(stat.stddev[0], 1),
            }
    except Exception:
        return {"width": getattr(image_obj, "width", None), "height": getattr(image_obj, "height", None)}


def _extract_json_object(raw_text):
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start : end + 1]
    return json.loads(text)


def _call_openai_compatible(cfg, messages, model_name):
    url = f"{cfg['base_url']}/chat/completions"
    payload = {
        "model": model_name,
        "messages": messages,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['api_key']}",
        },
        method="POST",
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=cfg["timeout"]) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="ignore")[:300]
        raise ValidationError(f"多模态模型接口调用失败（HTTP {exc.code}）：{err_body}")
    except Exception as exc:
        raise ValidationError(f"多模态模型连接失败：{exc}")
    latency_ms = int((time.monotonic() - t0) * 1000)

    choice = (body.get("choices") or [{}])[0]
    content = (choice.get("message") or {}).get("content") or "{}"
    if isinstance(content, list):
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    usage = body.get("usage") or {}
    parsed = _extract_json_object(content)
    return {
        "parsed": parsed,
        "latency_ms": latency_ms,
        "prompt_tokens": int(usage.get("prompt_tokens") or 0),
        "completion_tokens": int(usage.get("completion_tokens") or 0),
    }


def _sanitize_suggested_decisions(raw_decisions, templates):
    """严格用后端 normalize_answer 校验 AI 给出的推荐终审值，防止脏数据污染 SampleAdjudication"""
    if not isinstance(raw_decisions, dict):
        return {}
    tpl_map = {str(t["id"]): t for t in templates}
    cleaned = {}
    for tid, values in raw_decisions.items():
        key = str(tid)
        if key not in tpl_map:
            continue
        vals = values if isinstance(values, list) else ([values] if values not in (None, "") else [])
        try:
            norm = normalize_answer(tpl_map[key], vals)
            if norm:
                cleaned[key] = norm
        except ValidationError:
            continue
    return cleaned


def _mock_sample_audit(sample_kind, sample_obj, templates, sample_metrics, sample_records, gold_map):
    """无 API Key 时的本地确定性视觉+分歧演示分析（便于零成本开发、测试与项目演示）"""
    observations = []
    if sample_kind == "pair":
        s1 = _basic_image_stats(sample_obj.first_image)
        s2 = _basic_image_stats(sample_obj.second_image)
        observations.append(
            f"左图（#{sample_obj.first_image_id}）分辨率 {s1.get('width') or '?'}×{s1.get('height') or '?'}，"
            f"平均亮度 {s1.get('mean_brightness', '-')}，对比度标准差 {s1.get('contrast_std', '-')}"
        )
        observations.append(
            f"右图（#{sample_obj.second_image_id}）分辨率 {s2.get('width') or '?'}×{s2.get('height') or '?'}，"
            f"平均亮度 {s2.get('mean_brightness', '-')}，对比度标准差 {s2.get('contrast_std', '-')}"
        )
    else:
        st = _basic_image_stats(sample_obj)
        observations.append(
            f"样本图像（#{sample_obj.id}）分辨率 {st.get('width') or '?'}×{st.get('height') or '?'}，"
            f"平均亮度 {st.get('mean_brightness', '-')}，对比度标准差 {st.get('contrast_std', '-')}"
        )

    # 检查是否存在 L1 黄金题警告的标注员
    low_gold_users = [
        rec["username"]
        for rec in sample_records
        if (gold_map.get(rec["user_id"]) or {}).get("status") in ("FAIL", "WARN")
    ]
    low_gold_users = list(dict.fromkeys(low_gold_users))

    suggested = {}
    disagreement_notes = []
    for tpl in templates:
        tid = str(tpl["id"])
        kind = tpl["annotation_type"]
        valid_recs = [r for r in sample_records if r["template_id"] == tpl["id"] and r.get("answers")]
        if not valid_recs:
            continue
        if kind in ("SINGLE", "PREFERENCE"):
            counter = Counter(r["answers"][0] for r in valid_recs if r["answers"])
            top_val, top_cnt = counter.most_common(1)[0]
            suggested[tid] = [top_val]
            if len(counter) > 1:
                dist = " / ".join(f"{k}:{v}票" for k, v in counter.most_common())
                disagreement_notes.append(f"题目「{tpl['question']}」出现投票分散（{dist}）")
        elif kind == "RATING":
            vals = []
            for r in valid_recs:
                try:
                    vals.append(float(r["answers"][0]))
                except (ValueError, TypeError):
                    pass
            if vals:
                avg = fmean(vals)
                step = float((tpl.get("config") or {}).get("step") or 0.5)
                low = float((tpl.get("config") or {}).get("min", 1))
                high = float((tpl.get("config") or {}).get("max", 5))
                snapped = round(round((avg - low) / step) * step + low, 4)
                snapped = max(low, min(high, snapped))
                suggested[tid] = [f"{snapped:g}"]
                if max(vals) - min(vals) >= (high - low) * 0.35:
                    disagreement_notes.append(
                        f"题目「{tpl['question']}」评分跨度较大（{min(vals):g} ~ {max(vals):g}，均值 {avg:.2f}）"
                    )
        elif kind == "MULTI":
            flat = Counter(opt for r in valid_recs for opt in r["answers"])
            majority = [opt for opt, cnt in flat.most_common() if cnt * 2 >= len(valid_recs)]
            if majority:
                suggested[tid] = majority

    suggested = _sanitize_suggested_decisions(suggested, templates)

    agreement = sample_metrics.get("agreement")
    if low_gold_users:
        root_type = "ANNOTATOR_ERROR"
        action = "ADJUDICATE"
        summary = (
            f"参与该样本的标注员中，{', '.join(low_gold_users)} 在 L1 黄金校准题上表现偏低，分歧大概率源于个别标注员理解偏移或敷衍。"
            + (f"具体表现：{'；'.join(disagreement_notes)}。" if disagreement_notes else "")
        )
    elif agreement is not None and agreement < 0.55:
        root_type = "GUIDELINE_AMBIGUITY"
        action = "REANNOTATE"
        summary = (
            f"该样本一致率仅 {round(agreement * 100)}%，多人视角差异显著，建议检查判分边界（如曝光/构图权重）后再决定终审或复标。"
            + (f"具体表现：{'；'.join(disagreement_notes)}。" if disagreement_notes else "")
        )
    else:
        root_type = "AMBIGUOUS_SAMPLE"
        action = "ADJUDICATE"
        summary = (
            "该样本处于中等分歧区间，画面客观特征较为接近，建议管理员结合参考众数/均值直接终审定案。"
            + (f"具体表现：{'；'.join(disagreement_notes)}。" if disagreement_notes else "")
        )

    observations.append("（当前为本地演示模式：配置 backend/.env 中的 AI_API_KEY 后将自动切换真实多模态 VLM 深度看图分析）")

    return {
        "result": {
            "visual_observations": observations,
            "root_cause_type": root_type,
            "root_cause_label": ROOT_CAUSE_LABELS[root_type],
            "root_cause_summary": summary,
            "recommended_action": action,
            "recommended_action_label": ACTION_LABELS[action],
            "suggested_decisions": suggested,
            "confidence": 0.76 if not low_gold_users else 0.84,
            "guideline_tip": "建议在题目说明中明确「构图平衡」与「曝光/清晰度」发生冲突时的优先级判断标准。",
            "is_demo_mode": True,
        },
        "provider": "mock",
        "model_name": "local-demo-analyzer",
        "latency_ms": 18,
        "prompt_tokens": 0,
        "completion_tokens": 0,
    }


def run_sample_visual_audit(root, sample_kind, sample_obj, sample_metrics, sample_records, gold_summary):
    """L3 单样本多模态视觉分歧审计"""
    cfg = get_ai_runtime_config()
    templates = task_templates(root)
    gold_map = {item["user_id"]: item for item in (gold_summary or [])}

    if cfg["provider"] == "mock":
        return _mock_sample_audit(sample_kind, sample_obj, templates, sample_metrics, sample_records, gold_map)

    # 构造真实多模态 VLM Prompt
    content = []
    if sample_kind == "pair":
        u1 = _encode_image_data_url(sample_obj.first_image)
        u2 = _encode_image_data_url(sample_obj.second_image)
        content.append({"type": "text", "text": "以下依次为成对比较样本的【左图 FIRST】与【右图 SECOND】："})
        if u1:
            content.append({"type": "image_url", "image_url": {"url": u1}})
        if u2:
            content.append({"type": "image_url", "image_url": {"url": u2}})
    else:
        u = _encode_image_data_url(sample_obj)
        if u:
            content.append({"type": "image_url", "image_url": {"url": u}})

    compact_records = [
        {
            "username": r["username"],
            "template_id": r["template_id"],
            "answers": r["answers"],
            "gold_status": (gold_map.get(r["user_id"]) or {}).get("status", "NONE"),
        }
        for r in sample_records
    ]
    prompt_payload = {
        "task_name": root.name,
        "task_description": root.description,
        "sample_type": root.sample_type,
        "templates": [
            {
                "id": t["id"],
                "type": t["annotation_type"],
                "question": t["question"],
                "options": t.get("options", []),
                "config": t.get("config", {}),
            }
            for t in templates
        ],
        "agreement": sample_metrics.get("agreement"),
        "votes": sample_metrics.get("votes"),
        "annotator_records": compact_records,
    }

    system_prompt = (
        "你是图像美学与视觉数据标注平台的资深质检专家。请严格结合提供的原图与多位标注员的分歧记录，"
        "给出客观、可核验的视觉分析与终审参考建议，避免空泛套话。必须只输出一个合法 JSON 对象，字段如下：\n"
        "- visual_observations: 字符串数组（2~4 条基于画面的客观视觉差异/特征，如清晰度、光线、主体构图、明显缺陷）\n"
        "- root_cause_type: 仅限 AMBIGUOUS_SAMPLE | GUIDELINE_AMBIGUITY | ANNOTATOR_ERROR 之一\n"
        "- root_cause_summary: 简洁中文分歧归因（80~160字）\n"
        "- recommended_action: 仅限 ADJUDICATE | REANNOTATE | TIE_OR_DISCARD 之一\n"
        "- suggested_decisions: 对象，键为 template_id 字符串，值为严格符合对应题型格式的答案数组（如 PREFERENCE 用 ['FIRST']/'SECOND'/'TIE'，RATING 用 ['4']）\n"
        "- confidence: 0 到 1 之间的小数\n"
        "- guideline_tip: 一句话标注规范补充建议"
    )
    content.append({
        "type": "text",
        "text": "请分析以下样本的标注分歧并输出 JSON：\n" + json.dumps(prompt_payload, ensure_ascii=False),
    })

    call = _call_openai_compatible(
        cfg,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": content},
        ],
        model_name=cfg["vision_model"],
    )
    parsed = call["parsed"]
    root_type = parsed.get("root_cause_type")
    if root_type not in ROOT_CAUSE_LABELS:
        root_type = "AMBIGUOUS_SAMPLE"
    action = parsed.get("recommended_action")
    if action not in ACTION_LABELS:
        action = "ADJUDICATE"
    suggested = _sanitize_suggested_decisions(parsed.get("suggested_decisions"), templates)
    try:
        conf = max(0.0, min(1.0, float(parsed.get("confidence", 0.75))))
    except (TypeError, ValueError):
        conf = 0.75

    return {
        "result": {
            "visual_observations": [str(x) for x in (parsed.get("visual_observations") or [])[:5]],
            "root_cause_type": root_type,
            "root_cause_label": ROOT_CAUSE_LABELS[root_type],
            "root_cause_summary": str(parsed.get("root_cause_summary") or ""),
            "recommended_action": action,
            "recommended_action_label": ACTION_LABELS[action],
            "suggested_decisions": suggested,
            "confidence": round(conf, 2),
            "guideline_tip": str(parsed.get("guideline_tip") or ""),
            "is_demo_mode": False,
        },
        "provider": cfg["provider"],
        "model_name": cfg["vision_model"],
        "latency_ms": call["latency_ms"],
        "prompt_tokens": call["prompt_tokens"],
        "completion_tokens": call["completion_tokens"],
    }


def run_task_quality_diagnosis(root, quality_result, gold_summary, sample_objects_map):
    """L3 任务级质检诊断：脚本漏斗筛选 Top 争议样本 + VLM 汇总归因与《复标规范补丁》"""
    cfg = get_ai_runtime_config()
    templates = task_templates(root)
    samples = quality_result.get("samples") or []
    records = quality_result.get("records") or []

    # 第一层漏斗（确定性脚本）：挑出最需要关注的 Top 4 低一致样本
    disputed = sorted(
        [s for s in samples if s.get("suggestion") or (s.get("agreement") is not None and s["agreement"] < 0.75)],
        key=lambda s: (s.get("agreement") if s.get("agreement") is not None else 1.0, s.get("votes", 0)),
    )[:4]

    failing_annotators = [g for g in (gold_summary or []) if g.get("status") in ("FAIL", "WARN") or g.get("is_excluded")]
    low_tpl_metrics = []
    for tpl in templates:
        t_agreements = [
            m["agreement"]
            for s in samples
            for m in (s.get("templates") or [])
            if m["template_id"] == tpl["id"] and m.get("agreement") is not None
        ]
        avg_a = round(fmean(t_agreements), 4) if t_agreements else None
        low_tpl_metrics.append({
            "template_id": tpl["id"],
            "question": tpl["question"],
            "annotation_type": tpl["annotation_type"],
            "avg_agreement": avg_a,
        })
    low_tpl_metrics.sort(key=lambda x: x["avg_agreement"] if x["avg_agreement"] is not None else 1.0)

    if cfg["provider"] == "mock":
        guideline_patches = []
        for item in low_tpl_metrics[:2]:
            if item["avg_agreement"] is None or item["avg_agreement"] < 0.85:
                guideline_patches.append({
                    "template_id": item["template_id"],
                    "question": item["question"],
                    "issue": f"当前平均一致率 {round((item['avg_agreement'] or 0) * 100)}%，存在边界分歧",
                    "suggested_addition": f"针对「{item['question']}」，建议明确极端案例与中间档位的判定依据（例如清晰度优先于色彩饱和度、微小差异判平局）。",
                })

        priority_actions = []
        if failing_annotators:
            names = "、".join(a["username"] for a in failing_annotators)
            priority_actions.append(f"【L1 人员拦截】标注员 {names} 在黄金题上未达标或已被标记，建议屏蔽其异常记录后重新运行质检。")
        if disputed:
            ids_str = "、".join(f"#{s['sample_id']}" for s in disputed[:3])
            priority_actions.append(f"【L3 重点终审】优先查看低一致样本 {ids_str}，使用单样本「AI 视觉分析」辅助完成终审或按需发起复标。")
        if guideline_patches:
            priority_actions.append("【规范迭代】发起下一轮复标前，建议将下方《复标规范补充说明》附入任务描述，减少同类边界分歧。")
        if not priority_actions:
            priority_actions.append("当前任务整体一致性表现良好，可直接终审收尾并导出数据集。")

        n_fail = len(failing_annotators)
        n_disp = len(disputed)
        annotator_pct = 45 if n_fail else 15
        guideline_pct = 45 if guideline_patches else 25
        sample_pct = max(10, 100 - annotator_pct - guideline_pct)

        return {
            "result": {
                "executive_summary": (
                    f"共评估 {len(samples)} 个样本，识别出 {n_disp} 个重点关注/低一致样本"
                    + (f"，并检测到 {n_fail} 位 L1 黄金题预警标注员。" if n_fail else "。")
                    + "建议按「先 L1 清理异常人员 → 再 L3 看图终审/修订规范 → 最后精准复标」顺序处理。（当前为本地演示模式）"
                ),
                "root_cause_breakdown": {
                    "guideline_ambiguity": guideline_pct,
                    "sample_difficulty": sample_pct,
                    "annotator_drift": annotator_pct,
                },
                "guideline_patches": guideline_patches,
                "priority_actions": priority_actions,
                "inspected_sample_ids": [s["sample_id"] for s in disputed],
                "is_demo_mode": True,
            },
            "provider": "mock",
            "model_name": "local-demo-analyzer",
            "latency_ms": 22,
            "prompt_tokens": 0,
            "completion_tokens": 0,
        }

    # 真实多模态 VLM 汇总诊断（仅附带脚本筛出的 Top 3 争议样本图，极省 Token）
    content = []
    for s in disputed[:3]:
        sid = s["sample_id"]
        obj = sample_objects_map.get(sid)
        if not obj:
            continue
        if root.sample_type == "PAIR":
            content.append({"type": "text", "text": f"争议样本 #{sid}（一致率 {s.get('agreement')}）左图与右图："})
            for img_side in (obj.first_image, obj.second_image):
                u = _encode_image_data_url(img_side, max_side=512)
                if u:
                    content.append({"type": "image_url", "image_url": {"url": u}})
        else:
            content.append({"type": "text", "text": f"争议样本 #{sid}（一致率 {s.get('agreement')}）："})
            u = _encode_image_data_url(obj, max_side=512)
            if u:
                content.append({"type": "image_url", "image_url": {"url": u}})

    summary_payload = {
        "task_name": root.name,
        "task_description": root.description,
        "total_samples": len(samples),
        "disputed_samples": [
            {
                "sample_id": s["sample_id"],
                "label": s["label"],
                "agreement": s.get("agreement"),
                "votes": s.get("votes"),
                "records": [
                    {"user": r["username"], "tid": r["template_id"], "ans": r["answers"]}
                    for r in records
                    if r["sample_id"] == s["sample_id"]
                ],
            }
            for s in disputed
        ],
        "template_agreements": low_tpl_metrics,
        "gold_qc_alerts": [
            {"username": a["username"], "pass_rate": a.get("pass_rate"), "status": a.get("status"), "excluded": a.get("is_excluded")}
            for a in failing_annotators
        ],
    }

    system_prompt = (
        "你是图像数据质检主管 AI。结合已由确定性脚本筛出的争议样本原图、各题型平均一致率及 L1 黄金题预警，"
        "输出严格 JSON 格式的任务级质检决策诊断报告，包含：\n"
        "- executive_summary: 100~180字总结\n"
        "- root_cause_breakdown: { guideline_ambiguity: 整数百分比, sample_difficulty: 整数百分比, annotator_drift: 整数百分比 }（三者和为100）\n"
        "- guideline_patches: 数组，每项含 template_id, question, issue, suggested_addition（可直接附到下一轮复标说明里的具体视觉边界规则）\n"
        "- priority_actions: 2~4 条按优先级排序的可执行动作建议"
    )
    content.append({"type": "text", "text": json.dumps(summary_payload, ensure_ascii=False)})

    call = _call_openai_compatible(
        cfg,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": content},
        ],
        model_name=cfg["vision_model"],
    )
    parsed = call["parsed"]
    return {
        "result": {
            "executive_summary": str(parsed.get("executive_summary") or ""),
            "root_cause_breakdown": parsed.get("root_cause_breakdown") or {
                "guideline_ambiguity": 40,
                "sample_difficulty": 40,
                "annotator_drift": 20,
            },
            "guideline_patches": parsed.get("guideline_patches") or [],
            "priority_actions": [str(x) for x in (parsed.get("priority_actions") or [])[:6]],
            "inspected_sample_ids": [s["sample_id"] for s in disputed],
            "is_demo_mode": False,
        },
        "provider": cfg["provider"],
        "model_name": cfg["vision_model"],
        "latency_ms": call["latency_ms"],
        "prompt_tokens": call["prompt_tokens"],
        "completion_tokens": call["completion_tokens"],
    }
