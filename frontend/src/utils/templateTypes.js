export const TEMPLATE_TYPES = [
  {
    value: 'RATING',
    label: '数值评分',
    shortLabel: '评分',
    icon: 'mdi-star-half-full',
    color: 'primary',
    description: '支持整数档位（类似星级/分类）或区间内自定义小数分数',
    allowOnPair: true,
    allowOnImage: true,
  },
  {
    value: 'PREFERENCE',
    label: '成对偏好',
    shortLabel: '偏好',
    icon: 'mdi-compare-horizontal',
    color: 'indigo',
    description: '比较左右两张图，配多道偏好题即可组成多维度偏好对比',
    allowOnPair: true,
    allowOnImage: false,
  },
  {
    value: 'SINGLE',
    label: '单选分类',
    shortLabel: '单选',
    icon: 'mdi-radiobox-marked',
    color: 'teal',
    description: '从预设类别中单选一项（如场景、质量等级、是/否）',
    allowOnPair: true,
    allowOnImage: true,
  },
  {
    value: 'MULTI',
    label: '多选标签',
    shortLabel: '多选',
    icon: 'mdi-checkbox-multiple-marked-outline',
    color: 'cyan',
    description: '从预设标签中勾选多项（如画面瑕疵、风格标签）',
    allowOnPair: true,
    allowOnImage: true,
  },
  {
    value: 'BBOX',
    label: '矩形画框',
    shortLabel: '画框',
    icon: 'mdi-vector-rectangle',
    color: 'deep-orange',
    description: '在单图上拖拽绘制一个或多个带类别标签的矩形框',
    allowOnPair: false,
    allowOnImage: true,
  },
  {
    value: 'POINT',
    label: '坐标点标记',
    shortLabel: '坐标点',
    icon: 'mdi-crosshairs-gps',
    color: 'purple',
    description: '在单图上点击标记单点或多个带标签的关键位置点',
    allowOnPair: false,
    allowOnImage: true,
  },
  {
    value: 'QA',
    label: '文本输入',
    shortLabel: '文本',
    icon: 'mdi-text-box-outline',
    color: 'blue-grey',
    description: '输入短评、图像描述、偏好理由或纠错说明（可设选填）',
    allowOnPair: true,
    allowOnImage: true,
  },
]

export const TEMPLATE_TYPE_MAP = Object.fromEntries(TEMPLATE_TYPES.map(t => [t.value, t]))

export function getTypeLabel(type) {
  return TEMPLATE_TYPE_MAP[type]?.label || type
}

export function getTypeShortLabel(type) {
  return TEMPLATE_TYPE_MAP[type]?.shortLabel || type
}

export function getTypeColor(type) {
  return TEMPLATE_TYPE_MAP[type]?.color || 'primary'
}

export function getTypeIcon(type) {
  return TEMPLATE_TYPE_MAP[type]?.icon || 'mdi-help-circle-outline'
}

export function formatTemplateSummary(tpl) {
  const cfg = tpl.config || {}
  if (tpl.annotation_type === 'RATING') {
    if (cfg.mode === 'custom') {
      const prec = cfg.precision ?? 2
      return `自定义分数 ${cfg.min}–${cfg.max}（最多 ${prec} 位小数${cfg.step ? ` · 步长 ${cfg.step}` : ''}）`
    }
    if (cfg.mode === 'integer') {
      return `整数档位 ${cfg.min}–${cfg.max}（步长 ${cfg.step ?? 1}）`
    }
    return `范围 ${cfg.min}–${cfg.max}（步长 ${cfg.step ?? 1}）`
  }
  if (tpl.annotation_type === 'PREFERENCE') {
    const opts = ['左图', '右图']
    if (cfg.allow_tie !== false) opts.push('平局')
    if (cfg.allow_skip !== false) opts.push('跳过')
    return `选项：${opts.join(' / ')}`
  }
  if (tpl.annotation_type === 'BBOX') {
    const labels = cfg.labels?.length ? `类别：${cfg.labels.join('、')}` : '无固定类别'
    return `${labels} · 最多 ${cfg.max_boxes ?? 10} 框`
  }
  if (tpl.annotation_type === 'POINT') {
    const labels = cfg.labels?.length ? `类别：${cfg.labels.join('、')} · ` : ''
    const maxPts = cfg.max_points ?? 1
    return `${labels}${maxPts > 1 ? `最多 ${maxPts} 点` : '单点定位'}`
  }
  if (tpl.annotation_type === 'QA') {
    return `${cfg.multiline === false ? '单行文本' : '多行文本'}${cfg.max_length ? ` · 限 ${cfg.max_length} 字` : ''}`
  }
  if (['SINGLE', 'MULTI'].includes(tpl.annotation_type)) {
    return (tpl.options || []).join(' / ')
  }
  return ''
}

export const TEMPLATE_PRESETS = [
  {
    key: 'aesthetic_integer',
    title: '图像美学 · 3 维整数档位评分',
    description: '整体美感 / 构图 / 色彩（1–5 整数档位，含档位说明）+ 选填短评',
    templates: [
      {
        annotation_type: 'RATING',
        question: '整体美感',
        config: {
          mode: 'integer',
          min: '1',
          max: '5',
          step: '1',
          scale_labels: { '1': '很差', '2': '较差', '3': '一般', '4': '较好', '5': '极佳' },
          instructions: '从整体视觉观感给出 1–5 整数档位评价',
        },
      },
      {
        annotation_type: 'RATING',
        question: '构图与主体突出度',
        config: { mode: 'integer', min: '1', max: '5', step: '1' },
      },
      {
        annotation_type: 'RATING',
        question: '色彩与光影表现',
        config: { mode: 'integer', min: '1', max: '5', step: '1' },
      },
      {
        annotation_type: 'QA',
        question: '简短评价（选填）',
        config: { required: false, multiline: false, max_length: 200, placeholder: '可选：补充亮点或问题' },
      },
    ],
  },
  {
    key: 'pair_multidim',
    title: '成对对比 · 多维度偏好评估',
    description: '整体美感 + 构图 + 色彩 3 维成对偏好 + 选填理由',
    templates: [
      { annotation_type: 'PREFERENCE', question: '整体美感：哪张图更好看？', config: {} },
      { annotation_type: 'PREFERENCE', question: '构图平衡：哪张图构图更佳？', config: {} },
      { annotation_type: 'PREFERENCE', question: '色彩光影：哪张图色调更舒服？', config: {} },
      {
        annotation_type: 'QA',
        question: '偏好原因说明（选填）',
        config: { required: false, multiline: true, max_length: 300, placeholder: '说明左右图的核心差异' },
      },
    ],
  },
  {
    key: 'bbox_classify',
    title: '视觉检测 · 画框 + 坐标点 + 分类',
    description: '主体/瑕疵矩形画框 + 视觉焦点标记 + 清晰度单选 + 瑕疵多选',
    templates: [
      {
        annotation_type: 'BBOX',
        question: '框选画面主体或局部瑕疵',
        config: { labels: ['主体', '瑕疵', '文字水印'], max_boxes: 10 },
      },
      {
        annotation_type: 'POINT',
        question: '标记第一视觉焦点',
        config: { labels: ['视觉焦点'], max_points: 3 },
      },
      {
        annotation_type: 'SINGLE',
        question: '画面清晰度等级',
        options: ['清晰', '轻微模糊', '严重模糊'],
        config: {},
      },
      {
        annotation_type: 'MULTI',
        question: '存在的画面缺陷（选填）',
        options: ['过曝', '欠曝', '偏色', '噪点多', '构图歪斜'],
        config: { required: false },
      },
    ],
  },
]
