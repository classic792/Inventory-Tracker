export function batchNumber(text) {
  const matches = [...text.matchAll(/\b(?:batch|lot)\b[ \t]*(?:(?:no\.?|number|code)\b)?[ .:#\t-]*([a-z0-9]+(?:[-/][a-z0-9]+)*)/gi)]
  const values = new Set(matches.map(match => match[1]).filter(value => /\d/.test(value) && value.length <= 100))
  return values.size === 1 ? [...values][0] : null
}
