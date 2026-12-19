export default (client) => {
  return {
    scan(tableId) {
      return client.post(`/database/rows/table/${tableId}/data-scan/`)
    },
  }
}
