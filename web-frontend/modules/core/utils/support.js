/**
 * Normalizes a string so that a search is case and accent insensitive.
 */

export function normalizeSearchText(value) {
  return String(value ?? '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .trim()
}

/**
 * Filters chapters by a free text query. A chapter matches when the query is
 * found in its title, its summary or any of its keywords contents.
 *
 * @param {Array<Object>} chapters - Chapters with `title`, `content` and
 *   optionally `keywords` strings.
 * @param {String} query - The text typed by the user.
 * @returns {Array<Object>} The matching chapters, in their original order.
 */

export function searchChapters(chapters, query) {
  const normalizedQuery = normalizeSearchText(query)
  if (normalizedQuery === '') {
    return chapters
  }

  const terms = normalizedQuery.split(/\s+/)
  return chapters.filter((chapter) => {
    const haystack = normalizeSearchText(
      [chapter.title, chapter.content, chapter.keywords].filter(Boolean).join(' ')
    )
    return terms.every((term) => haystack.includes(term))
  })
}
