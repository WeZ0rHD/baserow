export default (client) => {
  return {
    fetchAll(workspaceId) {
      return client.get('/assistant/chat/', {
        params: { workspace_id: workspaceId },
      })
    },
    create(workspaceId, title = '') {
      return client.post('/assistant/chat/', {
        workspace_id: workspaceId,
        title,
      })
    },
    fetchMessages(chatUuid) {
      return client.get(`/assistant/chat/${chatUuid}/messages/`)
    },
    sendMessage(chatUuid, message) {
      return client.post(`/assistant/chat/${chatUuid}/messages/`, { message })
    },
    delete(chatUuid) {
      return client.delete(`/assistant/chat/${chatUuid}/messages/`)
    },
  }
}
