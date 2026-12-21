export default (client) => {
  return {
    fetch(workspaceId) {
      return client.get(`/workspaces/${workspaceId}/branding/`)
    },
    update(workspaceId, values) {
      return client.patch(`/workspaces/${workspaceId}/branding/`, values)
    },
  }
}
