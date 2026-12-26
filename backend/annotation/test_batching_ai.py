from collections import Counter
from io import BytesIO
from PIL import Image as PILImage
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from image.models import DataSet, Image
from .batching import plan_batches
from .models import AIQualityAudit, AnnotationTask, AnnotationTemplate, GoldSample, UserTask, UserTaskSample

User = get_user_model()


def _make_test_image(name="sample.jpg", color=(120, 160, 200)):
    buf = BytesIO()
    PILImage.new("RGB", (64, 48), color=color).save(buf, format="JPEG")
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type="image/jpeg")


class AutoBatchingGoldAndAIAuditTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin_b", "a@test.com", "pass1234", is_staff=True)
        self.annotators = [
            User.objects.create_user(f"rater_{i}", f"r{i}@test.com", "pass1234")
            for i in range(1, 6)
        ]
        self.dataset = DataSet.objects.create(name="美学测试集", slug="aesthetics-test", creator=self.admin)
        self.images = []
        for idx in range(12):
            img = Image.objects.create(
                file=_make_test_image(f"photo_{idx}.jpg", color=(20 * idx % 255, 100, 180)),
                original_name=f"photo_{idx}.jpg",
                uploader=self.admin,
            )
            img.datasets.add(self.dataset)
            self.images.append(img)

        self.tpl_rating = AnnotationTemplate.objects.create(
            dataset=self.dataset,
            annotation_type="RATING",
            question="整体美感",
            config={"mode": "custom", "min": "1", "max": "5", "step": "0.5", "precision": 1},
        )
        self.admin_client = APIClient()
        self.admin_client.force_authenticate(self.admin)

    def test_plan_batches_overlap_balance_gold_and_shuffle(self):
        gold1 = GoldSample.objects.create(
            dataset=self.dataset,
            sample_type="IMAGE",
            image=self.images[10],
            expected_answers={str(self.tpl_rating.id): {"min": 1.0, "max": 2.0}},
            note="明显废片",
        )
        gold2 = GoldSample.objects.create(
            dataset=self.dataset,
            sample_type="IMAGE",
            image=self.images[11],
            expected_answers={str(self.tpl_rating.id): {"min": 4.0, "max": 5.0}},
            note="明显佳作",
        )
        regular_ids = [img.id for img in self.images[:10]]
        user_ids = [u.id for u in self.annotators]

        plan = plan_batches(
            sample_ids=regular_ids,
            user_ids=user_ids,
            overlap=3,
            gold_samples=[gold1, gold2],
            gold_per_user=2,
            shuffle_per_user=True,
            seed=2026,
        )
        self.assertEqual(plan["summary"]["total_regular_samples"], 10)
        self.assertEqual(plan["summary"]["total_regular_slots"], 30)
        self.assertEqual(plan["summary"]["min_regular_per_user"], 6)
        self.assertEqual(plan["summary"]["max_regular_per_user"], 6)

        # 验证每个常规样本恰好被 3 个不同标注员覆盖，且同人无重复
        coverage = Counter()
        orders = set()
        for packet in plan["packets"]:
            self.assertEqual(packet["regular_count"], 6)
            self.assertEqual(packet["gold_count"], 2)
            self.assertEqual(packet["total_count"], 8)
            ids_in_packet = [item["sample_id"] for item in packet["items"]]
            self.assertEqual(len(ids_in_packet), len(set(ids_in_packet)))
            orders.add(tuple(ids_in_packet))
            for item in packet["items"]:
                if not item["is_gold"]:
                    coverage[item["sample_id"]] += 1

        self.assertEqual(len(coverage), 10)
        self.assertTrue(all(v == 3 for v in coverage.values()))
        self.assertGreater(len(orders), 1)

    def test_end_to_end_gold_dispatch_l1_exclude_l2_quality_and_l3_ai_audit(self):
        # 1. 通过 API 创建 1 道黄金校准题（photo_11 明显佳作：4.0 ~ 5.0 分）
        gold_img = self.images[11]
        resp = self.admin_client.post(
            "/api/annotation/gold-samples/",
            {
                "dataset_id": self.dataset.id,
                "sample_type": "IMAGE",
                "image_id": gold_img.id,
                "expected_answers": {str(self.tpl_rating.id): {"min": 4.0, "max": 5.0}},
                "note": "高美感基准图",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 200, resp.data)

        # 2. 创建任务（3 张常规图），并通过 Dispatch API 预览并派发给 3 位标注员（overlap=3, 每人暗埋 1 黄金题）
        task = AnnotationTask.objects.create(
            name="美学切包与三级质检测试",
            description="测试描述",
            dataset=self.dataset,
            image_count=3,
            annotator_count=3,
            sample_type="IMAGE",
            creator=self.admin,
        )
        selected_users = [u.id for u in self.annotators[:3]]
        regular_sample_ids = [img.id for img in self.images[:3]]

        preview_res = self.admin_client.post(
            f"/api/annotation/tasks/{task.id}/dispatch/",
            {
                "preview": True,
                "sample_ids": regular_sample_ids,
                "user_ids": selected_users,
                "overlap": 3,
                "gold_per_user": 1,
                "shuffle_per_user": True,
                "seed": 77,
            },
            format="json",
        )
        self.assertEqual(preview_res.status_code, 200, preview_res.data)
        self.assertTrue(preview_res.data["preview"])
        self.assertEqual(len(preview_res.data["packets"]), 3)
        self.assertEqual(preview_res.data["packets"][0]["total_count"], 4)

        dispatch_res = self.admin_client.post(
            f"/api/annotation/tasks/{task.id}/dispatch/",
            {
                "preview": False,
                "sample_ids": regular_sample_ids,
                "user_ids": selected_users,
                "overlap": 3,
                "gold_per_user": 1,
                "shuffle_per_user": True,
                "seed": 77,
            },
            format="json",
        )
        self.assertEqual(dispatch_res.status_code, 200, dispatch_res.data)
        task.refresh_from_db()
        self.assertEqual(task.status, "ONGOING")
        self.assertEqual(UserTaskSample.objects.filter(user_task__task=task).count(), 12)

        # 3. 3 位标注员完成标注：
        #    - rater_1、rater_2 认真标注：常规图全给 4.0 分，黄金题给 4.5 分（通过！）
        #    - rater_3 划水乱标：常规图全给 1.0 分，黄金题也给 1.0 分（黄金题 FAIL！）
        for idx, rater in enumerate(self.annotators[:3]):
            ut = UserTask.objects.get(task=task, user=rater)
            c = APIClient()
            c.force_authenticate(rater)
            cur = c.get(f"/api/annotation/current-user-task/?user_task_id={ut.id}")
            self.assertEqual(cur.status_code, 200)
            self.assertEqual(len(cur.data["images"]), 4)
            # 确认没有向标注员泄露 is_gold 字段
            self.assertTrue(all("is_gold" not in row for row in cur.data["images"]))

            for row in cur.data["images"]:
                if idx < 2:
                    score = "4.5" if row["id"] == gold_img.id else "4"
                else:
                    score = "1"
                save_res = c.post(
                    "/api/annotation/annotation-record/",
                    {
                        "user_task_id": ut.id,
                        "image_id": row["id"],
                        "records": {str(self.tpl_rating.id): [score]},
                    },
                    format="json",
                )
                self.assertEqual(save_res.status_code, 200, save_res.data)

            submit_res = c.post("/api/annotation/current-user-task/", {"user_task_id": ut.id}, format="json")
            self.assertEqual(submit_res.status_code, 200, submit_res.data)

        task.refresh_from_db()
        self.assertEqual(task.status, "COMPLETED")

        # 4. 运行 L2 质检（屏蔽 rater_3 前一致率偏低）
        run1 = self.admin_client.post(
            f"/api/annotation/tasks/{task.id}/quality/",
            {"min_votes": 2, "agreement_threshold": 0.8},
            format="json",
        )
        self.assertEqual(run1.status_code, 201, run1.data)

        q_before = self.admin_client.get(f"/api/annotation/tasks/{task.id}/quality/").data
        # L1 黄金题质检应精准识别 rater_3 为 FAIL，rater_1/2 为 PASS
        gold_by_user = {row["username"]: row for row in q_before["gold_qc"]}
        self.assertEqual(gold_by_user["rater_1"]["status"], "PASS")
        self.assertEqual(gold_by_user["rater_2"]["status"], "PASS")
        self.assertEqual(gold_by_user["rater_3"]["status"], "FAIL")
        # 常规样本仅 3 个，黄金题绝不污染 L2 常规样本列表
        self.assertEqual(len(q_before["result"]["samples"]), 3)
        self.assertLess(q_before["result"]["samples"][0]["agreement"], 0.8)

        # 5. L3 单样本 AI 视觉分歧审计 + 任务级诊断（本地 mock 模式）
        sample_id = regular_sample_ids[0]
        ai_sample = self.admin_client.post(
            f"/api/annotation/tasks/{task.id}/ai-audit/",
            {"scope": "SAMPLE", "sample_id": sample_id},
            format="json",
        )
        self.assertEqual(ai_sample.status_code, 201, ai_sample.data)
        self.assertEqual(ai_sample.data["result"]["root_cause_type"], "ANNOTATOR_ERROR")
        suggested = ai_sample.data["result"]["suggested_decisions"]
        self.assertIn(str(self.tpl_rating.id), suggested)

        ai_task = self.admin_client.post(
            f"/api/annotation/tasks/{task.id}/ai-audit/",
            {"scope": "TASK"},
            format="json",
        )
        self.assertEqual(ai_task.status_code, 201, ai_task.data)
        self.assertTrue(len(ai_task.data["result"]["priority_actions"]) >= 1)

        # 6. 管理员直接采纳 AI 推荐终审值 -> AIQualityAudit.adoption_status 自动变为 ADOPTED
        adj_res = self.admin_client.post(
            f"/api/annotation/tasks/{task.id}/adjudication/",
            {"sample_id": sample_id, "decisions": suggested, "note": "采纳AI建议"},
            format="json",
        )
        self.assertEqual(adj_res.status_code, 200, adj_res.data)
        audit_obj = AIQualityAudit.objects.get(pk=ai_sample.data["id"])
        self.assertEqual(audit_obj.adoption_status, "ADOPTED")

        # 一键将终审样本转为数据集黄金校准题
        promote_res = self.admin_client.post(
            f"/api/annotation/tasks/{task.id}/adjudication/to-gold/",
            {"sample_id": sample_id, "rating_tolerance": 0.5},
            format="json",
        )
        self.assertEqual(promote_res.status_code, 200, promote_res.data)
        self.assertTrue(GoldSample.objects.filter(dataset=self.dataset, image_id=sample_id, is_active=True).exists())

        # 7. L1 一键屏蔽 rater_3 -> 重跑 L2 质检，一致率飙升至 100%！
        ut3 = UserTask.objects.get(task=task, user=self.annotators[2])
        excl_res = self.admin_client.post(
            f"/api/annotation/tasks/{task.id}/annotators/{ut3.id}/exclude/",
            {"is_excluded": True, "reason": "黄金题 0% 通过"},
            format="json",
        )
        self.assertEqual(excl_res.status_code, 200, excl_res.data)

        run2 = self.admin_client.post(
            f"/api/annotation/tasks/{task.id}/quality/",
            {"min_votes": 2, "agreement_threshold": 0.8},
            format="json",
        )
        self.assertEqual(run2.status_code, 201, run2.data)
        q_after = self.admin_client.get(f"/api/annotation/tasks/{task.id}/quality/").data
        self.assertEqual(q_after["result"]["samples"][0]["votes"], 2)
        self.assertEqual(q_after["result"]["samples"][0]["agreement"], 1.0)
        self.assertEqual(q_after["ai_telemetry"]["direct_adoption_rate"], 1.0)
