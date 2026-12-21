export default (client) => {
  return {
    fetch(workspaceId) {
      return client.get(`/workspaces/${workspaceId}/sso/`)
    },
    update(workspaceId, values) {
      return client.patch(`/workspaces/${workspaceId}/sso/`, values)
    },
  }
}
