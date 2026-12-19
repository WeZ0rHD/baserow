export default (client) => {
  return {
    fetchAll(workspaceId) {
      return client.get(`/workspaces/${workspaceId}/roles/`)
    },
    create(workspaceId, values) {
      return client.post(`/workspaces/${workspaceId}/roles/`, values)
    },
    update(workspaceId, roleId, values) {
      return client.patch(`/workspaces/${workspaceId}/roles/${roleId}/`, values)
    },
    delete(workspaceId, roleId) {
      return client.delete(`/workspaces/${workspaceId}/roles/${roleId}/`)
    },
    assign(workspaceId, roleId, userId) {
      return client.post(`/workspaces/${workspaceId}/roles/${roleId}/assign/`, {
        user_id: userId,
      })
    },
  }
}
