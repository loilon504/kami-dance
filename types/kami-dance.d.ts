// kami-dance's contract: the values it keeps in the session ($.state), which
// a hot reload of its code keeps too.
declare module 'claude-code' {
  interface PluginState {
    'kami-dance': {
      // The `key` of the /dance menu's element holding the keyboard, null on
      // Claude's own ✕: a press saves, the save reloads the mod, and the next
      // arrow key still knows its row.
      menuFocus: string | null
    }
  }
}
