import type { ClientSurface } from 'claude-code'

// A surface module that draws nothing and tells the hooks module, on the
// surface's own frame clock, that a frame went by: register.tsx answers each
// post with her next frame (she walks and dances in place at 60 a second), so
// a fresh one waits at each of the engine's frames. The hooks' own clock runs
// long where a trip through the engine's main thread is slow (11 ms or more a
// tick on a macOS VM, whatever period it is asked); the frame clock is the one
// the pictures go out on. Where the viewer asked for less motion it says
// 'still' once, and where the window has lost the focus (another tab of herdr
// or tmux, another window) 'away' once, and no more frames go by: she holds the
// drawing she shows; 'moving' once neither holds.

// Looks between two posts of the same state: a second at 60 a second.
const SAY_AGAIN = 60

export default function Pulse(_props: unknown, surface: ClientSurface<{ started: true }>) {
  if (surface.state === undefined) {
    let frame = 0
    // Said at the start too (a redraw may mount this anew after she was told to
    // hold still), and a rest again each second, in case a post was lost; the
    // frames say as much of 'moving'.
    let rest = ''
    let looks = 0
    surface.every(8, () => {
      const now = surface.isMotionReduced ? 'still' : surface.isWindowFocused ? 'moving' : 'away'
      looks += 1
      if (now !== rest || (now !== 'moving' && looks % SAY_AGAIN === 0)) {
        // One post a frame at most: this alone, the frames from the next.
        rest = now
        surface.post(now)
        return
      }
      if (now !== 'moving') {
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
