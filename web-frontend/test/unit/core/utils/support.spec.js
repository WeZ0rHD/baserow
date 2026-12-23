import {
  normalizeSearchText,
  searchChapters,
} from '@baserow/modules/core/utils/support'

describe('normalizeSearchText', () => {
  test('lowercases and removes accents', () => {
    expect(normalizeSearchText('Paramètres Généraux')).toBe(
      'parametres generaux'
    )
    expect(normalizeSearchText(null)).toBe('')
  })
})

describe('searchChapters', () => {
  const chapters = [
    { title: 'Permissions', content: 'Gérer les rôles du workspace' },
    { title: 'Webhooks', content: 'Signer le payload avec un secret' },
    { title: 'Dates', content: 'Dépendance entre champs date' },
  ]

  test('returns everything without a query', () => {
    expect(searchChapters(chapters, '')).toEqual(chapters)
    expect(searchChapters(chapters, '   ')).toEqual(chapters)
  })

  test('matches the title, case and accent insensitive', () => {
    expect(searchChapters(chapters, 'PERMISSIONS')).toEqual([chapters[0]])
    expect(searchChapters(chapters, 'dependance')).toEqual([chapters[2]])
  })

  test('matches the content', () => {
    expect(searchChapters(chapters, 'webhook')).toEqual([chapters[1]])
    expect(searchChapters(chapters, 'secret')).toEqual([chapters[1]])
  })

  test('requires all the terms', () => {
    expect(searchChapters(chapters, 'champs date')).toEqual([chapters[2]])
    expect(searchChapters(chapters, 'champs webhook')).toEqual([])
  })

  test('returns an empty list when nothing matches', () => {
    expect(searchChapters(chapters, 'introuvable')).toEqual([])
  })
})
