export default (client) => {
  return {
    authorize(workspaceId, redirectUri) {
      return client.get(`/sso/${workspaceId}/authorize/`, {
        params: { redirect_uri: redirectUri },
      })
    },
    callback({ code, state, redirect_uri }) {
      return client.post('/sso/callback/', { code, state, redirect_uri })
    },
  }
}
