export default (client) => {
  return {
    get(slug, params = {}) {
      return client.get(`/dashboard/public/${slug}/`, { params })
    },
  }
}
