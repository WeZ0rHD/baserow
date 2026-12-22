export default (client) => {
  return {
    fetchAllEndpoints() {
      return client.get('/mcp/endpoints/')
    },
    updateEndpoint(endpointId, values) {
      return client.patch(`/mcp/endpoint/${endpointId}/`, values)
    },
  }
}
