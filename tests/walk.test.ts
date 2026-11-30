import { expect, test } from 'claude-code/testing'
import { newPace, paced, paceReport, paceStopped } from '../hooks/pace'
import { isWalking, pictureSpeed, walkAt, walkMs } from '../hooks/walk'

// Her picture is 168 pixels across round(height * 1.75) columns, as the mod
// lays it out; she walks STRIDE (6) to ROAM (32) columns at a time.
const PICTURE_W = 168
const CAP = 5

for (let height = 3; height <= 15; height++) {
  test(`at height ${height} a walk seen at 60 frames a second steps a pixel of her picture at most`, () => {
    const cols = Math.round(height * 2 * 0.875)
    const pxPerCol = PICTURE_W / cols
    const speed = pictureSpeed(pxPerCol, CAP)
    for (const distance of [1, 6, 13, 32, -6, -32]) {
      const walk = { from: 40, to: 40 + distance, start: 1000, ms: walkMs(distance, speed), restUntil: 0 }
      let last = Math.round((walkAt(walk, walk.start) - walk.from) * pxPerCol)
      let steps = 0
      for (let t = walk.start; t <= walk.start + walk.ms + 20; t += 1000 / 60) {
        const x = Math.round((walkAt(walk, t) - walk.from) * pxPerCol)
        expect(Math.abs(x - last)).toBeLessThanOrEqual(1)
        steps += x === last ? 0 : 1
        last = x
      }
      expect(walkAt(walk, walk.start + walk.ms)).toBe(walk.to)
      expect(steps).toBeGreaterThan(0)
    }
  })
}

test('a walk eases in and out, and is over on time', () => {
  const walk = { from: 0, to: 10, start: 0, ms: 1000, restUntil: 2000 }
  expect(walkAt(walk, 0)).toBe(0)
  expect(walkAt(walk, 100)).toBeLessThan(0.5)
  expect(walkAt(walk, 500)).toBe(5)
  expect(walkAt(walk, 550) - walkAt(walk, 450)).toBeGreaterThan(walkAt(walk, 100) - walkAt(walk, 0))
  expect(isWalking(walk, 999)).toBe(true)
  expect(isWalking(walk, 1000)).toBe(false)
  expect(walkAt(walk, 5000)).toBe(10)
})

test('her top speed is a pixel a frame, and five columns a second at most', () => {
  expect(pictureSpeed(24, CAP)).toBe(2.5)
  expect(pictureSpeed(6, CAP)).toBe(5)
})

test('the pace of her frames: their rate, the slowest 1% apart, a walk end no gap', () => {
  const pace = newPace()
  expect(paceReport(pace)).toBeNull()
  // A walk of 200 frames 9 ms apart but four 30 ms late, each made in 1 ms
  // (5 ms four times); a rest; another walk of 100.
  let t = 1000
  for (let i = 0; i < 200; i++) {
    t += i % 40 === 39 && i < 160 ? 30 : 9
    paced(pace, t, i % 30 === 29 && i < 120 ? 5 : 1)
  }
  paceStopped(pace)
  t += 3000
  for (let i = 0; i < 100; i++) {
    t += 9
    paced(pace, t, 1)
  }
  const report = paceReport(pace)
  expect(report?.frames).toBe(298)
  expect(report?.gapP99).toBe(30)
  expect(report?.makeP50).toBe(1)
  expect(report?.makeP99).toBe(5)
  expect(report?.perSecond).toBe(Math.round((1000 * 298) / (294 * 9 + 4 * 30)))
})
