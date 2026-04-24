import service from './index'

export const DEFAULT_DEMO_CASE_ID = 'agent_company_evolution'

export const getDemoCases = () => {
  return service.get('/api/demo/cases')
}

export const getDemoCase = (caseId = DEFAULT_DEMO_CASE_ID) => {
  return service.get(`/api/demo/cases/${caseId}`)
}

export const startDemoCase = (caseId = DEFAULT_DEMO_CASE_ID) => {
  return service.post(`/api/demo/cases/${caseId}/start`)
}

export const getDemoStage = (caseId, stageName) => {
  return service.get(`/api/demo/cases/${caseId}/stage/${stageName}`)
}
