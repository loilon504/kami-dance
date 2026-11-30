// How smoothly she walks here, as the mod can see it: while she walks in
// pictures, the time between frames handed to Claude and how long each took
// to make. Claude shows at most one a frame of its own (about 60 a second),
// so frames handed no more than a frame apart mean every one it draws is new.
// /dance shows the last walk's; the log has each walk's.

export type Pace = {
  // Milliseconds between frames handed to Claude, and to make each, the
  // newest last; KEEP at most.
  gaps: number[]
  makes: number[]
  // When the last frame was handed, null when she is not walking.
  last: number | null
}

export type PaceReport = { frames: number; perSecond: number; gapP99: number; makeP50: number; makeP99: number }

const KEEP = 1200
// A gap longer than this is a walk's end, not a late frame.
const APART_MS = 250

export function newPace(): Pace {
  return { gaps: [], makes: [], last: null }
}

// A frame handed to Claude at `at` (ms), made in `makeMs`.
export function paced(pace: Pace, at: number, makeMs: number) {
  if (pace.last !== null && at - pace.last < APART_MS) {
    pace.gaps.push(at - pace.last)
  }
  pace.last = at
  pace.makes.push(makeMs)
  if (pace.gaps.length > KEEP) {
    pace.gaps.splice(0, pace.gaps.length - KEEP)
  }
  if (pace.makes.length > KEEP) {
    pace.makes.splice(0, pace.makes.length - KEEP)
  }
}

// The walk is over: the next frame starts no gap.
export function paceStopped(pace: Pace) {
  pace.last = null
}

function quantile(sorted: readonly number[], q: number): number {
  return sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))] ?? 0
}

const tenths = (ms: number) => Math.round(ms * 10) / 10

// The frames kept, as /dance tells them; null with too few to tell.
export function paceReport(pace: Pace): PaceReport | null {
  if (pace.gaps.length < 30) {
    return null
  }
  const gaps = [...pace.gaps].sort((a, b) => a - b)
  const makes = [...pace.makes].sort((a, b) => a - b)
  const total = pace.gaps.reduce((sum, gap) => sum + gap, 0)

  return {
    frames: pace.gaps.length,
    perSecond: Math.round((1000 * pace.gaps.length) / total),
    gapP99: tenths(quantile(gaps, 0.99)),
    makeP50: tenths(quantile(makes, 0.5)),
    makeP99: tenths(quantile(makes, 0.99)),
  }
}
