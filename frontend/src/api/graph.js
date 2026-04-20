import service, { requestWithRetry } from './index'

/**
 * 生成本体（上传文档和模拟需求）
 * @param {Object} data - 包含files, simulation_requirement, project_name等
 * @returns {Promise}
 */
export function generateOntology(formData) {
  return requestWithRetry(() => 
    service({
      url: '/api/graph/ontology/generate',
      method: 'post',
      data: formData,
      headers: {
        'Content-Type': 'multipart/form-data'
      }
    })
  )
}

/**
 * 构建图谱
 * @param {Object} data - 包含project_id, graph_name等
 * @returns {Promise}
 */
export function buildGraph(data) {
  return requestWithRetry(() =>
    service({
      url: '/api/graph/build',
      method: 'post',
      data
    })
  )
}

/**
 * 查询任务状态
 * @param {String} taskId - 任务ID
 * @returns {Promise}
 */
export function getTaskStatus(taskId) {
  return service({
    url: `/api/graph/task/${taskId}`,
    method: 'get'
  })
}

/**
 * 获取图谱数据
 * @param {String} graphId - 图谱ID
 * @returns {Promise}
 */
export function getGraphData(graphId) {
  return service({
    url: `/api/graph/data/${graphId}`,
    method: 'get'
  })
}

/**
 * 获取项目信息
 * @param {String} projectId - 项目ID
 * @returns {Promise}
 */
export function getProject(projectId) {
  return service({
    url: `/api/graph/project/${projectId}`,
    method: 'get'
  })
}

/**
 * 与 GraphAgent 对话
 * @param {Object} data - { project_id, message }
 * @returns {Promise}
 */
export function chatWithGraphAgent(data) {
  return service({
    url: '/api/graph/agent/chat',
    method: 'post',
    data,
    timeout: 120000
  })
}

/**
 * 获取 GraphAgent 对话历史
 * @param {String} projectId
 * @returns {Promise}
 */
export function getGraphAgentHistory(projectId) {
  return service({
    url: '/api/graph/agent/history',
    method: 'get',
    params: { project_id: projectId }
  })
}

/**
 * 手动添加节点
 * @param {Object} data - { graph_id, name, entity_type, description }
 */
export function addGraphNode(data) {
  return service({ url: '/api/graph/node/add', method: 'post', data })
}

/**
 * 手动编辑节点
 * @param {String} nodeUuid
 * @param {Object} data - { graph_id, name, description }
 */
export function updateGraphNode(nodeUuid, data) {
  return service({ url: `/api/graph/node/${nodeUuid}`, method: 'put', data })
}

/**
 * 手动删除节点
 * @param {String} nodeUuid
 * @param {String} graphId
 */
export function deleteGraphNode(nodeUuid, graphId) {
  return service({ url: `/api/graph/node/${nodeUuid}`, method: 'delete', params: { graph_id: graphId } })
}

/**
 * 手动添加边
 * @param {Object} data - { graph_id, source_node_uuid, target_node_uuid, edge_type, description }
 */
export function addGraphEdge(data) {
  return service({ url: '/api/graph/edge/add', method: 'post', data })
}

/**
 * 手动删除边
 * @param {String} edgeUuid
 * @param {String} graphId
 */
export function deleteGraphEdge(edgeUuid, graphId) {
  return service({ url: `/api/graph/edge/${edgeUuid}`, method: 'delete', params: { graph_id: graphId } })
}
