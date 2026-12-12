import type { ClientSurface } from 'claude-code'

// A surface module that draws nothing and tells the hooks module, on the
// surface's own frame clock, that a frame went by: register.tsx answers each
// post with her next frame (she walks and dances in place at 60 a second), so
// a fresh one waits at each of the engine's frames. The hooks' own clock runs
// long where a trip through the engine's main thread is slow (11 ms or more a
// tick on a macOS VM, whatever period it is asked); the frame clock is the one
// the pictures go out on. Where the viewer asked for less motion it says
// 'still' once and no more frames go by: she holds the drawing she shows;
// 'moving' once they no longer ask.

export default function Pulse(_props: unknown, surface: ClientSurface<{ started: true }>) {
  if (surface.state === undefined) {
    let frame = 0
    let wasStill = false
    surface.every(8, () => {
      if (surface.isMotionReduced) {
        if (!wasStill) {
          wasStill = true
          surface.post('still')
        }
        return
      }
      if (wasStill) {
        // One post a frame at most: 'moving' alone, the frames from the next.
        wasStill = false
        surface.post('moving')
        return
      }
      frame += 1
      surface.post(frame)
    })
    surface.setState({ started: true })
  }
  const { Box } = surface.elements

  return <Box />
}
