import { expect, test } from 'claude-code/testing'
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
