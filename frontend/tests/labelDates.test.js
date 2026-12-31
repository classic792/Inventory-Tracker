import test from 'node:test'
import assert from 'node:assert/strict'
import { labelDates, possibleDates } from '../src/services/labelDates.js'

test('manufacturing and expiry labels remain distinct in either order', () => {
  for (const start of ['MFG','MFD','DOM','PROD','Manufacturing Date']) {
    for (const end of ['EXP','EXD','Use By','Best Before','Expiry Date']) {
      const result = labelDates(end + ': 2030-11-09\n' + start + ': 28/10/2024')
      assert.equal(result.manufactured.date, '2024-10-28')
      assert.equal(result.expiry.date, '2030-11-09')
      assert.equal(result.expiry.label, end.toUpperCase())
    }
  }
})

test('partial dates preserve month precision without inventing a day', () => {
  for (const value of ['03/2031','MAR 2031','2031-03']) {
    const {expiry} = labelDates('EXP ' + value)
    assert.equal(expiry.month, '2031-03')
    assert.ok(expiry.warning)
    assert.equal(expiry.date, undefined)
  }
})

test('conflicts, ambiguous numbers, missing labels and invalid dates are flagged', () => {
  for (const text of ['EXP 04/05/2028','EXP 31/02/2028','LOT 2030-12-28',
    'EXP 2029-12-01 EXP 2029-12-02','EXP 12/2028','EXP 2029-02-29']) {
    assert.ok(labelDates(text).expiry.warning)
  }
  const reversed = labelDates('MFG 2027-12-21 EXP 2026-12-21')
  assert.ok(reversed.manufactured.warning && reversed.expiry.warning)
  assert.equal(labelDates('EXP 29 FEB 2028').expiry.date, '2028-02-29')
})

test('camera text with split labels, compact dates and spaced separators', () => {
  const result = labelDates('M.F.G. DT: 24 / 10 / 2025\nE X P = 20301227')
  assert.equal(result.manufactured.date, '2025-10-24')
  assert.equal(result.expiry.date, '2030-12-27')
})

test('ambiguous dates require a printed order and preserve both readings', () => {
  const text = 'MFG: 12/05/2026\nEXP: 12/05/2028\nLOT: GH4582'
  assert.equal(labelDates(text).expiry.ambiguous,true)
  assert.equal(labelDates(text,'DMY').expiry.date,'2028-05-12')
  assert.equal(labelDates(text,'DMY').manufactured.date,'2026-05-12')
  assert.equal(labelDates(text,'MDY').expiry.date,'2028-12-05')
  assert.ok(labelDates('EXP 12/05/2028 EXP 01/05/2028','DMY').expiry.warning)
})


test('unlabelled dates are visible for review without filling either date field', () => {
  const text = 'M?G 12 / 05 / 2026  E?P 28 NOV 2028  LOT 123456789  31/02/2028'
  assert.deepEqual(possibleDates(text), ['12/05/2026', '28 NOV 2028'])
  assert.equal(labelDates(text).expiry.date, undefined)
  assert.equal(labelDates(text).manufactured.date, undefined)
  assert.deepEqual(possibleDates('xyz 44%'), [])
})

test('local expiry abbreviations, punctuation and mixed case', () => {
  for (const name of ['exp', 'EXP.', 'BB', 'bb', 'B.B.', 'B B', 'BBE', 'Expiry', 'expiry date', 'Expiry Dates', 'best before', 'BEST-BEFORE', 'Best Before Date']) {
    const result = labelDates(name + ': 28/11/2028')
    assert.equal(result.expiry.date, '2028-11-28', name)
    assert.equal(result.manufactured.date, undefined)
  }
  assert.equal(labelDates('bb: 11/2028').expiry.month, '2028-11')
})
