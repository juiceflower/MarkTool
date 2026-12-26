from django.urls import path
from .views import AnnotatorProfileView, AnnotatorProfileSelfView, AnnotationTaskView
from .views import TaskTargetImageView, UserTaskView, UserTaskSelfView, AnnotationTemplateView
from .views import CurrentUserTaskView, AnnotationRecordView, AnnotationTaskReviewView
from .views import AnnotationTaskAutoReview, TaskTimeoutReassignView
from .views import DatasetImagesExportZipView, DatasetImagesMetaExportView, DatasetAnnotationsExportView
from .quality_views import AIQualityAuditView, ConfirmReannotationView, SampleAdjudicationView, TaskQualityView
from .dispatch_views import (
    GoldSampleView,
    PromoteAdjudicationToGoldView,
    TaskDispatchView,
    ToggleAnnotatorExcludeView,
)

urlpatterns = [
    path("tasks/<int:task_id>/dispatch/", TaskDispatchView.as_view()),
    path("tasks/<int:task_id>/quality/", TaskQualityView.as_view()),
    path("tasks/<int:task_id>/ai-audit/", AIQualityAuditView.as_view()),
    path("tasks/<int:task_id>/annotators/<int:user_task_id>/exclude/", ToggleAnnotatorExcludeView.as_view()),
    path("tasks/<int:task_id>/reannotation/", ConfirmReannotationView.as_view()),
    path("tasks/<int:task_id>/adjudication/", SampleAdjudicationView.as_view()),
    path("tasks/<int:task_id>/adjudication/to-gold/", PromoteAdjudicationToGoldView.as_view()),
    path("gold-samples/", GoldSampleView.as_view()),
    path("gold-samples/<int:gold_id>/", GoldSampleView.as_view(http_method_names=["delete"])),
    path('annotator-profile/', AnnotatorProfileView.as_view(), name='anntator_profile'), # 标注者信息
    path('annotator-profile-get/', AnnotatorProfileSelfView.as_view(), name="annotator_profile_get"), # 用户获取自己的标注信息
    path('annotation-task/', AnnotationTaskView.as_view(), name="annotation_task"), # 标注任务
    path('task-target-image/', TaskTargetImageView.as_view(), name="task_target_image"), # 任务对应的图片
    path('user-task/', UserTaskView.as_view(), name="user_task"), # 分配任务给用户
    path('user-task-self/', UserTaskSelfView.as_view(), name="user_task_self"), # 用户获取自己的任务
    path('annotation-template/', AnnotationTemplateView.as_view(), name="annotation_template"), # 标注模板功能
    path('annotation-template/<int:template_id>/', AnnotationTemplateView.as_view(http_method_names=['delete'])),
    path('current-user-task/', CurrentUserTaskView.as_view(), name="current_user_task"), # 用户当前任务
    path('annotation-record/', AnnotationRecordView.as_view(), name="annotation_record"), # 标注信息
    path('annotation-task-review/', AnnotationTaskReviewView.as_view(), name="annotation_task_review"), # 标注审核
    path('annotation-task-autoreview/', AnnotationTaskAutoReview.as_view(), name="annotation_task_autoreview"), # 自动审核
    path('annotation-task-timeout/', TaskTimeoutReassignView.as_view(), name="annotation_task_timeout"), # 超时任务处理
    path('dataset-images-export/', DatasetImagesExportZipView.as_view(), name="dataset_images_export"), # 导出图片
    path('dataset-images-meta-export/', DatasetImagesMetaExportView.as_view(), name="dataset_images_meta_export"), # 导出图片预处理信息
    path('dataset-images-annotation-export/', DatasetAnnotationsExportView.as_view(), name="dataset_images_annotation_export"), # 导出标注信息
]