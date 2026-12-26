# MarkTool

<p align="center">
  <strong>面向图像数据与视觉任务的协同标注与质量管理平台</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white" alt="Django 5.2" />
  <img src="https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs&logoColor=white" alt="Vue 3.5" />
  <img src="https://img.shields.io/badge/Vuetify-3.8-1867C0?logo=vuetify&logoColor=white" alt="Vuetify 3.8" />
  <img src="https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white" alt="Vite 6" />
</p>

MarkTool 覆盖数据集导入与管理、多类型可视化标注、任务分发与进度追踪、多人一致性评估、多轮复检与最终裁决导出全流程，适用于图像质量评估、美学评分、成对偏好比较、目标定位及图文问答等标注场景。

## 界面预览

| 数据集与样本管理工作台 | 创建标注任务与题型快照配置 |
| :---: | :---: |
| ![数据集与样本管理工作台](docs/screenshots/dataset-workspace.png) | ![创建标注任务与题型快照配置](docs/screenshots/create-task.png) |
| **标注详情可视化检视器（按题汇总 / 按标注员对比）** | **任务质检、批次演化与终审裁决中心** |
| ![标注详情可视化检视器](docs/screenshots/annotation-inspector.png) | ![任务质检与终审中心](docs/screenshots/task-quality.png) |

> 点击任意截图可放大查看细节。

## 核心特性

### 1. 数据集与标准化导入导出
- **标准目录导入**：支持 `images/` 目录配合可选 `metadata.csv` 的 ZIP 压缩包上传，也支持多图直接批量上传；内置 `dry-run` 预检机制，上传前即可预览新增、复用与异常条目统计。
- **元数据保留**：自动解析 `metadata.csv` 中的自定义字段并结构化存入图片 `metadata`，便于后续任务筛选与结果关联。
- **结构化导出**：支持按数据集导出完整标注结果、汇总统计与最终裁决数据（JSON / CSV）。

### 2. 七类原子标注与灵活组合
支持按任务自由组合多道题项，创建任务时自动固化模板快照，确保历史任务数据语义稳定：
- **单选分类（`SINGLE`）** 与 **多选标签（`MULTI`）**
- **单维度评分（`RATING`）**：支持「离散整数档位」与「区间自定义步长/小数评分」双模式
- **多维度成对偏好（`PREFERENCE`）**：支持双图对照下的多维度偏好选择，可配置允许平局与跳过
- **坐标点标（`POINT`）**：支持单点/多点归一化坐标标注及点标签分类
- **边界框标注（`BBOX`）**：支持交互式拖拽画框、标签分类与归一化坐标记录
- **文本输入（`QA`）**：支持单行/多行文本说明与字数上限约束

### 3. 标注员工作台
- 清晰的任务列表与完成进度视图，支持快捷键驱动的高效逐题标注。
- 兼容单图与双图对照布局，内置图像缩放、边界框与坐标点叠加可视化交互。
- 支持查看历史已提交记录（只读回溯模式），避免误覆盖。

### 4. 质量评估、复检与裁决闭环
- **可视化样本审阅**：提供按题汇总与按标注员对比双视图，直观呈现双图投票比例条、评分分布以及边界框/坐标点叠加图。
- **自动一致性指标**：按题型自动计算一致率、选项分布、评分标准差以及边界框平均 IoU 等质量指标，辅助快速定位低一致样本。
- **多轮复检与最终裁决**：支持将低一致样本发起复检轮次，直观对比不同批次间的一致性演化，并允许管理员对争议样本录入最终裁决结果，纳入最终数据集导出。

### 5. 角色权限与成员管理
- 基于 JWT 的认证与自动刷新机制，区分管理员与普通标注员视角。
- 管理员侧采用「标注任务 / 数据集 / 成员管理」三栏主导航，在同一视图内完成账号管理与标注员产出统计。

## 技术栈

| 模块 | 技术选型 |
| --- | --- |
| 后端服务 | Python 3.10+, Django 5.2, Django REST Framework, SimpleJWT, Pillow |
| 数据存储 | SQLite（默认开箱即用） / PostgreSQL（通过环境变量切换） |
| 异步任务（可选） | Celery, Redis |
| 前端应用 | Vue 3, Vite 6, Vuetify 3, Pinia, Vue Router 4, Axios |

## 目录结构

```text
.
├── backend/                  # Django REST API 后端
│   ├── annotation/           # 标注模板、任务分发、记录提交、质检与裁决、导出
│   ├── image/                # 数据集管理、标准目录导入与图片元数据
│   ├── user/                 # JWT 认证、用户管理与标注员统计
│   ├── marktool/             # 项目配置与路由入口
│   ├── .env.example          # 环境变量配置示例
│   ├── manage.py
│   └── requirements.txt
├── frontend/                 # Vue 3 + Vuetify 3 前端
│   ├── src/
│   │   ├── components/       # 通用组件（导航、认证外壳、模板编辑器等）
│   │   ├── views/            # 业务页面（任务管理、数据集、成员、标注工作台、质检中心等）
│   │   ├── stores/           # Pinia 状态管理
│   │   ├── router/           # 路由与权限守卫
│   │   └── utils/            # 题型定义、坐标归一化与状态辅助工具
│   ├── vite.config.js
│   └── package.json
└── docs/
    └── screenshots/          # README 界面预览截图
```

## 快速开始

### 环境要求
- Python 3.10+
- Node.js 20+ 与 npm

### 1. 启动后端

默认配置下后端自动使用本地 SQLite，无需额外配置数据库即可运行：

```bash
cd backend

# 创建并激活虚拟环境
python -m venv venv
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# macOS / Linux:
# source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 初始化数据库并创建管理员账号
python manage.py migrate
python manage.py createsuperuser

# 启动开发服务（默认 http://127.0.0.1:8000）
python manage.py runserver 127.0.0.1:8000
```

如需连接 PostgreSQL 或启用 Celery + Redis，可参考 [backend/.env.example](backend/.env.example) 配置环境变量：
- `DJANGO_SECRET_KEY` / `DJANGO_DEBUG` / `DJANGO_ALLOWED_HOSTS`
- `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_HOST` / `POSTGRES_PORT`
- `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND`

### 2. 启动前端

```bash
cd frontend

# 安装依赖
npm install

# 启动开发服务器（默认 http://localhost:5173，自动代理 /api 与 /media 至 http://127.0.0.1:8000）
npm run dev
```

如需修改开发代理目标地址，可设置环境变量 `MARKTOOL_API_TARGET`；生产构建可通过 `VITE_API_BASE_URL` 指定后端地址：

```bash
npm run build
```

## 测试

```bash
# 后端单元测试
cd backend
python manage.py test annotation image user

# 前端生产构建验证
cd frontend
npm run build
```
