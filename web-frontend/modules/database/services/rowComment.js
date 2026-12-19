export default (client) => {
  const baseUrl = (tableId, rowId) =>
    `/database/rows/table/${tableId}/${rowId}/comments/`

  return {
    fetchAll(tableId, rowId) {
      return client.get(baseUrl(tableId, rowId))
    },
    create(tableId, rowId, message, mentionedUserIds = []) {
      return client.post(baseUrl(tableId, rowId), {
        message,
        mentioned_user_ids: mentionedUserIds,
      })
    },
    update(tableId, rowId, commentId, message) {
      return client.patch(`${baseUrl(tableId, rowId)}${commentId}/`, {
        message,
      })
    },
    delete(tableId, rowId, commentId) {
      return client.delete(`${baseUrl(tableId, rowId)}${commentId}/`)
    },
  }
}
