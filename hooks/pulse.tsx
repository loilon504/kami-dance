import type { ClientSurface } from 'claude-code'

// A surface module that draws nothing and tells the hooks module, on the
// surface's own frame clock, that a frame went by: register.tsx answers each
// post with her next frame (she walks and dances in place at 60 a second), so
// a fresh one waits at each of the engine's frames. The hooks' own clock runs
// long where a trip through the engine's main thread is slow (11 ms or more a
// tick on a macOS VM, whatever period it is asked); the frame clock is the one
// the pictures go out on.

export default function Pulse(_props: unknown, surface: ClientSurface<{ started: true }>) {
  if (surface.state === undefined) {
    let frame = 0
    surface.every(8, () => {
      frame += 1
      surface.post(frame)
    })
    surface.setState({ started: true })
  }
  const { Box } = surface.elements

  return <Box />
}
