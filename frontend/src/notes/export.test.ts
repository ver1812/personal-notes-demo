import { describe, expect, it } from 'vitest'
import { textFilename } from './export'

describe('text filenames', () => {
  it.each([
    ['  Alpine walk.  ', 'Alpine walk.txt'],
    ['a/b\\c:d<e>f"g|h?i*j\x00k\x7fl\x85m', 'a_b_c_d_e_f_g_h_i_j_k_l_m.txt'],
    ['', 'Untitled note.txt'],
    ['  ...  ', 'Untitled note.txt'],
    ['con', '_con.txt'],
    ['LPT¹.backup', '_LPT¹.backup.txt'],
    ['NUL .archive.txt', '_NUL .archive.txt.txt'],
    ['COM10', 'COM10.txt'],
    ['海'.repeat(81), '海'.repeat(80) + '.txt'],
    ['🐚'.repeat(81), '🐚'.repeat(62) + '.txt'],
    ['CON.' + '🐚'.repeat(61) + 'abc', '_CON.' + '🐚'.repeat(61) + 'ab.txt'],
    ['a'.repeat(79) + '.b', 'a'.repeat(79) + '.txt'],
    ['CON.' + 'a'.repeat(80), '_CON.' + 'a'.repeat(75) + '.txt'],
  ])('makes a safe filename from %j', (title, expected) => {
    expect(textFilename(title)).toBe(expected)
  })
})
