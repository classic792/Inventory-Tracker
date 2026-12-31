const months = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split(' ')
const label = /\b(MFG|MFD|DOM|PRODUCED|MANUFACTURED?|MANUFACTURING(?:\s+DATE)?|PROD(?:UCTION)?|EXP(?:IRY(?:\s+DATES?)?|IRATION|IRES)?|EXD|BEST[\s-]*BEFORE|USE\s*BY|BBE?)(?=\W|\d|$)/g
const full = /^(\d{4}|\d{1,2})(?:[\s./-]+|(?=[A-Z]))(\d{1,2}|[A-Z]{3,9})(?:[\s./-]+|(?<=[A-Z]))(\d{4}|\d{2})\b/
const partial = /^(?:(\d{1,2}|[A-Z]{3,9})[ ./-]+(\d{4})|(\d{4})[ ./-]+(\d{1,2}))\b/

function monthNumber(value) {
  return /^\d+$/.test(value) ? Number(value) : months.indexOf(value.slice(0, 3)) + 1
}

function parse(value, order) {
  const match = value.match(full)
  if (!match) {
    const part = value.match(partial)
    if (!part) return { warning: 'No clear date found.' }
    const month = monthNumber(part[1] || part[4])
    if (!month || month > 12) return { warning: 'Invalid month.' }
    return {
      month: (part[2] || part[3]) + '-' + String(month).padStart(2, '0'),
      warning: 'Month and year only. A complete date is needed.',
    }
  }
  let [, day, month, year] = match
  if (day.length === 4) [year, day] = [day, year]
  else if (/^\d+$/.test(month)) {
    if (+month > 12) [day, month] = [month, day]
    else if (+day <= 12 && +day !== +month) {
      if (!order) return { ambiguous:true, raw:match[0], warning:'Check the printed date order.' }
      if (order === 'MDY') [day,month] = [month,day]
    }
  }
  if (year.length !== 4) return { warning: 'Check the four-digit year.' }
  const date = new Date(Date.UTC(+year, monthNumber(month) - 1, +day))
  if (date.getUTCFullYear() !== +year || date.getUTCDate() !== +day ||
      date.getUTCMonth() + 1 !== monthNumber(month)) return { warning: 'Invalid date.' }
  return { date: date.toISOString().slice(0, 10) }
}

export function labelDates(text, order) {
  const readings = {}
  const normalized = text.toUpperCase()
    .replace(/[\u2013\u2014]/g, '-')
    .replace(/\b([ME])[\s.]+([FX])[\s.]+([GDP])\b/g, '$1$2$3')
    .replace(/\b(MFG|MFD|EXP|EXD)\s*\.?\s*DT\b/g, '$1')
    .replace(/(\d)\s*([./-])\s*(?=\d)/g, '$1$2')
    .replace(/\b(\d{4})(\d{2})(\d{2})\b/g, (raw, year, month, day) =>
      /^(19|20)\d{2}$/.test(year) && !/^(19|20)\d{2}$/.test(raw.slice(-4))
        ? [year,month,day].join('-') : raw)
    .replace(/\bB[ .]+B(?:[ .]+E)?(?=\W|\d|$)/g, value => value.replace(/[ .]/g, ''))
  const parts = normalized.split(label)
  for (let i = 1; i < parts.length; i += 2) {
    const field = /^(EXP|EXD|BEST|USE|BB)/.test(parts[i]) ? 'expiry' : 'manufactured'
    const value = parts[i+1].replace(/^[\s:=.-]*(?:DATES?|ON)?[\s:=.-]*/, '')
    const result = parse(value, order)
    const previous = readings[field]
    readings[field] = previous && (previous.date !== result.date || previous.month !== result.month || previous.raw !== result.raw)
      ? { warning: 'Conflicting readings. Crop one label and retry.' }
      : { ...result, label: parts[i] }
  }
  for (const field of ['manufactured', 'expiry']) {
    readings[field] ??= { warning: 'Label missing or unreadable.' }
  }
  if (readings.manufactured.date > readings.expiry.date) {
    const warning = 'Manufacturing date is after expiry. Check both dates.'
    for (const field of ['manufactured', 'expiry']) {
      readings[field] = { ...readings[field], warning }
    }
  }
  return readings
}

// Display only. A date without a reliable label must never populate a stock record.
export function possibleDates(text) {
  const values = text.toUpperCase().replace(/(\d)[ \t]*([./-])[ \t]*(?=\d)/g, '$1$2')
  const matches = values.match(/\b(?:\d{4}[./-]\d{1,2}[./-]\d{1,2}|\d{1,2}[./-]\d{1,2}[./-](?:\d{4}|\d{2})|\d{1,2}[ ./-]*(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)[A-Z]*[ ./-]*(?:\d{4}|\d{2}))\b/g)
  return [...new Set(matches || [])].filter(value => {
    const result = parse(value)
    return result.date || result.ambiguous || result.warning === 'Check the four-digit year.'
  })
}
