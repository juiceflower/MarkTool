# gallery/urls.py
from django.urls import path
from .views import SingleImageView, ImageCategoryView, ImageSourceView, DataSetView
from .views import ImageSetCategoryView, ImageSetSourceView, ImageListGetView, ImageAddDataSetView, ImageRemoveDataSetView
from .views import ImageInfoGetView, ImageCrawlInfoGetView, ImageEXIFGetView, ImagePreprocessInfoHWGetView
from .views import BulkUploadJobView, BulkUploadExportView, DatasetImportView
urlpatterns = [
    path("dataset-import/", DatasetImportView.as_view(), name="dataset_import"), # 标准数据集导入（ZIP images/+metadata.csv 或多图直传）
    path("single-image/", SingleImageView.as_view(), name="single_image"), # 单张图片上传、删除
    path("image-category/", ImageCategoryView.as_view(), name="image_category"), # 图片分类 新增、列表、删除
    path("image-source/", ImageSourceView.as_view(), name="image_source"), # 图片来源 新增、列表、删除
    path("image-dataset/", DataSetView.as_view(), name="image_dataset"), # 数据集 新增、列表、删除
    path("image-set-category/", ImageSetCategoryView.as_view(), name="image_set_category"), # 为图片设置分类
    path("image-set-source/", ImageSetSourceView.as_view(), name="image_set_source"), # 为图片设置来源
    path("image-add-dataset/", ImageAddDataSetView.as_view(), name="image-add-dataset"), #为图片添加数据集
    path("image-remove-dataset/", ImageRemoveDataSetView.as_view(), name="image=remove-dataset"), # 为图片移除数据集
    path("image-list-get/", ImageListGetView.as_view(), name="image_list_get" ), # 获取图片列表
    path("image-info-get/", ImageInfoGetView.as_view(), name="image_info_get"), #获取图片在image表中的信息
    path("image-crawlinfo-get/", ImageCrawlInfoGetView.as_view(), name="image_crawlinfo_get"), #获取图片在image_crawlinfo表中的信息
    path("image-exif-get/", ImageEXIFGetView.as_view(), name="image_exif_get"), #获取图片的exif信息
    path("image-preprocess-info-hw-get/", ImagePreprocessInfoHWGetView.as_view(), name="image_preprocess_info_hw_get"), #获取图片在image_preprocess_info_hw表中的信息
    
    path("image-bulk-upload/", BulkUploadJobView.as_view(), name="image_bulk_upload"), # 大规模图片上传
    path("image-bulk-export/", BulkUploadExportView.as_view(), name="image_bulk_export"), # 导出任务日志
]
