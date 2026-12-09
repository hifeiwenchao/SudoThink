import { strict as assert } from 'node:assert'
import { test } from 'node:test'
import { highlightParts, rememberSearch } from './articleSearch'

test('highlight preserves text and treats symbols as literal matches', () => {
  const text = '<strong>C++</strong> / c++ [2]'
  const parts = highlightParts(text, 'C++')
  assert.deepEqual(parts.filter(part => part.match).map(part => part.text), ['C++', 'c++'])
  assert.equal(parts.map(part => part.text).join(''), text)
  assert.deepEqual(highlightParts('工具 [2]', '[2]'), [{ text: '工具 ', match: false }, { text: '[2]', match: true }])
})

test('recent searches are deduplicated and bounded', () => {
  let history: string[] = []
  for (let i = 0; i < 10; i++) history = rememberSearch(history, 'Tag' + i)
  history = rememberSearch(history, ' tag6 ')
  assert.equal(history[0], 'tag6')
  assert.equal(history.length, 8)
  assert.ok(!history.includes('Tag6') && !history.includes('Tag0'))
})
