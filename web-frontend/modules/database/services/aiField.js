export default (client) => {
  return {
    generate(fieldId, rowIds = null, limit = null) {
      const payload = {}
      if (rowIds) {
        payload.row_ids = rowIds
      }
      if (limit) {
        payload.limit = limit
      }
      return client.post(`/database/fields/${fieldId}/generate/`, payload)
    },
  }
}
