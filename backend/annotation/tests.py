import io
import json
from zipfile import ZipFile

from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from rest_framework.test import APITestCase

from image.models import DataSet, Image, ImageCategory
from .models import AnnotationRecord, AnnotationTask, AnnotatorProfile, UserTask


class AnnotationWorkflowTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user("workflow-admin", is_staff=True)
        cls.worker = User.objects.create_user("workflow-worker")
        cls.profile = AnnotatorProfile.objects.create(user=cls.worker)
        cls.dataset = DataSet.objects.create(name="Primary", slug="primary")
        cls.profile.datasets.add(cls.dataset)
        for name in ("A", "B", "C"):
            category = ImageCategory.objects.create(name=name, slug=name.lower())
            image, = Image.objects.bulk_create([Image(file=f"images/{name}.png", category=category)])
            image.datasets.add(cls.dataset)
        cls.images = list(Image.objects.order_by("id"))

    def request(self, method, endpoint, data=None, expect=200, *, actor=None):
        self.client.force_authenticate(user=actor or self.admin)
        action = getattr(self.client, method)
        response = action(f"/api/annotation/{endpoint}/", data or {}, format="json")
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def template(self, kind, question=None, dataset=None, **fields):
        return self.request("post", "annotation-template", {
            "dataset_id": (dataset or self.dataset).pk,
            "annotation_type": kind,
            "question": question or kind,
            **fields,
        }).data["id"]

    def publish(self, *, dataset=None, pairs=None, worker=None):
        task = self.request("post", "annotation-task", {
            "dataset_id": (dataset or self.dataset).pk,
            "name": "Workflow test",
            "description": "Published task",
            "annotator_count": 1,
            "image_count": len(pairs) if pairs else 1,
            "sample_type": "PAIR" if pairs else "IMAGE",
        }, 201).data["id"]
        data = {"task_id": task}
        if pairs is not None:
            data["pairs"] = pairs
        self.request("post", "task-target-image", data)
        self.request("post", "user-task", {"task_id": task})
        assignment = UserTask.objects.get(task_id=task, user=worker or self.worker)
        state = self.request("get", "current-user-task", {
            "user_task_id": assignment.pk,
        }, actor=assignment.user).data
        return task, assignment, state

    def save(self, assignment, sample_id, records, *, pair=False, expect=200):
        return self.request("post", "annotation-record", {
            "user_task_id": assignment.pk,
            "pair_id" if pair else "image_id": sample_id,
            "records": {str(template): answer for template, answer in records.items()},
        }, expect, actor=assignment.user)

    def finish(self, task, assignment):
        self.request("post", "current-user-task", {"user_task_id": assignment.pk}, actor=assignment.user)
        self.request("post", "annotation-task-review", {"task_id": task})

    def export(self, dataset=None):
        response = self.request("get", "dataset-images-annotation-export", {
            "dataset_id": (dataset or self.dataset).pk,
        })
        with ZipFile(io.BytesIO(response.content)) as archive:
            return {name: json.loads(archive.read(name)) for name in archive.namelist()}

    def test_legacy_types_version_and_export(self):
        single = self.template("SINGLE", "Old question", options=["A", "B"])
        multi = self.template("MULTI", options=["C", "D"])
        qa = self.template("QA")
        point = self.template("POINT")
        task, assignment, state = self.publish()
        sample = state["images"][0]["id"]
        self.request("put", "annotation-template", {
            "template_id": single, "question": "Edited question", "options": ["X", "Y"],
        })
        self.request("delete", f"annotation-template/{multi}")
        self.template("QA", "New question")

        old_answers = {single: ["A"], multi: ["C", "D"], qa: ["note"], point: ["2", "4"]}
        self.save(assignment, sample, old_answers)
        self.finish(task, assignment)
        data = next(iter(self.export().values()))
        self.assertEqual({record["template_id"]: record["answers"] for record in data["records"]}, old_answers)
        templates = {item["id"]: item for item in data["task_templates"][str(task)]}
        self.assertEqual(templates[single]["question"], "Old question")
        self.assertEqual(templates[single]["options"], ["A", "B"])
        self.assertEqual(set(templates), set(old_answers))

    def test_rating_range_step_zero_and_atomic_batch(self):
        quality = self.template("RATING", "Quality", config={"min": "-1", "max": "2", "step": "0.5"})
        detail = self.template("RATING", "Detail", config={"min": "0", "max": "1", "step": "0.25"})
        task, assignment, state = self.publish()
        sample = state["images"][0]["id"]

        for invalid in ["0.1", "-1.5", "2.5", True, "NaN", "Infinity", "1e-999"]:
            self.save(assignment, sample, {detail: ["0.25"], quality: [invalid]}, expect=400)
            self.assertFalse(AnnotationRecord.objects.filter(user_task=assignment).exists())
        self.save(assignment, sample, {quality: ["-1"], detail: [0]})
        self.save(assignment, sample, {quality: [2], detail: [1]})
        self.save(assignment, sample, {detail: ["0.75"], quality: ["1.1"]}, expect=400)
        self.assertEqual(AnnotationRecord.objects.get(user_task=assignment, template_id=detail).answers, ["1"])
        self.save(assignment, sample, {quality: [0], detail: ["0.50"]})
        self.finish(task, assignment)
        results = next(iter(self.export().values()))["records"]
        self.assertEqual({item["template_id"]: item["answers"] for item in results}, {quality: ["0"], detail: ["0.5"]})

    def test_shared_image_pairs_progress_preference_review_and_export(self):
        preference = self.template("PREFERENCE", "Which image?")
        first, second, third = [image.pk for image in self.images]
        task, assignment, state = self.publish(pairs=[[second, first], [first, third]])
        self.assertEqual(state["task"]["sample_type"], "PAIR")
        one, two = state["images"]
        self.assertNotEqual(one["id"], two["id"])
        for sample in (one, two):
            sides = {side["side"]: side["id"] for side in sample["sides"]}
            self.assertEqual(sides["FIRST"], first)
        self.save(assignment, one["id"], {preference: ["SECOND"]}, pair=True)
        self.save(assignment, two["id"], {preference: ["TIE"]}, pair=True)
        self.save(assignment, two["id"], {preference: ["SKIP"]}, pair=True)
        progress = self.request("get", "user-task", {"task_id": task}).data["results"][0]
        self.assertEqual((progress["completed_images"], progress["total_images"]), (2, 2))
        self.request("post", "current-user-task", {"user_task_id": assignment.pk}, actor=self.worker)
        self.request("delete", "annotation-task-review", {"task_id": task, "pair_id": two["id"]})
        self.assertTrue(AnnotationRecord.objects.filter(pair_id=two["id"]).exists())
        self.request("put", "annotation-task-review", {"task_id": task, "pair_id": two["id"]})
        self.request("post", "annotation-task-review", {"task_id": task})
        export = self.export()
        one_data = export[f'pairs/{one["id"]}.json']
        two_data = export[f'pairs/{two["id"]}.json']
        self.assertEqual(one_data["pair"]["second_image_id"], second)
        self.assertEqual(one_data["pair"]["first_image_name"], f"{first}.png")
        self.assertEqual(one_data["pair"]["second_image_name"], f"{second}.png")
        self.assertEqual(one_data["records"][0]["answers"], ["SECOND"])
        self.assertEqual(two_data["records"][0]["answers"], ["SKIP"])

    def test_shared_image_export_stays_in_dataset(self):
        second_dataset = DataSet.objects.create(name="Secondary", slug="secondary")
        self.profile.datasets.add(second_dataset)
        self.images[0].datasets.add(second_dataset)
        primary = self.template("QA", "Primary")
        secondary = self.template("QA", "Secondary", dataset=second_dataset)
        dataset_name = {"primary": "ours", "secondary": "theirs"}
        image = self.images[0]
        for dataset, template in [(self.dataset, primary), (second_dataset, secondary)]:
            # Target just the image shared by both datasets.
            dataset.images.set([image])
            task, assignment, state = self.publish(dataset=dataset)
            self.save(assignment, state["images"][0]["id"], {template: [dataset_name[dataset.slug]]})
            self.finish(task, assignment)
        for dataset in (self.dataset, second_dataset):
            data = next(iter(self.export(dataset).values()))
            self.assertEqual(len(data["records"]), 1)
            self.assertEqual(data["records"][0]["answers"], [dataset_name[dataset.slug]])
            self.assertEqual(data["image"]["dataset_id"], dataset.pk)

    def test_invalid_pairs_do_not_publish_or_create_samples(self):
        self.template("PREFERENCE")
        other, = Image.objects.bulk_create([Image(file="images/not-in-dataset.png")])
        first, second = [image.pk for image in self.images[:2]]
        task = self.request("post", "annotation-task", {
            "dataset_id": self.dataset.pk, "name": "Rejected pair setup", "description": "Test setup",
            "annotator_count": 1, "image_count": 2, "sample_type": "PAIR",
        }, 201).data["id"]
        for pairs in ([[first, second], [second, first]], [[first, second], [first, other.pk]]):
            self.request("post", "task-target-image", {"task_id": task, "pairs": pairs}, 400)
        task = AnnotationTask.objects.get(pk=task)
        self.assertEqual(task.status, "PENDING")
        self.assertIsNone(task.template_snapshot)
        self.assertFalse(task.target_pairs.exists())

    def test_pair_source_cannot_be_removed_from_dataset(self):
        self.template("PREFERENCE")
        first, second = [image.pk for image in self.images[:2]]
        self.publish(pairs=[[first, second]])
        self.client.force_authenticate(user=self.admin)
        response = self.client.post("/api/image/image-remove-dataset/", {
            "image_id": first, "dataset_id": self.dataset.pk,
        }, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertTrue(self.dataset.images.filter(pk=first).exists())

    def test_timeout_retains_existing_answers(self):
        template = self.template("QA")
        task, assignment, state = self.publish()
        self.save(assignment, state["images"][0]["id"], {template: ["draft"]})
        alternate = User.objects.create_user("workflow-replacement")
        AnnotatorProfile.objects.create(user=alternate).datasets.add(self.dataset)
        self.request("post", "annotation-task-timeout", {"task_id": task})
        assignment.refresh_from_db()
        self.assertEqual(assignment.status, "TIMED_OUT")
        self.assertEqual(AnnotationRecord.objects.get(user_task=assignment).answers, ["draft"])
        self.assertTrue(UserTask.objects.filter(task_id=task, user=alternate, status="ONGOING").exists())

    def test_completed_task_readonly_view_and_batch_annotator_stats(self):
        template = self.template("QA", "Summary")
        task, assignment, state = self.publish()
        sample_id = state["images"][0]["id"]
        self.save(assignment, sample_id, {template: ["final note"]})
        self.request("post", "current-user-task", {"user_task_id": assignment.pk}, actor=self.worker)

        readonly_state = self.request("get", "current-user-task", {
            "user_task_id": assignment.pk,
        }, actor=self.worker).data
        self.assertTrue(readonly_state["readonly"])
        self.assertEqual(readonly_state["user_task"]["status"], "COMPLETED")

        readonly_records = self.request("get", "annotation-record", {
            "user_task_id": assignment.pk, "image_id": sample_id, "metadata": "1",
        }, actor=self.worker).data
        self.assertEqual(readonly_records["records"][str(template)], ["final note"])

        # Saving or resubmitting a completed task must still be rejected.
        self.save(assignment, sample_id, {template: ["edited"]}, expect=400)
        self.request("post", "current-user-task", {"user_task_id": assignment.pk}, expect=400, actor=self.worker)

        # Batch annotator profile endpoint returns accurate submitted sample counts in one call.
        batch = self.request("get", "annotator-profile", {"batch": "1"}).data
        row = next(item for item in batch["results"] if item["id"] == self.worker.pk)
        self.assertEqual(row["completed_user_tasks"], 1)
        self.assertEqual(row["submitted_samples"], 1)

        # Single task GET includes template snapshot preview for TaskConfig.
        task_detail = self.request("get", "annotation-task", {"task_id": task}).data
        self.assertEqual(task_detail["templates"][0]["question"], "Summary")

    def test_dataset_zip_csv_import_flexible_sampling_and_adjudication(self):
        from PIL import Image as PILImage
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.force_authenticate(user=self.admin)
        ds = DataSet.objects.create(name="Custom Upload DS", slug="custom-upload-ds")
        self.profile.datasets.add(ds)

        # Build a standard images/ + metadata.csv ZIP in memory
        img_buf = io.BytesIO()
        PILImage.new("RGB", (64, 48), color=(37, 83, 184)).save(img_buf, format="PNG")
        zip_buf = io.BytesIO()
        with ZipFile(zip_buf, "w") as zf:
            zf.writestr("images/sample_01.png", img_buf.getvalue())
            zf.writestr("metadata.csv", "file_name,scene,prompt\nsample_01.png,landscape,sunset over hills\n")

        # 1. Dry-run preview
        preview = self.client.post("/api/image/dataset-import/", {
            "dataset_id": ds.pk,
            "dry_run": "1",
            "archive": SimpleUploadedFile("ds.zip", zip_buf.getvalue(), content_type="application/zip"),
        }, format="multipart")
        self.assertEqual(preview.status_code, 200, preview.data)
        self.assertEqual(preview.data["total_images"], 1)
        self.assertEqual(preview.data["metadata_keys"], ["scene", "prompt"])

        # 2. Real import + dedup reuse into another dataset
        imported = self.client.post("/api/image/dataset-import/", {
            "dataset_id": ds.pk,
            "archive": SimpleUploadedFile("ds.zip", zip_buf.getvalue(), content_type="application/zip"),
        }, format="multipart")
        self.assertEqual(imported.status_code, 200, imported.data)
        self.assertEqual((imported.data["created_count"], imported.data["reused_count"], imported.data["failed_count"]), (1, 0, 0))
        img = ds.images.first()
        self.assertEqual(img.metadata, {"scene": "landscape", "prompt": "sunset over hills"})

        # Re-importing the same ZIP reuses the image instead of failing
        reimport = self.client.post("/api/image/dataset-import/", {
            "dataset_id": ds.pk,
            "archive": SimpleUploadedFile("ds.zip", zip_buf.getvalue(), content_type="application/zip"),
        }, format="multipart")
        self.assertEqual((reimport.data["created_count"], reimport.data["reused_count"]), (0, 1))

        # 3. Single-image task auto-assignment works even WITHOUT A/B/C categories!
        rating = self.template("RATING", "Aesthetics", dataset=ds, config={"min": "1", "max": "5", "step": "0.5"})
        task, assignment, state = self.publish(dataset=ds)
        sample_id = state["images"][0]["id"]
        self.assertEqual(state["images"][0]["metadata"]["scene"], "landscape")
        self.save(assignment, sample_id, {rating: ["4.5"]})
        self.request("post", "current-user-task", {"user_task_id": assignment.pk}, actor=self.worker)

        # 4. Admin final adjudication + export inclusion
        self.client.force_authenticate(user=self.admin)
        adj = self.client.post(f"/api/annotation/tasks/{task}/adjudication/", {
            "sample_id": sample_id,
            "decisions": {str(rating): ["4"]},
            "note": "Expert tie-breaker",
        }, format="json")
        self.assertEqual(adj.status_code, 200, adj.data)
        self.assertEqual(adj.data["decisions"], {str(rating): ["4"]})

        quality = self.client.get(f"/api/annotation/tasks/{task}/quality/").data
        self.assertIn(str(sample_id), quality["adjudications"])

        self.request("post", "annotation-task-review", {"task_id": task})
        exported = next(iter(self.export(ds).values()))
        self.assertEqual(exported["image"]["metadata"]["prompt"], "sunset over hills")
        self.assertEqual(exported["adjudication"]["decisions"], {str(rating): ["4"]})
        self.assertEqual(exported["adjudication"]["note"], "Expert tie-breaker")

    def test_extended_types_bbox_dual_rating_optional_and_task_level_templates(self):
        from .quality import describe_template

        # 1. Integer rating vs custom decimal rating + BBOX + multi-point + optional QA
        int_rating = self.template("RATING", "星级评分", config={
            "mode": "integer", "min": "1", "max": "5", "step": "1",
            "scale_labels": {"1": "很差", "5": "极佳"},
        })
        custom_rating = self.template("RATING", "精细美感分", config={
            "mode": "custom", "min": "0", "max": "10", "precision": 2,
        })
        bbox = self.template("BBOX", "框选主体与瑕疵", config={"labels": ["主体", "瑕疵"], "max_boxes": 5})
        multi_pt = self.template("POINT", "关键焦点", config={"labels": ["视觉中心"], "max_points": 3})
        opt_note = self.template("QA", "补充说明", config={"required": False, "max_length": 200})

        # Create task with explicit task-level templates (including an inline task-only template)
        created = self.request("post", "annotation-task", {
            "dataset_id": self.dataset.pk,
            "name": "全题型测试任务",
            "description": "验证 BBOX、整数/自由评分、多点与选填题",
            "annotator_count": 1,
            "image_count": 1,
            "sample_type": "IMAGE",
            "template_ids": [int_rating, custom_rating, bbox, multi_pt, opt_note],
            "custom_templates": [{
                "annotation_type": "SINGLE",
                "question": "临时质检档位",
                "options": ["通过", "复核"],
                "save_to_dataset": False,
            }],
        }, 201).data
        task_id = created["id"]
        self.assertEqual(len(created["templates"]), 6)
        inline_single = created["templates"][-1]["id"]

        self.request("post", "task-target-image", {"task_id": task_id})
        self.request("post", "user-task", {"task_id": task_id})
        assignment = UserTask.objects.get(task_id=task_id, user=self.worker)
        state = self.request("get", "current-user-task", {"user_task_id": assignment.pk}, actor=self.worker).data
        sample_id = state["images"][0]["id"]

        # Reject invalid decimal in integer rating and >2 decimals in custom rating
        self.save(assignment, sample_id, {int_rating: ["2.5"]}, expect=400)
        self.save(assignment, sample_id, {custom_rating: ["7.123"]}, expect=400)

        # Save valid answers WITHOUT filling optional QA -> sample should still be completed!
        self.save(assignment, sample_id, {
            int_rating: ["4"],
            custom_rating: ["8.37"],
            bbox: [{"x": 0.1, "y": 0.1, "w": 0.5, "h": 0.5, "label": "主体"}],
            multi_pt: [{"x": 0.3, "y": 0.4, "label": "视觉中心"}],
            opt_note: [],
            inline_single: ["通过"],
        })
        self.request("post", "current-user-task", {"user_task_id": assignment.pk}, actor=self.worker)

        # Verify BBOX IoU quality metric
        bbox_tpl = {"id": bbox, "question": "框选", "annotation_type": "BBOX", "config": {"labels": ["主体"], "max_boxes": 5}, "options": []}
        metric, _ = describe_template(bbox_tpl, [
            {"record_id": 1, "user_id": 1, "answers": [{"x": 0.0, "y": 0.0, "w": 0.5, "h": 0.5, "label": "主体"}], "coordinate_space": "", "round_number": 0},
            {"record_id": 2, "user_id": 2, "answers": [{"x": 0.0, "y": 0.0, "w": 0.5, "h": 0.5, "label": "主体"}], "coordinate_space": "", "round_number": 0},
        ], (100, 100))
        self.assertEqual(metric["metric"], "mean_box_iou")
        self.assertEqual(metric["agreement"], 1.0)


class TemplateSnapshotMigrationTests(TransactionTestCase):
    def test_existing_rows_and_answers_survive_upgrade(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(latest))
        previous = [("annotation", "0008_alter_annotationtemplate_annotation_type_and_more")]
        executor.migrate(previous)
        models = executor.loader.project_state(previous).apps

        user = models.get_model("auth", "User").objects.create(username="migration-worker")
        dataset = models.get_model("image", "DataSet").objects.create(name="Historical", slug="historical")
        image = models.get_model("image", "Image").objects.create(file="images/historical.png")
        Task = models.get_model("annotation", "AnnotationTask")
        draft = Task.objects.create(dataset_id=dataset.pk, name="Draft")
        published = Task.objects.create(dataset_id=dataset.pk, name="Published", status="REVIEWED")
        template = models.get_model("annotation", "AnnotationTemplate").objects.create(
            dataset_id=dataset.pk, annotation_type="SINGLE", question="Historical question", options=["A", "B"],
        )
        assignment = models.get_model("annotation", "UserTask").objects.create(
            task_id=published.pk, user_id=user.pk, status="COMPLETED",
        )
        record = models.get_model("annotation", "AnnotationRecord").objects.create(
            user_task_id=assignment.pk, image_id=image.pk, template_id=template.pk, answers=["A"],
        )

        MigrationExecutor(connection).migrate(latest)
        self.assertIsNone(AnnotationTask.objects.get(pk=draft.pk).template_snapshot)
        upgraded = AnnotationTask.objects.get(pk=published.pk)
        self.assertEqual(upgraded.sample_type, "IMAGE")
        self.assertEqual(upgraded.template_snapshot[0]["question"], "Historical question")
        saved = AnnotationRecord.objects.get(pk=record.pk)
        self.assertEqual((saved.image_id, saved.template_id, saved.answers), (image.pk, template.pk, ["A"]))
        self.assertIsNone(saved.pair_id)
