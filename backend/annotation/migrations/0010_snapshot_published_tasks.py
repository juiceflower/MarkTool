from django.db import migrations


def snapshot_published_tasks(apps, schema_editor):
    database = schema_editor.connection.alias
    Task = apps.get_model("annotation", "AnnotationTask")
    Template = apps.get_model("annotation", "AnnotationTemplate")
    snapshots = {}
    pending_updates = []
    tasks = Task.objects.using(database).exclude(status="PENDING").only("id", "dataset_id")
    for task in tasks.iterator():
        if task.dataset_id not in snapshots:
            snapshots[task.dataset_id] = list(Template.objects.using(database).filter(
                dataset_id=task.dataset_id
            ).order_by("id").values("id", "dataset_id", "annotation_type", "question", "options", "config"))
        task.template_snapshot = snapshots[task.dataset_id]
        pending_updates.append(task)
        if len(pending_updates) == 500:
            Task.objects.using(database).bulk_update(pending_updates, ["template_snapshot"])
            pending_updates.clear()
    Task.objects.using(database).bulk_update(pending_updates, ["template_snapshot"])


class Migration(migrations.Migration):
    dependencies = [("annotation", "0009_tasktargetpair_annotationtask_sample_type_and_more")]
    operations = [migrations.RunPython(snapshot_published_tasks, migrations.RunPython.noop)]
