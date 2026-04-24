const STORAGE_KEY = 'mirofish_demo_mode'

const defaultState = {
  enabled: false,
  caseId: '',
  caseTitle: '',
  projectId: '',
  entryPath: '',
  stages: {},
  demoNotice: ''
}

const normalizeContext = (context = {}) => ({
  enabled: Boolean(context.demo_mode ?? context.enabled),
  caseId: context.case_id || context.caseId || '',
  caseTitle: context.case_title || context.caseTitle || '',
  projectId: context.project_id || context.projectId || '',
  entryPath: context.entry_path || context.entryPath || '',
  stages: context.stages || {},
  demoNotice: context.demo_notice || context.demoNotice || ''
})

export const setDemoMode = (context) => {
  const state = normalizeContext(context)
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state))
  return state
}

export const getDemoMode = () => {
  const raw = localStorage.getItem(STORAGE_KEY)
  if (!raw) return { ...defaultState }

  try {
    return { ...defaultState, ...JSON.parse(raw) }
  } catch (error) {
    localStorage.removeItem(STORAGE_KEY)
    return { ...defaultState }
  }
}

export const clearDemoMode = () => {
  localStorage.removeItem(STORAGE_KEY)
}

export const isDemoProject = (projectId) => {
  const state = getDemoMode()
  return state.enabled && state.projectId === projectId
}
