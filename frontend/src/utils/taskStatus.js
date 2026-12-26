/**
 * 任务状态管理工具
 * 提供统一的状态显示、颜色和操作文本管理
 */

// 任务状态常量
export const TASK_STATUS = {
  PENDING: 'PENDING',      // 未分配
  READY: 'READY',          // 已准备
  ONGOING: 'ONGOING',      // 进行中
  COMPLETED: 'COMPLETED',  // 已完成
  REVIEWED: 'REVIEWED',    // 已审核
  TIMED_OUT: 'TIMED_OUT'
}

/**
 * 获取状态的中文显示文本
 * @param {string} status - 状态值
 * @returns {string} 中文显示文本
 */
export const getStatusText = (status) => {
  switch (status) {
    case TASK_STATUS.PENDING:
      return '未分配（PENDING）'
    case TASK_STATUS.READY:
      return '已准备（READY）'
    case TASK_STATUS.ONGOING:
      return '进行中（ONGOING）'
    case TASK_STATUS.COMPLETED:
      return '已完成（COMPLETED）'
    case TASK_STATUS.REVIEWED:
      return '已审核（REVIEWED）'
    case TASK_STATUS.TIMED_OUT:
      return '已超时'
    default:
      return '未知状态'
  }
}

/**
 * 获取状态对应的颜色
 * @param {string} status - 状态值
 * @returns {string} Vuetify 颜色名称
 */
export const getStatusColor = (status) => {
  switch (status) {
    case TASK_STATUS.PENDING:
      return 'orange'
    case TASK_STATUS.READY:
      return 'blue'
    case TASK_STATUS.ONGOING:
      return 'primary'
    case TASK_STATUS.COMPLETED:
      return 'green'
    case TASK_STATUS.REVIEWED:
      return 'purple'
    default:
      return 'grey'
  }
}

/**
 * 获取状态对应的操作文本
 * @param {string} status - 状态值
 * @returns {string} 操作按钮文本
 */
export const getActionText = (status) => {
  switch (status) {
    case TASK_STATUS.PENDING:
      return '待分配'
    case TASK_STATUS.READY:
      return '开始标注'
    case TASK_STATUS.ONGOING:
      return '继续标注'
    case TASK_STATUS.COMPLETED:
      return '已完成'
    case TASK_STATUS.REVIEWED:
      return '已审核'
    case TASK_STATUS.TIMED_OUT:
      return '已超时'
    default:
      return '未知状态'
  }
}

/**
 * 检查状态是否可以进行标注操作
 * @param {string} status - 状态值
 * @returns {boolean} 是否可以标注
 */
export const canStartLabeling = (status) => {
  return status === TASK_STATUS.READY || status === TASK_STATUS.ONGOING
}

/**
 * 检查状态是否可以提交任务
 * @param {string} status - 状态值
 * @param {number} progress - 完成进度百分比
 * @returns {boolean} 是否可以提交
 */
export const canSubmitTask = (status, progress = 0) => {
  return status === TASK_STATUS.ONGOING && progress === 100
}

/**
 * 获取状态的简短描述（不带英文）
 * @param {string} status - 状态值
 * @returns {string} 简短中文描述
 */
export const getStatusShortText = (status) => {
  switch (status) {
    case TASK_STATUS.PENDING:
      return '未分配'
    case TASK_STATUS.READY:
      return '已准备'
    case TASK_STATUS.ONGOING:
      return '进行中'
    case TASK_STATUS.COMPLETED:
      return '已完成'
    case TASK_STATUS.REVIEWED:
      return '已审核'
    case TASK_STATUS.TIMED_OUT:
      return '已超时'
    default:
      return '未知'
  }
}

/**
 * 获取所有状态的列表（用于下拉选择等）
 * @returns {Array} 状态列表
 */
export const getAllStatusOptions = () => {
  return [
    { value: TASK_STATUS.PENDING, text: getStatusText(TASK_STATUS.PENDING), color: getStatusColor(TASK_STATUS.PENDING) },
    { value: TASK_STATUS.READY, text: getStatusText(TASK_STATUS.READY), color: getStatusColor(TASK_STATUS.READY) },
    { value: TASK_STATUS.ONGOING, text: getStatusText(TASK_STATUS.ONGOING), color: getStatusColor(TASK_STATUS.ONGOING) },
    { value: TASK_STATUS.COMPLETED, text: getStatusText(TASK_STATUS.COMPLETED), color: getStatusColor(TASK_STATUS.COMPLETED) },
    { value: TASK_STATUS.REVIEWED, text: getStatusText(TASK_STATUS.REVIEWED), color: getStatusColor(TASK_STATUS.REVIEWED) }
  ]
}