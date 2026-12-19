export default (client) => {
  return {
    fetchAll(workspaceId, params = {}) {
      return client.get(`/workspaces/${workspaceId}/audit-logs/`, { params })
    },
  }
}
