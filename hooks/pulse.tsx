import type { ClientSurface } from 'claude-code'

// A surface module that draws nothing and tells the hooks module, on the
// surface's own frame clock, that a frame went by: while she walks in
// pictures, register.tsx answers each post with her next frame, so a fresh
// one waits at each of the engine's frames. The hooks' own clock runs long
// where a trip through the engine's main thread is slow (11 ms or more a tick
// on a macOS VM, whatever period it is asked); the frame clock is the one the
// pictures go out on. Fast (`props.fast`, set by the hook's answers) it posts
// every frame; else four times a second, so the hook can say when to be fast.

type Props = { fast?: boolean }

const SLOW_FRAMES = 15

// The props last handed: the timer reads them (one pulse is drawn at a time,
// beside the one picture she is).
let isFast = false

export default function Pulse(props: Props | undefined, surface: ClientSurface<{ started: true }>) {
  isFast = props?.fast === true
  if (surface.state === undefined) {
    let frame = 0
    let last = 0
    surface.every(8, () => {
      frame += 1
      if (isFast || frame - last >= SLOW_FRAMES) {
        last = frame
        surface.post(frame)
      }
    })
    surface.setState({ started: true })
  }
  const { Box } = surface.elements

  // Empty; its key says how often it posts (what a test can read).
  return <Box key={isFast ? 'fast' : 'slow'} />
}
