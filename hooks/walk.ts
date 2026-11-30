// Her walk: from one place to another, eased in and out, then a rest in
// which she dances in place. Places are columns of the row (fractions too),
// times milliseconds.

export type Walk = { from: number; to: number; start: number; ms: number; restUntil: number }

// The shortest walk, however near: under it a step looks like a twitch.
const MIN_WALK_MS = 400

// Where she is at `now`: smoothstep from `from` to `to`, its speed rising from
// nothing and falling back to nothing.
export function walkAt(walk: Walk, now: number): number {
  if (walk.ms <= 0 || now >= walk.start + walk.ms) {
    return walk.to
  }
  if (now <= walk.start) {
    return walk.from
  }
  const u = (now - walk.start) / walk.ms

  return walk.from + (walk.to - walk.from) * u * u * (3 - 2 * u)
}

export function isWalking(walk: Walk, now: number): boolean {
  return walk.ms > 0 && now >= walk.start && now < walk.start + walk.ms
}

// How long a walk of `cols` columns takes when she is never faster than
// `speed` columns a second: smoothstep's top speed is 1.5 times its mean.
export function walkMs(cols: number, speed: number): number {
  return Math.max(MIN_WALK_MS, (1500 * Math.abs(cols)) / speed)
}

// Her top speed in columns a second where a column is `pxPerCol` pixels of
// her picture: one pixel a frame at 60 frames a second, and at most `cap`.
export function pictureSpeed(pxPerCol: number, cap: number): number {
  return Math.min(cap, 60 / pxPerCol)
}
