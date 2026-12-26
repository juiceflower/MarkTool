import io
import json
from zipfile import ZipFile

from types import SimpleNamespace

from django.contrib.auth.models import User
from django.test import SimpleTestCase
from rest_framework.test import APITestCase

from image.models import DataSet, Image
from .models import (
    AnnotationRecord, AnnotationTask, AnnotatorProfile, ComparisonPair, QualityRun,
    TaskTargetImage, TaskTargetPair, UserTask,
)
from .quality import describe_template
from .workflow import prior_sample_assignees


class QualityMetricTests(SimpleTestCase):
    def metric(self, annotation_type, answers, config=None, spaces=None):
        template = {"id": 1, "question": "Question", "annotation_type": annotation_type,
                    "config": config or {}, "options": []}
        entries = [
            {"record_id": i, "user_id": i, "answers": answer,
             "coordinate_space": spaces[i - 1] if spaces else "", "round_number": 0}
            for i, answer in enumerate(answers, 1)
        ]
        return describe_template(template, entries, (100, 100))

    def test_all_six_template_types(self):
        cases = [
            ("SINGLE", [["A"], ["A"], ["B"]], {}, None, 0.6667),
            ("QA", [["  A   title "], ["a TITLE"]], {}, None, 1),
            ("MULTI", [["A", "B"], ["B", "C"]], {}, None, 0.3333),
            ("RATING", [[0], [5]], {"min": "0", "max": "10", "step": "1"}, None, 0.5),
            ("POINT", [["0", "0"], ["50", "50"]], {}, ["IMAGE", "IMAGE"], 0.5),
            ("PREFERENCE", [["TIE"], ["FIRST"], ["SKIP"]], {}, None, 0.5),
        ]
        for kind, answers, config, spaces, agreement in cases:
            with self.subTest(kind=kind):
                summary, records = self.metric(kind, answers, config, spaces)
                self.assertEqual(summary["agreement"], agreement)
                self.assertAlmostEqual(summary["uncertainty"], 1 - agreement)
                self.assertIsNotNone(records[0]["agreement"])

    def test_skip_legacy_coordinates_and_invalid_are_not_votes(self):
        preference, records = self.metric("PREFERENCE", [["TIE"], ["SKIP"], ["LEFT"], []])
        self.assertEqual(preference["votes"], 1)
        self.assertIsNone(preference["agreement"])
        self.assertEqual([record["status"] for record in records], ["VALID", "SKIPPED", "INVALID", "MISSING"])
        point, records = self.metric("POINT", [["8", "8"], ["200", "8"]], spaces=["", "IMAGE"])
        self.assertEqual(point["votes"], 0)
        self.assertEqual([record["status"] for record in records], ["UNSCORED", "INVALID"])


class ReannotationWorkflowTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("quality-admin", is_staff=True)
        cls.dataset = DataSet.objects.create(name="Quality test", slug="quality-test")
        cls.original = cls.annotator("original")
        cls.first_new = cls.annotator("first-new")
        cls.second_new = cls.annotator("second-new")
        cls.images = Image.objects.bulk_create([
            Image(file=f"images/quality-{i}.png", width=100, height=100)
            for i in range(1, 4)
        ])
        cls.dataset.images.add(*cls.images)

    @classmethod
    def annotator(cls, username):
        user = User.objects.create_user(username)
        AnnotatorProfile.objects.create(user=user).datasets.add(cls.dataset)
        return user

    def api(self, method, path, data=None, expected=200, actor=None):
        self.client.force_authenticate(user=actor or self.staff)
        response = getattr(self.client, method)(f"/api/annotation/{path}/", data or {}, format="json")
        self.assertEqual(response.status_code, expected, getattr(response, "data", None))
        return response.data

    def make_root(self, paired=False, kind=None):
        kind = kind or ("PREFERENCE" if paired else "SINGLE")
        options = ["A", "B"] if kind == "SINGLE" else []
        template = self.api("post", "annotation-template", {
            "dataset_id": self.dataset.pk, "annotation_type": kind, "question": "Original question", "options": options,
        })
        root = AnnotationTask.objects.create(
            dataset=self.dataset, name="Root", description="Quality test", sample_type="PAIR" if paired else "IMAGE",
            status="COMPLETED", image_count=2, annotator_count=1, template_snapshot=[template],
        )
        if paired:
            pairs = [
                ComparisonPair.objects.create(dataset=self.dataset, first_image=self.images[0], second_image=image)
                for image in self.images[1:]
            ]
            links = [TaskTargetPair(task=root, pair=pair) for pair in pairs]
            TaskTargetPair.objects.bulk_create(links)
            samples = [pair.pk for pair in pairs]
        else:
            TaskTargetImage.objects.bulk_create([TaskTargetImage(task=root, image=image) for image in self.images[:2]])
            samples = [image.pk for image in self.images[:2]]
        assignment = UserTask.objects.create(task=root, user=self.original, status="COMPLETED")
        return SimpleNamespace(task=root, template=template, samples=samples, assignment=assignment)

    def run_quality(self, root, votes=2, **kwargs):
        data = self.api("post", f"tasks/{root.task.pk}/quality", {"min_votes": votes, **kwargs}, expected=201)
        return self.api("get", f"tasks/{root.task.pk}/quality", {"run_id": data["id"]})

    def confirm(self, root, run, sample, expected=201, **kwargs):
        return self.api("post", f"tasks/{root.task.pk}/reannotation", {
            "run_id": run["selected_run_id"], "sample_id": sample, **kwargs,
        }, expected=expected)

    def save(self, assignment, sample, template_id, answer, paired=False, expected=200, **kwargs):
        return self.api("post", "annotation-record", {
            "user_task_id": assignment.pk, "pair_id" if paired else "image_id": sample,
            "records": {str(template_id): answer}, **kwargs,
        }, actor=assignment.user, expected=expected)

    def test_pair_rounds_merge_and_preserve_originals(self):
        root = self.make_root(paired=True)
        sample, other = root.samples
        template_id = root.template["id"]
        original = AnnotationRecord.objects.create(
            user_task=root.assignment, pair_id=sample, template_id=template_id, answers=["FIRST"],
        )
        AnnotationRecord.objects.create(
            user_task=root.assignment, pair_id=other, template_id=template_id, answers=["SKIP"],
        )
        self.api("put", "annotation-template", {"template_id": template_id, "question": "Changed question"})
        run = self.run_quality(root)
        before = {row["sample_id"]: row for row in run["result"]["samples"]}
        self.assertEqual(before[sample]["suggestion"]["reasons"], ["INSUFFICIENT_VOTES"])
        self.assertEqual(before[other]["votes"], 0)
        self.assertEqual(before[other]["templates"][0]["counts"], {"SKIPPED": 1})

        first = self.confirm(root, run, sample)
        self.assertEqual(self.confirm(root, run, sample, expected=200)["id"], first["id"])
        child = AnnotationTask.objects.get(pk=first["id"])
        self.assertEqual(child.template_snapshot, root.task.template_snapshot)
        self.assertEqual(child.status, "ONGOING")
        self.assertEqual(list(child.target_pairs.values_list("pair_id", flat=True)), [sample])
        new_assignment = child.user_tasks.get()
        self.assertNotEqual(new_assignment.user, self.original)
        during = self.run_quality(root)
        pending = during["result"]["samples"][0]["suggestion"]
        self.assertEqual(pending["blocked"], "ROUND_IN_PROGRESS")
        self.confirm(root, during, sample, expected=400)

        self.save(new_assignment, sample, template_id, ["SECOND"], paired=True)
        self.api("post", "current-user-task", {"user_task_id": new_assignment.pk}, actor=new_assignment.user)
        self.confirm(root, during, other, expected=400, annotator_count=3)
        disagree = self.run_quality(root)
        self.assertEqual(disagree["result"]["samples"][0]["suggestion"]["reasons"], ["LOW_AGREEMENT"])
        self.assertEqual(disagree["result"]["samples"][0]["agreement"], 0.5)
        self.confirm(root, during, other, expected=409)
        second = self.confirm(root, disagree, sample)
        next_assignment = UserTask.objects.get(task_id=second["id"])
        self.assertNotIn(next_assignment.user, (self.original, new_assignment.user))
        self.save(next_assignment, sample, template_id, ["FIRST"], paired=True)
        self.api("post", "current-user-task", {"user_task_id": next_assignment.pk}, actor=next_assignment.user)

        final = self.run_quality(root)
        result = final["result"]["samples"][0]
        self.assertEqual(result["votes"], 3)
        self.assertEqual(result["agreement"], 0.6667)
        self.assertIsNone(result["suggestion"])
        self.assertEqual(result["templates"][0]["question"], "Original question")
        self.assertEqual([row["round_number"] for row in result["rounds"]], [0, 1, 2])
        self.assertEqual({row["round_number"] for row in final["result"]["records"]}, {0, 1, 2})
        original.refresh_from_db()
        self.assertEqual(original.answers, ["FIRST"])
        self.assertEqual(QualityRun.objects.get(pk=run["selected_run_id"]).result["samples"][0]["votes"], 1)
        self.assertEqual(prior_sample_assignees(child, sample), {self.original.pk, self.first_new.pk, self.second_new.pk})
        for task_id in (root.task.pk, first["id"], second["id"]):
            self.api("post", "annotation-task-review", {"task_id": task_id})
        self.client.force_authenticate(user=self.staff)
        link = self.client.get("/api/annotation/dataset-images-annotation-export/", {"dataset_id": self.dataset.pk})
        self.assertEqual(link.status_code, 200)
        with ZipFile(io.BytesIO(link.content)) as archive:
            records = json.loads(archive.read(f"pairs/{sample}.json"))["records"]
        self.assertEqual([record["round_number"] for record in records], [0, 1, 2])
        self.assertEqual([record["parent_task_id"] for record in records], [None, root.task.pk, root.task.pk])

    def test_insufficient_people_does_not_create_child_and_retry_can_use_fewer(self):
        root = self.make_root()
        sample = root.samples[0]
        run = self.run_quality(root, votes=3)
        AnnotatorProfile.objects.filter(user=self.second_new).update(has_task=True)
        self.confirm(root, run, sample, expected=400)
        self.assertFalse(root.task.reannotation_rounds.exists())
        result = self.confirm(root, run, sample, annotator_count=1)
        task = AnnotationTask.objects.get(pk=result["id"])
        self.assertEqual(task.round_number, 1)
        self.assertEqual(task.target_images.get().image_id, sample)
        self.assertEqual(task.user_tasks.get().user, self.first_new)

    def test_timeout_on_child_excludes_original_and_prior_assignees(self):
        root = self.make_root()
        sample = root.samples[0]
        AnnotationRecord.objects.create(
            user_task=root.assignment, template_id=root.template["id"], image_id=sample, answers=["A"],
        )
        run = self.run_quality(root)
        child = self.confirm(root, run, sample)
        timed_out = UserTask.objects.get(task_id=child["id"])
        self.save(timed_out, sample, root.template["id"], ["B"])
        self.api("post", "annotation-task-timeout", {"task_id": child["id"]})
        replacement = UserTask.objects.get(task_id=child["id"], status="ONGOING")
        self.assertNotIn(replacement.user, (self.original, timed_out.user))
        self.assertEqual(UserTask.objects.get(pk=timed_out.pk).status, "TIMED_OUT")
        self.assertEqual(AnnotationRecord.objects.get(user_task=timed_out).answers, ["B"])

    def test_sample_change_invalidates_suggestion_and_tools_are_staff_only(self):
        root = self.make_root(paired=True)
        sample = root.samples[0]
        run = self.run_quality(root)
        self.api("get", f"tasks/{root.task.pk}/quality", expected=403, actor=self.original)
        self.api("post", f"tasks/{root.task.pk}/reannotation", expected=403, actor=self.original)
        root.task.target_pairs.filter(pair_id=sample).update(rejected=True)
        self.confirm(root, run, sample, expected=409)
        self.assertFalse(root.task.reannotation_rounds.exists())

    def test_new_point_bounds_and_metadata_are_validated(self):
        root = self.make_root(kind="POINT")
        root.task.status = "ONGOING"
        root.task.save(update_fields=["status"])
        root.assignment.status = "ONGOING"
        root.assignment.save(update_fields=["status"])
        sample = root.samples[0]
        template_id = root.template["id"]
        metadata = {"point_spaces": {str(template_id): "IMAGE"}}
        self.save(root.assignment, sample, template_id, ["100", "10"], expected=400, **metadata)
        self.assertFalse(AnnotationRecord.objects.filter(user_task=root.assignment).exists())
        self.save(root.assignment, sample, template_id, ["25", "50"], **metadata)
        result = self.api("get", "annotation-record", {
            "user_task_id": root.assignment.pk, "image_id": sample, "metadata": 1,
        }, actor=self.original)
        self.assertEqual(result, {"records": {str(template_id): ["25", "50"]}, **metadata})
