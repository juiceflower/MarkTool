# MarkTool

<p align="center">
  <strong>面向图像美学评估与视觉任务的协同标注与三级质量管理平台</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white" alt="Django 5.2" />
  <img src="https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs&logoColor=white" alt="Vue 3.5" />
  <img src="https://img.shields.io/badge/Vuetify-3.8-1867C0?logo=vuetify&logoColor=white" alt="Vuetify 3.8" />
  <img src="https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white" alt="Vite 6" />
</p>

MarkTool 覆盖数据集标准化导入与管理、黄金校准题库、七类原子可视化标注、自动切包重叠派发、统一任务工作台以及 **L1 黄金题过滤 → L2 多人一致性量化 → L3 多模态 VLM 视觉分歧审计与终审裁决** 全流程，适用于图像质量评估、摄影美学评分、成对偏好比较、目标框定位及图文问答等协同标注场景。

## 界面预览

| 自动切包静态指派与实时分包预览矩阵 | 统一任务工作台 · L1/L2/L3 三级质检闭环 |
| :---: | :---: |
| ![自动切包与分包预览矩阵](docs/screenshots/task-dispatch-batching.png) | ![三级质检漏斗与AI诊断](docs/screenshots/three-level-quality.png) |
| **L3 单样本 AI 视觉分歧审阅与一键终审** | **数据集黄金校准题库（支持美学评分区间容差）** |
| ![L3单样本AI视觉审阅与终审](docs/screenshots/ai-visual-adjudication.png) | ![数据集黄金校准题库](docs/screenshots/gold-sample-bank.png) |
| **标注详情可视化检视器（按题汇总 / 按标注员对比）** | **创建标注任务与题型快照配置** |
| ![标注详情可视化检视器](docs/screenshots/annotation-inspector.png) | ![创建标注任务与题型快照配置](docs/screenshots/create-task.png) |

> 点击任意截图可放大查看细节。

## 核心特性

### 1. 数据集、标准导入与黄金校准题库
- **标准目录导入**：支持 `images/` 目录配合可选 `metadata.csv` 的 ZIP 压缩包上传，也支持多图直接批量上传；内置 `dry-run` 预检机制，上传前即可预览新增、复用与异常条目统计。
- **黄金校准题库（Gold / Honeypot）**：支持在数据集内标记极端优劣单图或成对样本为黄金基准题（支持美学评分容差区间 `[min, max]` 与选项标准匹配），也支持从已完成终审裁定的样本中一键沉淀为黄金题。
- **结构化导出**：支持按数据集导出完整标注结果、汇总统计与最终裁决真值（JSON / CSV）。

### 2. 自动切包静态指派与防偏机制
- **统一任务工作台（`/admin/tasks/:id`）**：将任务全生命周期整合进「① 分包与派发 / ② 进度与样本 / ③ 质检与 AI 终审」三栏工作台，告别多页面反复跳转。
- **重叠均衡切包（Overlap Batching）**：将「样本数 × 重叠度 `K`」按最小负载算法均匀切分给所选 `M` 位标注员（保证同人绝不重复拿到同一样本、单人负载极差 `≤ 1`），派发前提供实时分包预览矩阵。
- **独立随机打乱与无感黄金混排**：每位标注员看到的样本顺序独立随机打乱（消除美学评分的顺序锚定效应），并可按设定数量无感混入黄金校准题。

### 3. 七类原子标注与标注员工作台
支持按任务自由组合多道题项，创建任务时自动固化模板快照，确保历史任务数据语义稳定：
- **单选分类（`SINGLE`）** 与 **多选标签（`MULTI`）**
- **单维度评分（`RATING`）**：支持「离散整数档位」与「区间自定义步长/小数评分」双模式
- **多维度成对偏好（`PREFERENCE`）**：支持双图对照下的多维度偏好选择，可配置允许平局与跳过
- **坐标点标（`POINT`）** 与 **边界框标注（`BBOX`）**：归一化坐标存储、交互式拖拽与分类标签
- **文本输入（`QA`）**：支持单行/多行文本说明与字数上限约束

### 4. 三级质量控制漏斗（确定性脚本 + 多模态 AI 协同）
严格区分「确定性计算」与「视觉语义理解」边界，避免不必要的模型调用：
- **L1 人员质检（黄金题过滤）**：纯脚本自动计算每位标注员的黄金校准题通过率，对异常人员支持一键屏蔽/恢复（原始记录完整保留，重跑 L2 自动排除脏票）。
- **L2 样本质检（多人一致性引擎）**：按题型自动计算最高票占比、Jaccard 重合度、评分接近度与边界框平均 IoU，支持多轮追加复标与批次演化对比。
- **L3 多模态 VLM 视觉分歧审计**：仅对 L2 筛出的高分歧样本按需调用多模态视觉模型（支持任意 OpenAI 兼容协议如阿里云百炼 Qwen2.5-VL / Gemini，未配置 Key 时自动回退本地演示模式），客观拆解画面差异、归因分歧类型、生成可一键填入 `SampleAdjudication` 的终审建议与可带入复标轮次的《规范补充说明》，并持续统计 AI 终审采纳率与 Token 耗时。

## 技术栈

| 模块 | 技术选型 |
| --- | --- |
| 后端服务 | Python 3.10+, Django 5.2, Django REST Framework, SimpleJWT, Pillow |
| 数据存储 | SQLite（默认开箱即用） / PostgreSQL（通过环境变量切换） |
| 多模态 AI 接入 | OpenAI 兼容视觉大模型协议（原生支持 Qwen2.5-VL / Gemini 等，内置零成本演示兜底） |
| 异步任务（可选） | Celery, Redis |
| 前端应用 | Vue 3, Vite 6, Vuetify 3, Pinia, Vue Router 4, Axios |

## 目录结构

```text
.
├── backend/                  # Django REST API 后端
│   ├── annotation/           # 标注模板、自动切包与黄金题、L1/L2 质检、L3 VLM 视觉审计与导出
│   ├── image/                # 数据集管理、标准目录导入与图片元数据
│   ├── user/                 # JWT 认证、用户管理与标注员统计
│   ├── marktool/             # 项目配置与路由入口
│   ├── .env.example          # 环境变量配置示例（含数据库与多模态 AI 配置）
│   ├── manage.py
│   └── requirements.txt
├── frontend/                 # Vue 3 + Vuetify 3 前端
│   ├── src/
│   │   ├── components/       # 通用组件（导航、认证外壳、模板编辑器等）
│   │   ├── views/            # 业务页面（统一任务工作台、分包派发、黄金题库、三级质检中心等）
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

如需接入真实多模态视觉大模型（L3 视觉分歧审计）或切换 PostgreSQL，可参考 [backend/.env.example](backend/.env.example) 配置环境变量：
- 多模态 AI：`AI_PROVIDER=openai_compatible`、`AI_BASE_URL`、`AI_API_KEY`、`AI_VISION_MODEL`（不配置 `AI_API_KEY` 时自动以本地演示模式运行）
- PostgreSQL：`POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_HOST` / `POSTGRES_PORT`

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
# 后端单元测试（涵盖工作流、七类题型、自动切包、黄金题 L1/L2 过滤及 L3 视觉审计闭环）
cd backend
python manage.py test annotation image user

# 前端生产构建验证
cd frontend
npm run build
```
