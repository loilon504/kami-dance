import type { EngineInterface, Register, RenderElement, RenderNode } from 'claude-code'
import { type Layer, parsePack, parseRows, png, type Rows as CanvasRows } from './canvas'
import { newPace, type Pace, paced, paceReport, paceStopped } from './pace'
import { isWalking, pictureSpeed, type Walk, walkAt, walkMs } from './walk'

// The dancer of "Shukusei!! Loli Kami Requiem" over the chat.
//
// She rides inside one transcript row's drawing, in a box laid over empty
// room to the right of its words, so she scrolls with them. Her box is in the
// row's flow, after the engine's drawing, pulled up over it by a negative top
// margin and given back by its bottom one, so the row keeps its height. It is
// not `position: "absolute"`: the terminal pins an absolute box whose top is
// above the screen to the screen's top row (2.1.332), so scrolling down would
// drag her along until her spot left the screen.
//
// Two kinds of row host her: an assistant message, whose rows are guessed
// from its markdown, and a file change's diff (Edit, Write), whose rows come
// from its patch. Each guess is checked against the rows the terminal really
// laid out (`onScreen.of`). A diff hosts her only where its guess holds. A
// message whose guess misses by up to DRIFT rows still hosts her, on her stand
// in the air, where the words stay clear of her wherever the miss is. In a
// diff she stands in the empty right end of the red and green rows, her empty
// cells painted in the row's colour.
//
// Each row keeps every spot its gaps hold: on her stand, a thin disc one row
// under her feet, resting on a line of words where one runs under it, else
// floating; where a gap is one row short of that, straight on a line of
// words. When her spot leaves the screen she moves to another one in view.
// In her spot she walks left and right over the right end of the room,
// dancing in place between walks.
//
// In a terminal that draws real pictures (kitty, Ghostty, herdr, iTerm2, and
// tmux passing them through to one) she is an `Image` as wide as her whole walk, swapped with `$.ui.blit`: she
// dances at 60 drawings a second (the music video's twelve, four drawn
// between each two on average), and walks at 60 frames a second, eased in
// and out, never more than a pixel of her picture a frame (two at twice the
// pixels).
// Each frame is a PNG made here (./canvas.ts) from her rows deflated ahead
// (assets/rows, built by tools/rows.py) with her at that pixel; one goes at
// each of the engine's frames, so it shows a fresh one at each. Where the engine draws the
// picture's alt instead (herdr unless CLAUDE_CODE_FORCE_TERMINAL_IMAGES is
// set, tmux without passthrough), the first swap's refusal turns her to
// sextants and says once what fixes it. A picture's cells are text the
// terminal paints the picture over, its clear pixels showing the cells'
// ground: over a diff's red and green rows she is cut into strips, one for
// each run of rows of one colour, each strip the picture's rows for it in a
// box of that colour (STRIPS at most, each a picture of its own to swap),
// each the shape of its box in the terminal's own cells (fitCells).
// Where the viewer asked for less motion she stands still on one drawing.
// Elsewhere she is
// drawn in sextant block characters (a cell split into six dots) from
// assets/sprites/sextant-<height>.json (built by tools/blocks.py) by
// `./dancer.tsx`, which animates her where the terminal draws, on its own
// frame clock, and her stand is a row of thin bars.
//
// Fullscreen rendering only (`/tui fullscreen`): there the terminal reports
// which rows of a message are on screen and keeps redrawing them.
//
// What she says (the /dance menu and replies, the notes in the chat) is in
// English, or Vietnamese where the person's language is (languageOf).

type Sprite = {
  style: string
  cols: number
  rows: number
  fps: number
  palette: string[]
  alphabet: string
  frames: string[]
  // The ground of each of her rows where it is not the terminal's own: a
  // theme key or colour, null for none.
  grounds?: (string | null)[]
  // Handed to ./dancer.tsx, a window of the dance: `frames` are frames
  // `first` on (wrapping) of `total`.
  first?: number
  total?: number
}

type Rows = { first: number; last: number; of: number }

// `top` counts the engine's rows of the transcript row: a message's row 0 is
// the blank row the engine draws above it, a diff's is its summary line. Her
// box's left edge walks from `from` to `to`. `stand`: she is on her stand, in
// the row under her box. `ground`: words hold her up, under her feet or under
// her stand.
type Spot = { top: number; from: number; to: number; stand: boolean; ground: boolean }

type Host = { id: string; spot: Spot }

type Kind = 'message' | 'diff'

// A row as the guess lays it out: the last column each of its rows uses, the
// colour that fills a row to `right` (a diff's red and green), and the column
// her room ends at. `isLoose`: the guess missed the rows laid out, and `rows`
// are as wide as any guessed row that could have shifted there, so no row of
// words is sure to be under her.
type Laid = { rows: number[]; bands: (string | undefined)[]; right: number; isLoose?: boolean }

// What else a spot must meet: words to stand on are known (a guess that held),
// and a top whose rows the picture can be drawn over.
type Rules = { canGround: boolean; fits: (top: number) => boolean }

// A run of her rows over one ground, `from` to `to` (not included).
type Run = { from: number; to: number; band: string | undefined }

type Site = {
  id: string
  kind: Kind
  seq: number
  // What the drawing shows: a message's text, a diff's patch.
  key: string
  columns: number
  // What is on screen, in the engine's rows; `null` off screen.
  onScreen: Rows | null | undefined
  onScreenAt: number
  // Rows the engine laid out for this text and width.
  laidOut?: number
  // Whether our own tree (not the engine's) was drawn last.
  drewTree: boolean
  // Every spot the row's gaps hold, top to bottom; unset until laid out.
  spots?: Spot[]
  bands?: (string | undefined)[]
}

// A diff's change, as Edit and Write report it.
type Hunk = { oldStart: number; oldLines: number; newStart: number; newLines: number; lines: string[] }

const GAP = 3 // columns kept clear between the words and her
const EDGE = 2 // columns kept clear at the right edge
const SPOT_GAP = 1 // rows kept between two spots of one message
const ROAM = 32 // columns she walks over, at the right end of her room
const STRIDE = 6 // the shortest walk, in columns
const PAUSE_MIN_MS = 2000 // she dances in place between walks: 2 s ...
const PAUSE_SPREAD_MS = 5000 // ... to 7 s
// Her top walking speed, columns a second: in block characters, and the most
// in pictures (where it is a pixel of her picture a frame, less when that is
// slower: a smaller girl walks fewer columns a second).
const SEXTANT_SPEED = 4
const PICTURE_SPEED_CAP = 5
// Rows a message's guess may miss its laid-out rows by and still host her. A
// long message misses most often (a line wrapped one word sooner, a blank row
// the markdown guess does not know), and it holds the most room.
const DRIFT = 3
// Strips her picture is cut into at most over a diff's coloured rows: each is
// a picture the terminal decodes again on every frame.
const STRIPS = 3
// Her colour, for her stand and for what is set in the menu: the pale pink
// of her picture's stand on a dark ground, and the same hue deeper on a light
// one, where the pale pink is 1.74:1 on the menu's #f5f5f5 (#a8336b: 5.75:1,
// and as much under the focus, which swaps it with the ground).
const ACCENTS = { dark: '#f2a6c8', light: '#a8336b' } as const
type Ground = keyof typeof ACCENTS
// The ground Claude draws on, where its theme says it (light,
// light-daltonized, light-ansi are light). Under `auto` Claude does not say
// it, and the Terminal row may be a default nobody picked: her pale pink, as
// it always was.
function groundOf(theme: string): Ground {
  return theme.startsWith('light') ? 'light' : 'dark'
}
// A diff as the terminal draws it (2.1.329): each line is 5 columns of
// indent, a space, its line number padded to the hunk's widest, a space and
// its sign, then the code, wrapped hard where the red and green rows end, 7
// columns short of the right edge. A "..." row parts two hunks.
const DIFF_TOOLS = new Set(['Edit', 'Write', 'MultiEdit'])
const DIFF_INDENT = 5
const DIFF_RIGHT = 7
// The colours of a removed and an added row, as the diff paints them under
// each theme (2.1.329), which are not the theme's own diffRemoved and
// diffAdded. A 256-colour terminal rounds them as it does the diff's (52 and
// 22; 224 and 194). `auto` follows the terminal's ground, which a mod cannot
// read: it is taken as the person's `autoTheme` setting, light unless they
// say. Under another theme the rows' colour is unknown and a diff hosts her
// only beside the rows it leaves uncoloured.
type Grounds = { removed: string; added: string }
const DIFF_GROUNDS: Record<string, Grounds> = {
  light: { removed: '#ffdcdc', added: '#dcffdc' },
  dark: { removed: '#3d0100', added: '#022800' },
}
// The mod writes its log only where KAMI_DANCE_LOG names a file for it, each
// session its own.
const SETTINGS_PANE = 'kami-settings'
// The one style of block characters she is drawn in: a cell split into six
// dots (assets/sprites/sextant-<height>.json).
const STYLE = 'sextant'

// ---- what the person sets ---------------------------------------------------

// Every setting is one of the mod's /config rows (plugin.json's userConfig,
// the same field names and values) and one row of the /dance menu. A change
// is written to its /config row, which reloads the mod with it.
type Settings = {
  show: string // on, off
  size: string // her height in rows, 3 to 15
  pictures: string // auto: a real picture where the terminal draws one; off: block characters everywhere
  places: string // all, messages, diffs
  walk: string // on: she walks left and right; off: she dances in place
  autoTheme: string // light, dark: the terminal's ground, for the diff's colours under the `auto` theme
}
type Field = keyof Settings
// A line in each language the mod speaks: English, and Vietnamese where the
// person's language is (languageOf).
type Words = { en: string; vi: string }
type Lang = keyof Words
type Choice = { value: string; label: Words }
type Setting = { field: Field; label: Words; choices: Choice[] }

const SIZES = Array.from({ length: 13 }, (_, i) => String(i + 3))
// The menu's rows, top to bottom; a choice's label is what the menu draws.
const SETTINGS: Setting[] = [
  {
    field: 'show',
    label: { en: 'Dancer', vi: 'Cô bé' },
    choices: [
      { value: 'on', label: { en: 'on', vi: 'hiện' } },
      { value: 'off', label: { en: 'off', vi: 'ẩn' } },
    ],
  },
  {
    field: 'size',
    label: { en: 'Height', vi: 'Chiều cao' },
    choices: SIZES.map(value => ({ value, label: { en: `${value} rows`, vi: `${value} dòng` } })),
  },
  {
    field: 'pictures',
    label: { en: 'Pictures', vi: 'Ảnh thật' },
    choices: [
      { value: 'auto', label: { en: 'auto', vi: 'tự động' } },
      { value: 'off', label: { en: 'off', vi: 'tắt' } },
    ],
  },
  {
    field: 'places',
    label: { en: 'Dances in', vi: 'Nhảy ở' },
    choices: [
      { value: 'all', label: { en: 'all', vi: 'mọi nơi' } },
      { value: 'messages', label: { en: 'messages', vi: 'tin nhắn' } },
      { value: 'diffs', label: { en: 'diffs', vi: 'diff' } },
    ],
  },
  {
    field: 'walk',
    label: { en: 'Walking', vi: 'Đi lại' },
    choices: [
      { value: 'on', label: { en: 'on', vi: 'có' } },
      { value: 'off', label: { en: 'off', vi: 'không' } },
    ],
  },
  {
    field: 'autoTheme',
    label: { en: 'Terminal', vi: 'Terminal' },
    choices: [
      { value: 'light', label: { en: 'light', vi: 'sáng' } },
      { value: 'dark', label: { en: 'dark', vi: 'tối' } },
    ],
  },
]
const DEFAULTS: Settings = {
  show: 'on',
  size: '4',
  pictures: 'auto',
  places: 'all',
  walk: 'on',
  autoTheme: 'light',
}
// Columns of the menu's labels, the widest and a gap.
const LABEL_COLS = 12
// Under this many columns the menu puts each label above its choices.
const NARROW_COLS = 40
// Cells between the menu's rows, her and its notes.
const STAGE_GAP = 2
// The narrowest the notes beside the rows may be, above the prompt.
const NOTE_MIN_COLS = 20
// How long a press in the menu waits for the next before it is written: each
// write reloads the mod, so a run of presses is one write and one reload.
const SAVE_MS = 400

// The settings `options` hold, a value no row offers taken as its default.
function settingsOf(options: Readonly<Record<string, unknown>>): Settings {
  const settings = { ...DEFAULTS }
  for (const { field, choices } of SETTINGS) {
    const value = options[field]
    if (typeof value === 'string' && choices.some(choice => choice.value === value)) {
      settings[field] = value
    }
  }

  return settings
}

// A /dance line in the chat, for the person alone: the model never reads it.
function shown(text: string): { text: string; isTextDisplayOnly: true } {
  return { text, isTextDisplayOnly: true }
}

const DANCE_HELP: Words = {
  en: [
    'How to use /dance:',
    '  /dance               open her settings (type it again to close)',
    '  /dance on | off      show, hide her',
    '  /dance 6             6 rows tall (3 to 15)',
    '  /dance on 6          both',
    'Pictures, where she dances, walking and the terminal\'s light or dark are set in the menu.',
    'Settings are saved for every later session.',
  ].join('\n'),
  vi: [
    'Cách dùng /dance:',
    '  /dance               mở bảng cài đặt (gõ lại để đóng)',
    '  /dance on | off      hiện, ẩn cô bé',
    '  /dance 6             cao 6 dòng (3 đến 15)',
    '  /dance on 6          cả hai',
    'Ảnh thật, nơi cô nhảy, đi lại và nền terminal sáng hay tối đổi trong bảng cài đặt.',
    'Cài đặt được lưu, dùng cho mọi phiên sau.',
  ].join('\n'),
}

// The line of `words` in the language the mod speaks to this person.
function say(k: Kami, words: Words): string {
  return words[k.lang]
}

// The language the mod speaks: Vietnamese where the person's Claude answers
// in it (the `language` setting, as "vietnamese" or "Tiếng Việt") or, with
// none set, where their locale is (LANGUAGE, LC_ALL, LC_MESSAGES or LANG
// naming vi), else English. Read once a load.
function languageOf($: EngineInterface, k: Kami): Promise<Lang> {
  k.langLoad ??= Promise.all([
    $.settings.read({ key: 'language' }).catch(() => undefined),
    $.env.get('LANGUAGE'),
    $.env.get('LC_ALL'),
    $.env.get('LC_MESSAGES'),
    $.env.get('LANG'),
  ]).then(
    ([language, ...locales]) => {
      k.lang = langOf(language, locales)
      note(k, `language ${k.lang} (setting ${typeof language === 'string' ? language : '-'}, ` +
        `locale ${locales.find(Boolean) ?? '-'})`)

      return k.lang
    },
    () => k.lang,
  )

  return k.langLoad
}

function langOf(language: unknown, locales: (string | undefined)[]): Lang {
  if (typeof language === 'string' && language.trim() !== '') {
    return /^\s*(vi\b|vi[-_]|viet|tiếng việt|tieng viet)/i.test(language) ? 'vi' : 'en'
  }
  const locale = locales.find(value => value !== undefined && value !== '')

  return locale !== undefined && /^vi([_.@:-]|$)/i.test(locale) ? 'vi' : 'en'
}

// The menu's look at her keeps her first ten seconds at most.
const SAMPLE_FRAMES = 120
// A Client's props carry 100,000 characters at most, and a tall dancer's 418
// frames many more: she is handed a window of the dance, as many frames as
// WINDOW_CHARS holds, a new one drawn when WINDOW_SLACK frames are left.
const WINDOW_CHARS = 60000
const WINDOW_SLACK = 12

// Real pictures, where the terminal draws them: the music video's 418
// drawings (assets/png, 168 x 192 with a clear ground) with three to eight
// frames a pair (assets/times.json), 2090 in all, drawn 60 a second. Their
// rows (assets/rows) come at two sizes, `1x` at 168 x 192 and `2x` at
// 336 x 384, sharpened, from SHARP_FROM rows tall on, where the terminal
// would stretch the smaller; each file a pack of PICTURE_PACK, a sixth of a
// second of the dance, small enough that reading one never holds up a frame
// (and under the 4 MiB `$.fs.read` hands a mod).
const PICTURE_FRAMES = 2090
const PICTURE_FPS = 60
const PICTURE_PACK = 10
const PICTURE_W = 168 // at 1x
const PICTURE_H = 192
const SHARP_FROM = 9
const PICTURE_PAD = 1 // clear columns tools/rows.py adds either side of her
const PICTURE_ASPECT = 0.875 // width / height of the PNGs: 7 cells by 4 rows of 1:2 cells
// The clock: while she walks it ticks each BLIT_TICK_MS, and a frame goes on
// the first tick BLIT_GAP_MS or more after the last: about two for each of the
// engine's frames (some 60 a second), and never more than the 120 a second it
// takes. Each period of `$.clock.every` is a trip through the engine's main
// thread, asked again once the last has run, so a period runs long by that
// trip (9 ms became 11.6, now and then 20, on a macOS VM): short ticks and a
// gap of our own keep the frames even. Each REST_MS while she dances in place
// (half a drawing, so none is missed; the pulse's posts bring most), each
// IDLE_MS with no one to draw.
const BLIT_TICK_MS = 4
const BLIT_GAP_MS = 8.5
const REST_MS = 8
const IDLE_MS = 250
const SEXTANT_MS = 83
// Swaps refused in a row, for another cause than the alt, before her frames
// are sent by redraws instead.
const DENIES_BEFORE_REDRAW = 30
// How long after the menu draws her picture it asks whether it is drawn.
const PROBE_MS = 150
// Frames handed to Claude no further apart than one of its own frames (about
// 16 ms at its 60 a second): each it draws has her moved on.
const SMOOTH_GAP_MS = 16
// A clear pixel, her picture until her rows are read.
const CLEAR_PNG =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAC0lEQVR42mNgAAIAAAUAAen63NgAAAAASUVORK5CYII='

type Size = { cols: number; rows: number }

// ---- the message's rows, guessed from its markdown -------------------------

function isWide(c: number): boolean {
  return (
    (c >= 0x1100 && c <= 0x115f) ||
    (c >= 0x2e80 && c <= 0xa4cf && c !== 0x303f) ||
    (c >= 0xac00 && c <= 0xd7a3) ||
    (c >= 0xf900 && c <= 0xfaff) ||
    (c >= 0xfe30 && c <= 0xfe4f) ||
    (c >= 0xff00 && c <= 0xff60) ||
    (c >= 0xffe0 && c <= 0xffe6) ||
    (c >= 0x1f300 && c <= 0x1faff) ||
    (c >= 0x20000 && c <= 0x3fffd)
  )
}

function width(s: string): number {
  let w = 0
  for (const ch of s) {
    const c = ch.codePointAt(0) ?? 0
    if (c < 0x20 || (c >= 0x300 && c <= 0x36f) || (c >= 0x200b && c <= 0x200f) || c === 0xfe0f) {
      continue
    }
    w += isWide(c) ? 2 : 1
  }

  return w
}

// Inline markdown as the terminal shows it: a link as "text (url)".
function plain(s: string): string {
  return s
    .replace(/!\[([^\]]*)\]\(([^)]*)\)/g, '$1')
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '$1 ($2)')
    .replace(/\*\*|__|~~|`/g, '')
    .replace(/(^|[^\w*])\*([^*\s][^*]*)\*/g, '$1$2')
    .replace(/\\([\\`*_{}[\]()#+\-.!|>])/g, '$1')
}

// The width of each row a line wraps into, greedy at spaces as the terminal wraps.
function wrap(s: string, room: number): number[] {
  if (room < 1) {
    return [width(s)]
  }
  const rows: number[] = []
  let used = -1
  for (const word of s.split(' ')) {
    let w = width(word)
    if (used >= 0 && used + 1 + w <= room) {
      used += 1 + w
      continue
    }
    if (used >= 0) {
      rows.push(used)
    }
    while (w > room) {
      rows.push(room)
      w -= room
    }
    used = w
  }
  rows.push(Math.max(used, 0))

  return rows
}

// The cells of a table row, split at the pipes that are not escaped.
function cellsOf(line: string): string[] {
  return line
    .trim()
    .replace(/^\|/, '')
    .replace(/(?<!\\)\|$/, '')
    .split(/(?<!\\)\|/)
}

// A markdown table as the terminal draws it: a box with a rule under every
// row, each column its widest cell and a space either side, so a table of n
// rows takes 2n + 1 rows. null without the rule under the header that makes
// it a table, or when the box would not fit, where the terminal wraps cells.
function tableRows(lines: string[], room: number): number[] | null {
  const isRule = (line: string) => cellsOf(line).every(cell => /^\s*:?-+:?\s*$/.test(cell))
  if (lines.length < 2 || !isRule(lines[1] ?? '')) {
    return null
  }
  const body = lines.filter((_, i) => i !== 1)
  const widths: number[] = []
  for (const line of body) {
    cellsOf(line).forEach((cell, i) => {
      widths[i] = Math.max(widths[i] ?? 0, width(plain(cell.trim())))
    })
  }
  const total = widths.reduce((sum, w) => sum + w + 3, 1)
  if (total > room) {
    return null
  }

  return Array.from({ length: body.length * 2 + 1 }, () => 2 + total)
}

// The last column each row of the message uses, row 0 the blank row above it;
// null for a text this guess cannot lay out (a table too wide to fit).
function layout(text: string, columns: number, margin: number): number[] | null {
  const rows = [0]
  const room = columns - 2 - margin
  let isFenced = false
  let isAfterBlank = true
  let table: string[] = []
  const flushTable = (): boolean => {
    if (table.length === 0) {
      return true
    }
    const drawn = tableRows(table, room)
    table = []
    if (drawn === null) {
      return false
    }
    rows.push(...drawn)
    isAfterBlank = false

    return true
  }

  for (const line of text.replace(/\s+$/, '').split('\n')) {
    if (!isFenced && /^\s*\|/.test(line)) {
      table.push(line)
      continue
    }
    if (!flushTable()) {
      return null
    }
    if (/^\s*(```|~~~)/.test(line)) {
      isFenced = !isFenced
      continue
    }
    if (isFenced) {
      for (const _ of wrap(line, room)) {
        rows.push(columns)
      }
      isAfterBlank = false
      continue
    }
    if (line.trim() === '') {
      if (!isAfterBlank) {
        rows.push(0)
        isAfterBlank = true
      }
      continue
    }
    if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) {
      rows.push(columns)
      isAfterBlank = false
      continue
    }

    const heading = /^\s*#{1,6}\s+(.*)$/.exec(line)
    const item = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/.exec(line)
    const quote = /^\s*>\s?(.*)$/.exec(line)
    let hang = 0
    let body = line.trim()
    if (heading) {
      body = heading[1] ?? ''
    } else if (item) {
      hang = (item[1] ?? '').length + width(item[2] ?? '') + 1
      body = item[3] ?? ''
    } else if (quote) {
      hang = 2
      body = quote[1] ?? ''
    }
    for (const w of wrap(plain(body), room - hang)) {
      rows.push(2 + hang + w)
    }
    isAfterBlank = false
    // The terminal draws a blank row under a heading, a blank line after it
    // in the text or not (2.1.332).
    if (heading) {
      rows.push(0)
      isAfterBlank = true
    }
  }
  if (!flushTable()) {
    return null
  }
  while (rows.length > 1 && rows[rows.length - 1] === 0) {
    rows.pop()
  }

  return rows
}

// The rows of a message whose guess missed the `length` rows laid out by
// `drift`: each row as wide as any guessed row that a miss anywhere above it
// could have shifted into it (a row more either way, for misses that part
// cancel out), a row the guess does not reach as wide as `full`.
function blurred(rows: number[], length: number, drift: number, full: number): number[] {
  const lo = Math.min(0, drift) - 1
  const hi = Math.max(0, drift) + 1

  return Array.from({ length }, (_, row) => {
    let used = 0
    for (let shift = lo; shift <= hi; shift++) {
      const from = row - shift
      used = Math.max(used, from < 0 ? 0 : (rows[from] ?? full))
    }

    return used
  })
}

// ---- a diff's rows, from its patch ------------------------------------------

function plural(n: number, word: string): string {
  return `${n} ${word}${n === 1 ? '' : 's'}`
}

// A file change's result as the terminal draws it: its summary line ("Added
// 4 lines, removed 4 lines"), then each hunk's lines, a removed or added one
// filled in red or green to where the coloured rows end, full where their
// colour is not known. A tab counts 8 columns: too wide a guess only keeps
// her further off.
function diffLayout(patch: readonly Hunk[], columns: number, grounds: Grounds | null): Laid {
  const right = columns - DIFF_RIGHT
  const lines = patch.flatMap(hunk => hunk.lines)
  const added = lines.filter(line => line.startsWith('+')).length
  const removed = lines.filter(line => line.startsWith('-')).length
  const rows = [DIFF_INDENT + width(`Added ${plural(added, 'line')}, removed ${plural(removed, 'line')}`)]
  const bands: (string | undefined)[] = [undefined]
  patch.forEach((hunk, i) => {
    if (i > 0) {
      rows.push(DIFF_INDENT + 3)
      bands.push(undefined)
    }
    const last = Math.max(hunk.oldStart + hunk.oldLines, hunk.newStart + hunk.newLines) - 1
    const code = DIFF_INDENT + 3 + String(Math.max(1, last)).length
    const room = Math.max(1, right - code)
    for (const line of hunk.lines) {
      const sign = line.startsWith('-') ? 'removed' : line.startsWith('+') ? 'added' : null
      const band = sign && grounds ? grounds[sign] : undefined
      let w = width(line.slice(1).replace(/\t/g, '        '))
      do {
        rows.push(sign && !grounds ? right : code + Math.min(w, room))
        bands.push(band)
        w -= room
      } while (w > 0)
    }
  })

  return { rows, bands, right }
}

// ---- where she stands -------------------------------------------------------

function hash(s: string): number {
  let h = 2166136261
  for (let i = 0; i < s.length; i++) {
    h = Math.imul(h ^ s.charCodeAt(i), 16777619)
  }

  return h >>> 0
}

// Her `rows` rows from `top` in runs of one ground (`bands`, a diff's red and
// green), top to bottom.
function runsOf(bands: readonly (string | undefined)[] | undefined, top: number, rows: number): Run[] {
  const runs: Run[] = []
  for (let row = 0; row < rows; row++) {
    const band = bands?.[top + row]
    const last = runs[runs.length - 1]
    if (last !== undefined && last.band === band) {
      last.to = row + 1
    } else {
      runs.push({ from: row, to: row + 1, band })
    }
  }

  return runs
}

// Rows a spot takes: her box, and her stand's row under it.
function tallOf(spot: Spot, box: Size): number {
  return box.rows + (spot.stand ? 1 : 0)
}

// How good a spot is to stand in: on her stand on words, on words, on her
// stand in the air.
function footing(spot: Spot): number {
  return spot.ground ? (spot.stand ? 2 : 1) : 0
}

// Every window of `box.rows` rows with nothing right of `from - GAP`, short
// of `right`, kept apart from one another, the best footing first, then the
// roomiest: on her stand where the row under her is clear as well, resting
// on a line of words that runs under the stand or else floating; straight on
// a line of words where that line is the row under her. Where no words are
// sure to be under her (`rules.canGround` false), floating on her stand alone.
// She walks the right end of the room, ROAM columns at most. Returned top to
// bottom.
function findSpots(rows: number[], right: number, box: Size, rules: Rules): Spot[] {
  const found: Spot[] = []
  const hi = right - EDGE - box.cols
  // The row under her is inside the message: words to stand on, or room for
  // the stand.
  for (let top = 0; top + box.rows < rows.length; top++) {
    if (!rules.fits(top)) {
      continue
    }
    let used = 0
    for (let r = top; r < top + box.rows; r++) {
      used = Math.max(used, rows[r] ?? 0)
    }
    const lo = Math.max(2, used + GAP)
    const below = rows[top + box.rows] ?? 0
    const clear = Math.max(lo, below + GAP)
    if (hi >= clear) {
      const onGround = rules.canGround ? Math.min(hi, (rows[top + box.rows + 1] ?? 0) - box.cols) : -1
      found.push(
        onGround >= clear
          ? { top, from: Math.max(clear, onGround - ROAM), to: onGround, stand: true, ground: true }
          : { top, from: Math.max(clear, hi - ROAM), to: hi, stand: true, ground: false },
      )
    }
    const onWords = Math.min(hi, below - box.cols)
    if (rules.canGround && onWords >= lo) {
      found.push({ top, from: Math.max(lo, onWords - ROAM), to: onWords, stand: false, ground: true })
    }
  }
  found.sort((a, b) => footing(b) - footing(a) || b.to - b.from - (a.to - a.from) || a.top - b.top)
  const spots: Spot[] = []
  for (const spot of found) {
    const isApart = (kept: Spot) =>
      kept.top + tallOf(kept, box) + SPOT_GAP <= spot.top || spot.top + tallOf(spot, box) + SPOT_GAP <= kept.top
    if (spots.every(isApart)) {
      spots.push(spot)
    }
  }

  return spots.sort((a, b) => a.top - b.top)
}

// The first rank ahead of the second, compared item by item.
function isAhead(a: number[], b: number[]): boolean {
  for (let i = 0; i < a.length; i++) {
    if ((a[i] ?? 0) !== (b[i] ?? 0)) {
      return (a[i] ?? 0) > (b[i] ?? 0)
    }
  }

  return false
}

// How many rows of a spot, her stand's too, are on screen.
function shownOf(rows: Rows | null | undefined, spot: Spot, box: Size): number {
  return rows
    ? Math.max(0, Math.min(rows.last, spot.top + tallOf(spot, box) - 1) - Math.max(rows.first, spot.top) + 1)
    : 0
}

function isSame(a: Spot, b: Spot): boolean {
  return a.top === b.top && a.from === b.from && a.to === b.to && a.stand === b.stand && a.ground === b.ground
}

// ---- the module's state -----------------------------------------------------

// What one load of the module keeps between drawings.
type Kami = {
  // The language the mod speaks here (languageOf), English until it is read.
  lang: Lang
  langLoad: Promise<Lang> | null
  // The settings this load was given, and the ones changed since, written to
  // their /config rows and drawn in the menu until the reload brings them.
  settings: Settings
  pending: Partial<Settings>
  // A menu press waits SAVE_MS for the next before it is written (saveSoon).
  saveTimer: { cancel: () => void } | null
  // What this load has written, which its reload brings; once it has written,
  // the reload is on its way, and a press is written at once: this load would
  // not live to the end of a wait.
  written: Partial<Settings>
  hasWritten: boolean
  // The last refusal to save, drawn under the menu's rows until the next press.
  saveError: string | null
  // The menu's element holding the keyboard (menuKey), null on Claude's own
  // ✕ or before a move is heard; and whether the Terminal row has nothing to press.
  menuFocus: string | null
  isTerminalIdle: boolean
  size: string
  sites: Map<string, Site>
  log: string[]
  isLogDirty: boolean
  seq: number
  screenTick: number
  // The row she stands in, and where in it.
  host: Host | null
  // Where she walks (./walk.ts): her box's left edge, in columns of the row,
  // and her top speed there in columns a second.
  walk: Walk
  speed: number
  seed: number
  // In block characters, the column of the last tree drawn for her host;
  // null when it has not drawn her since she moved in. A step into another
  // column asks for a redraw, again each second until it comes.
  drawnCell: number | null
  askedAt: number
  isOn: boolean
  hasWarned: boolean
  // Engine rows above our own tree's row 0 while we host, a kind of row
  // each: 1 when the engine draws the blank row above a message outside the
  // hook's tree. Learned; 0 on 2.1.329, where the blank row is inside the tree.
  treeOffset: Record<Kind, number>
  // Right margin of the text column and the extra rows below a message, as
  // learned from messages whose guess matched.
  fit: { margin: number; extra: number } | null
  // Each sprite read (assets/sprites/sextant-<height>.json), by its name.
  spriteLoads: Map<string, Promise<Sprite | null>>
  // The longest frame of each sprite read, in characters.
  longest: Map<string, number>
  picturesLoad?: Promise<boolean>
  // A diff's row colours under the theme, null where she does not know them.
  groundsLoad?: Promise<Grounds | null>
  // Claude's theme, read once a load and again by each drawing of the menu,
  // and the ground it draws on (groundOf), dark until it is read.
  themeLoad?: Promise<string>
  ground: Ground
  // Ticks of the clock in block characters, which time the asks for her next
  // window of the dance.
  frame: number
  // The clock, at the period of what she is doing (BLIT_TICK_MS, REST_MS,
  // IDLE_MS; SEXTANT_MS in block characters).
  clock: { ms: number; cancel: () => void } | null
  // When the last frame went while she walked, on the time `gapNow` keeps.
  lastBlit: number
  // The time: the wall clock's where the engine's clock is it; else (a
  // test's clock) the engine's, read once, moved on by each tick's period.
  isWallClock: boolean
  time: number
  timeLoad?: Promise<void>
  // How she is drawn now, as the last look found: what a tick does.
  isPicture: boolean
  root: string
  // Her pictures' size (1 or 2 times 168 x 192, by her height); the drawings'
  // rows read (assets/rows), kept for the packs around the one she dances
  // now; each pack asked for; her stand's rows at her height.
  scale: number
  frames: (CanvasRows | undefined)[]
  packs: Map<number, Promise<void>>
  stand: CanvasRows | undefined
  rowsLoad?: Promise<void>
  // What the last tree drawn for her host holds, and the frame last sent:
  // its drawing, her pixel and each strip's PNG.
  canvas: Canvas | null
  sent: { drawing: number; x: number; pngs: Map<string, string> } | null
  denies: number
  isRedrawing: boolean
  // TERM_PROGRAM and TERM, which word the fix when pictures are refused and
  // name the terminal in the menu; Windows Terminal (WT_SESSION), which has
  // no TERM_PROGRAM; pictures forced on (CLAUDE_CODE_FORCE_TERMINAL_IMAGES)
  // in a terminal not known to draw them.
  program: string | undefined
  term: string | undefined
  isWindowsTerminal: boolean
  isForced: boolean
  // A drawing said Claude is not in fullscreen mode, where she cannot dance.
  isClassic: boolean
  // A background session (claude --bg): she is drawn in sextants.
  isBackground: boolean
  // A swap was taken: the terminal draws her pictures.
  isDrawn: boolean
  // The engine's refusal when it draws her picture's alt, not the picture:
  // from then on she is drawn in sextants, and the person told once why.
  refusal: Refusal | null
  // While she walks in pictures, how far apart her frames go to Claude and
  // how long each takes to make (./pace.ts), for /dance and the log; whether
  // the last tick found her walking.
  pace: Pace
  wasWalking: boolean
  // The pulse beside her picture (./pulse.tsx): its posts heard while she
  // walked, since the last walk ended.
  pulses: number
  // The drawing she holds where the viewer asked for less motion (a Client's
  // `isMotionReduced`, posted as 'still') or looks elsewhere (its window
  // without the focus, posted as 'away'): she stands where she is, on it.
  // Null while she dances.
  still: number | null
  // She holds still only because the window has no focus.
  isAway: boolean
  // Where the log goes (KAMI_DANCE_LOG); none, it is kept in memory alone.
  logPath?: string
  // The props last handed to ./dancer.tsx, kept while the window and her
  // rows' grounds stay the same, and the window they hold.
  handed: { key: string; sprite: Sprite } | null
  window: { entry: string; first: number; length: number; total: number; fps: number } | null
  windowAskedAt: number
}

// A `$.ui.blit` answer: `deny` the engine's words, `fix` a code for some causes.
type Refusal = { deny?: string; fix?: string }

// Her picture as wide as her walk, as the tree for her spot draws it:
// `columns` cells across, `width` pixels, `pxPerCol` of them a column of her
// walk; cut into strips, each an Image of `rows` cells showing the canvas's
// pixel rows `y0` to `y1`.
type Strip = { key: string; y0: number; y1: number; rows: number; band: string | undefined }
type Canvas = {
  requestId: string
  spot: Spot
  columns: number
  width: number
  pxPerCol: number
  hasStand: boolean
  strips: Strip[]
  // Where her picture's rows go in the canvas past her pixel, and her stand's
  // top: off 0 and PICTURE_H where cells are the 1:2 she is drawn for.
  x0: number
  y0: number
  standY: number
}

// What a drawing tells about where it is.
type Drawing = {
  requestId: string
  viewport?: { columns: number; isFullscreen?: boolean }
  onScreen?: Rows | null
}

// How she is drawn in this terminal.
// `cell`: one cell's size in pixels as the terminal said it (pictures only).
type Look = { box: Size; sprite: Sprite | null; entry: string; root: string; cell?: CellPixels }
type CellPixels = { width: number; height: number }

// The elements her overlay is built of, as `$.ui.resolve(e)` gives them.
type Parts = Record<'Box' | 'Client' | 'Image' | 'Text', (props: never) => RenderNode | null | undefined>

function note(k: Kami, line: string) {
  k.log.push(line)
  if (k.log.length > 400) {
    k.log.splice(0, k.log.length - 400)
  }
  k.isLogDirty = true
}

// Whether the terminal may draw her picture, by its environment: kitty,
// Ghostty, iTerm2 (3.5 on, the engine asks it), herdr (which draws kitty
// pictures, though Claude may not send it any), tmux (which sets its own
// TERM_PROGRAM and TERM, hiding the terminal outside it: the engine asks tmux
// which that is, and passes pictures through where it can), or forced. Only
// the engine knows whether it really sends them: the first swap's answer says
// (`blitAnswered`), and a refusal turns her to sextants.
//
// Never in a background session (claude --bg, CLAUDE_CODE_SESSION_KIND=bg),
// forced or not: a viewer that attaches to it may get the byte stream from
// the middle of a picture's escape and print its base64 as text (2.1.334:
// 3 attaches in 16 did).
function seesPictures(k: Kami, [kitty, term, program, forced, kind, wt]: (string | undefined)[]): boolean {
  k.program = program || undefined
  k.term = term || undefined
  k.isWindowsTerminal = Boolean(wt)
  k.isBackground = kind?.trim() === 'bg'
  const isKnown =
    Boolean(kitty) ||
    (term ?? '').includes('kitty') ||
    term === 'xterm-ghostty' ||
    program === 'ghostty' ||
    program === 'iTerm.app' ||
    program === 'herdr' ||
    program === 'tmux'
  k.isForced = !isKnown && Boolean(forced)
  const yes = !k.isBackground && (isKnown || Boolean(forced))
  note(
    k,
    `pictures: ${yes} (TERM ${term ?? '-'}, TERM_PROGRAM ${program ?? '-'}, forced ${forced ?? '-'}, ` +
      `session ${kind ?? '-'})`,
  )

  return yes
}

function random(k: Kami, n: number): number {
  k.seed = (Math.imul(k.seed, 1103515245) + 12345) >>> 0

  return (k.seed >>> 8) % n
}

// The time now, as the ticks keep it.
function nowOf(k: Kami): number {
  return k.isWallClock ? Date.now() : k.time
}

// Reads the engine's clock once: the wall clock's, or one of its own.
function readClock($: EngineInterface, k: Kami): Promise<void> {
  k.timeLoad ??= $.clock.now().then(
    now => {
      k.isWallClock = Math.abs(now - Date.now()) < 60_000
      k.time = now
    },
    () => undefined,
  )

  return k.timeLoad
}

function pauseMs(k: Kami): number {
  return PAUSE_MIN_MS + random(k, PAUSE_SPREAD_MS)
}

// A new spot: she stands at its right end, dancing, then walks.
function startWalk(k: Kami, spot: Spot, now: number) {
  k.walk = { from: spot.to, to: spot.to, start: now, ms: 0, restUntil: now + pauseMs(k) }
}

// Keep her where she is when her spot's room changes, as far as it allows.
function keepWalk(k: Kami, spot: Spot, now: number) {
  const at = Math.min(spot.to, Math.max(spot.from, walkAt(k.walk, now)))
  k.walk = { from: at, to: at, start: now, ms: 0, restUntil: k.walk.restUntil }
}

// Once she has rested, a new place at least STRIDE columns off, walked to
// eased in and out at her speed; then a rest. With walking off she ends the
// walk she is in and stays.
function stepWalk(k: Kami, spot: Spot, now: number) {
  const walk = k.walk
  if (
    k.still !== null ||
    isWalking(walk, now) ||
    now < walk.restUntil ||
    (k.pending.walk ?? k.settings.walk) === 'off'
  ) {
    return
  }
  const at = Math.min(spot.to, Math.max(spot.from, walkAt(walk, now)))
  const here = Math.round(at)
  const left = Math.max(0, here - STRIDE - spot.from + 1)
  const right = Math.max(0, spot.to - (here + STRIDE) + 1)
  if (left + right === 0) {
    k.walk = { from: at, to: at, start: now, ms: 0, restUntil: now + pauseMs(k) }
    return
  }
  const pick = random(k, left + right)
  const to = pick < left ? spot.from + pick : here + STRIDE + pick - left
  const ms = walkMs(to - at, k.speed)
  k.walk = { from: at, to, start: now, ms, restUntil: now + ms + pauseMs(k) }
  // When, on the clock the ticks keep (the wall clock's, ms), for
  // tools/meter.py to measure her frames in.
  note(k, `walk ${at.toFixed(2)} -> ${to} at ${Math.round(now)} for ${Math.round(ms)} ms`)
}

function setShown($: EngineInterface, k: Kami, isOn: boolean) {
  if (isOn === k.isOn) {
    return
  }
  k.isOn = isOn
  k.host = null
  k.drawnCell = null
  $.ui.invalidate('ui.render')
}

// Takes each of `wanted` that differs from what is set: the menu draws it,
// and showing and hiding take it, at once. Answers whether one did.
function stage($: EngineInterface, k: Kami, wanted: Partial<Record<Field, string | undefined>>): boolean {
  const now: Settings = { ...k.settings, ...k.pending }
  let isChanged = false
  for (const { field } of SETTINGS) {
    const value = wanted[field]
    if (value !== undefined && value !== now[field]) {
      k.pending[field] = value
      isChanged = true
    }
  }
  if (!isChanged) {
    return false
  }
  if (wanted.show !== undefined) {
    setShown($, k, wanted.show !== 'off')
  }
  $.ui.invalidate('ui.render')

  return true
}

// Writes each setting taken and not yet written to the mod's /config row,
// which reloads the mod with it. Answers the first refusal, in words, the
// settings after it left unwritten and as they were; else undefined.
async function flush($: EngineInterface, k: Kami): Promise<string | undefined> {
  k.saveTimer?.cancel()
  k.saveTimer = null
  const changes: [Field, string][] = []
  for (const { field } of SETTINGS) {
    const value = k.pending[field]
    if (value !== undefined && value !== (k.written[field] ?? k.settings[field])) {
      changes.push([field, value])
      k.written[field] = value
    }
  }
  if (changes.length === 0) {
    return undefined
  }
  const rows = await $.config.list().catch(() => [])
  const keyOf = (field: Field): string | undefined =>
    rows.find(row => row.key === `${$.plugin.name}.${field}`)?.key ??
    rows.find(row => row.key.startsWith($.plugin.name) && row.key.endsWith(`.${field}`))?.key
  for (const [i, [field, value]] of changes.entries()) {
    const key = keyOf(field)
    const answer =
      key === undefined
        ? {
            deny: say(k, {
              en: 'Claude has no /config row for it. Restart Claude, or update the mod: claude plugin update kami-dance@kami-dance',
              vi: 'Claude không có dòng /config cho nó. Mở lại Claude, hoặc cập nhật mod: claude plugin update kami-dance@kami-dance',
            }),
          }
        : await $.config.set({ key, value })
    if (answer.deny !== undefined) {
      for (const [left] of changes.slice(i)) {
        delete k.pending[left]
        delete k.written[left]
      }
      setShown($, k, (k.pending.show ?? k.settings.show) !== 'off')
      $.ui.invalidate('ui.render')
      const label = SETTINGS.find(setting => setting.field === field)?.label[k.lang] ?? field
      note(k, `setting ${field}=${value} refused: ${answer.deny}`)

      if (/--settings/.test(answer.deny)) {
        return say(k, {
          en: `“${label}” is fixed for this session by claude --settings: change it there, or start Claude without it.`,
          vi: `“${label}” bị claude --settings giữ cố định trong phiên này: đổi ở đó, hoặc mở Claude không kèm nó.`,
        })
      }

      return say(k, { en: `Couldn't save “${label}”: ${answer.deny}`, vi: `Không lưu được “${label}”: ${answer.deny}` })
    }
    k.hasWritten = true
    note(k, `setting ${field}=${value}`)
  }

  return undefined
}

// The menu's focus, kept in the session (types/kami-dance.d.ts) over the
// reload a save brings.
const MENU_FOCUS = { plugin: 'kami-dance', key: 'menuFocus' } as const

// One row taller or shorter, from the menu; past the ends a toast says where
// they are.
function stepSize($: EngineInterface, k: Kami, by: number): void {
  const to = SIZES[SIZES.indexOf(k.pending.size ?? k.settings.size) + by]
  if (to === undefined) {
    const end =
      by < 0
        ? { en: '3 rows is the smallest.', vi: '3 dòng là thấp nhất.' }
        : { en: '15 rows is the tallest.', vi: '15 dòng là cao nhất.' }
    $.ui.toast(say(k, end), { timeoutMs: 4000 })
  } else {
    saveSoon($, k, { size: to })
  }
}

// The row of the menu an element of it sits in, -1 for none.
function rowOfKey(key: string | null): number {
  return key === null
    ? -1
    : SETTINGS.findIndex(setting =>
        setting.field === 'size' ? key === 'size-down' || key === 'size-up' : key.startsWith(`${setting.field}-`),
      )
}

// The one stop of a row: its set choice; the height's + (or its −, where the
// focus is there already).
function stopOf(k: Kami, setting: Setting): string {
  if (setting.field === 'size') {
    return k.menuFocus === 'size-down' ? 'size-down' : 'size-up'
  }

  return `${setting.field}-${k.pending[setting.field] ?? k.settings[setting.field]}`
}

// `/dance off`, `/dance 6`: taken and written at once, for the reply to say.
async function saveSettings(
  $: EngineInterface,
  k: Kami,
  wanted: Partial<Record<Field, string | undefined>>,
): Promise<string | undefined> {
  stage($, k, wanted)

  return flush($, k)
}

// A press in the menu: taken at once, and written SAVE_MS after the last of a
// run of presses, or at once where this load has written already. A refusal
// is said in a toast, and under the menu's rows until the next press.
function saveSoon($: EngineInterface, k: Kami, wanted: Partial<Record<Field, string>>): void {
  if (k.saveError !== null) {
    k.saveError = null
    $.ui.invalidate('ui.render')
  }
  if (!stage($, k, wanted)) {
    return
  }
  const write = async () => {
    const deny = await flush($, k)
    if (deny !== undefined) {
      k.saveError = deny
      $.ui.toast(deny, { timeoutMs: 8000 })
      $.ui.invalidate('ui.render')
    }
  }
  k.saveTimer?.cancel()
  k.saveTimer = null
  if (k.hasWritten) {
    void write()
  } else {
    k.saveTimer = $.clock.after(SAVE_MS, () => void write())
  }
}

// The engine draws a picture's alt where it sends the terminal no pictures:
// one it does not know draws them (herdr, unless forced), tmux without
// passthrough. Its refusal says so in words; tmux's carries a code.
function isAltRefusal(answer: Refusal): boolean {
  return answer.fix === 'tmux-passthrough' || /draws its alt/.test(answer.deny ?? '')
}

// What turns pictures on where the engine refused them, in the person's words:
// the commands one a line in the menu, quoted in a chat line (which Claude
// draws on one row, a newline turned to a mark).
function pictureFix(k: Kami, isLines: boolean): string {
  const refusal = k.refusal
  const deny = refusal?.deny ?? ''
  // The terminal that answered Claude's probe, where it is a multiplexer
  // (`XTVERSION tmux 3.4`): Claude runs inside it, whatever TERM_PROGRAM says.
  const inside = /XTVERSION (tmux|zellij|screen)/i.exec(deny)?.[1]?.toLowerCase()
  if (refusal?.fix === 'tmux-passthrough' || /\btmux does not know\b/i.test(deny) || inside === 'tmux') {
    // Claude Code's own steps (2.1.346): set both now, detach and attach, restart.
    const run = (and: string) =>
      isLines
        ? '\n  tmux set -g allow-passthrough on\n  tmux set -g focus-events on\n'
        : ` "tmux set -g allow-passthrough on" ${and} "tmux set -g focus-events on", `
    return say(k, {
      en:
        'In tmux, she is a picture where tmux runs in kitty 0.28 or later, Ghostty, or iTerm2 3.5 or later. ' +
        `There, run${run('and')}then detach and attach tmux again and restart Claude. To keep them, add both ` +
        'lines, without "tmux", to ~/.tmux.conf.',
      vi:
        'Trong tmux, cô là ảnh thật khi tmux chạy trong kitty 0.28 trở lên, Ghostty, hoặc iTerm2 3.5 trở lên. ' +
        `Khi đó, chạy${run('và')}rồi tách và gắn lại tmux (detach, attach) và mở lại Claude. Để giữ lâu dài, ` +
        'thêm hai dòng đó, bỏ chữ "tmux", vào ~/.tmux.conf.',
    })
  }
  if (inside !== undefined) {
    return say(k, {
      en: `Claude is running inside ${inside}, which passes it no pictures: block characters are what she can be here.`,
      vi: `Claude đang chạy trong ${inside}, nơi không chuyển ảnh ra ngoài: ở đây cô chỉ có thể là ký tự khối.`,
    })
  }
  if (k.program === 'herdr') {
    return say(k, {
      en:
        'Claude doesn\'t know yet that herdr draws pictures: add the line ' +
        '"export CLAUDE_CODE_FORCE_TERMINAL_IMAGES=1" to ~/.zshrc or ~/.bashrc, then start Claude from a new herdr tab.',
      vi:
        'Claude chưa nhận ra herdr vẽ được ảnh: thêm dòng "export CLAUDE_CODE_FORCE_TERMINAL_IMAGES=1" vào ' +
        '~/.zshrc hoặc ~/.bashrc, rồi mở Claude từ một tab herdr mới.',
    })
  }

  // Claude's reason, without the words for what it does instead (it draws
  // the picture's alt), which name its own element.
  const reason = (deny || '?').replace(/^the Image draws its alt here:\s*/i, '')
  if (k.program === 'iTerm.app') {
    return say(k, {
      en: `In iTerm2, Claude draws pictures from version 3.5 on: update iTerm2, then restart Claude. Claude says: ${reason}`,
      vi: `Trong iTerm2, Claude vẽ ảnh từ bản 3.5: cập nhật iTerm2 rồi mở lại Claude. Claude trả lời: ${reason}`,
    })
  }

  return say(k, { en: `Claude says: ${reason}`, vi: `Claude trả lời: ${reason}` })
}

// The engine drew her picture's alt: from now on she is drawn in sextants,
// her spots found again for that box, and the person told once, in the
// chat, what turns pictures on.
function refusePictures($: EngineInterface, k: Kami, answer: Refusal) {
  if (k.refusal !== null) {
    return
  }
  k.refusal = answer
  k.picturesLoad = Promise.resolve(false)
  k.isRedrawing = false
  k.denies = 0
  k.host = null
  k.drawnCell = null
  k.canvas = null
  k.sent = null
  for (const site of k.sites.values()) {
    site.spots = undefined
  }
  note(k, `pictures refused, sextants instead: ${answer.deny ?? '-'}${answer.fix ? ` (${answer.fix})` : ''}`)
  $.ui.log(
    say(k, {
      en: `Claude doesn't draw pictures here, so she is drawn in block characters. ${pictureFix(k, false)}`,
      vi: `Claude không vẽ ảnh ở đây, nên cô được vẽ bằng ký tự khối. ${pictureFix(k, false)}`,
    }),
  )
  $.ui.invalidate('ui.render')
}

function blitAnswered($: EngineInterface, k: Kami, answer: Refusal) {
  if (answer.deny === undefined) {
    k.denies = 0
    if (!k.isDrawn) {
      k.isDrawn = true
      $.ui.invalidate('ui.render')
    }
    return
  }
  if (isAltRefusal(answer)) {
    refusePictures($, k, answer)
    return
  }
  k.denies += 1
  if (k.denies === 1 || k.denies === DENIES_BEFORE_REDRAW) {
    note(k, `blit denied (${k.denies}): ${answer.deny}`)
  }
  if (k.denies >= DENIES_BEFORE_REDRAW && !k.isRedrawing) {
    k.isRedrawing = true
    note(k, 'swapping frames by redraws instead')
  }
}

// A sprite, read once: assets/sprites/sextant-<height>.json, which
// tools/blocks.py builds.
function spriteOf($: EngineInterface, k: Kami, entry: string): Promise<Sprite | null> {
  let load = k.spriteLoads.get(entry)
  if (load === undefined) {
    load = $.fs.read(`${$.plugin.root}/assets/sprites/${entry}.json`).then(
      text => {
        const sprite = JSON.parse(text) as Sprite
        const longest = Math.max(1, ...sprite.frames.map(frame => frame.length))
        k.longest.set(entry, longest)
        note(k, `sprite ${entry}: ${sprite.cols}x${sprite.rows}, ${sprite.frames.length} frames, longest ${longest}`)

        return sprite
      },
      (err: unknown) => {
        note(k, `sprite ${entry} load failed: ${String(err)}`)

        return null
      },
    )
    k.spriteLoads.set(entry, load)
  }

  return load
}

// The frame every host shows now, as ./dancer.tsx counts it.
function frameNow(fps: number, total: number): number {
  return Math.floor((Date.now() * fps) / 1000) % total
}

// The message's rows as laid out, when the guess matches the engine's count;
// else, missing it by DRIFT rows at most, the rows blurred over the miss.
function messageRows(k: Kami, site: Site, laidOut: number): Laid | null {
  const tries: { margin: number; extra: number }[] = []
  if (k.fit) {
    tries.push(k.fit)
  }
  for (const extra of [0, 1, -1]) {
    for (const margin of [0, 1, 2, 3, 4]) {
      tries.push({ margin, extra })
    }
  }
  for (const t of tries) {
    const rows = layout(site.key, site.columns, t.margin)
    if (rows === null) {
      return null
    }
    if (rows.length + t.extra === laidOut) {
      if (k.fit?.margin !== t.margin || k.fit?.extra !== t.extra) {
        note(k, `fit: margin ${t.margin}, extra ${t.extra}`)
      }
      k.fit = t
      // extra -1: the engine draws no blank row above; drop ours.
      return { rows: t.extra < 0 ? rows.slice(1) : rows, bands: [], right: site.columns }
    }
  }
  const t = k.fit ?? { margin: 0, extra: 0 }
  const rows = layout(site.key, site.columns, t.margin)
  const drift = rows === null ? Infinity : laidOut - (rows.length + t.extra)
  if (rows === null || Math.abs(drift) > DRIFT) {
    return null
  }
  const guessed = t.extra < 0 ? rows.slice(1) : rows
  note(k, `${site.id.slice(0, 8)} guess ${guessed.length} misses laid ${laidOut} by ${drift}: loose`)

  return { rows: blurred(guessed, laidOut, drift, site.columns), bands: [], right: site.columns, isLoose: true }
}

// She stays while any row of her spot is on screen. Else the spot to take,
// in any row: one wholly in view before one cut by the screen's edge, the
// best footing, the most of it shown, then the lowest, the last to scroll
// away.
function pickHost(k: Kami, box: Size): Host | null {
  const current = k.host === null ? undefined : k.sites.get(k.host.id)
  const kept = k.host?.spot
  if (current && kept && current.spots?.some(spot => isSame(spot, kept)) && shownOf(current.onScreen, kept, box) > 0) {
    return k.host
  }
  let best: { rank: number[]; host: Host } | null = null
  for (const site of k.sites.values()) {
    for (const spot of site.spots ?? []) {
      const shown = shownOf(site.onScreen, spot, box)
      if (shown === 0) {
        continue
      }
      const rank = [shown === tallOf(spot, box) ? 1 : 0, footing(spot), shown, site.seq, spot.top]
      if (best === null || isAhead(rank, best.rank)) {
        best = { rank, host: { id: site.id, spot } }
      }
    }
  }

  return best?.host ?? null
}

// Whether this terminal draws real pictures (kitty, Ghostty, or forced), in
// a session that is not in the background.
function terminalSeesPictures($: EngineInterface, k: Kami): Promise<boolean> {
  k.picturesLoad ??= Promise.all([
    $.env.get('KITTY_WINDOW_ID'),
    $.env.get('TERM'),
    $.env.get('TERM_PROGRAM'),
    $.env.get('CLAUDE_CODE_FORCE_TERMINAL_IMAGES'),
    $.env.get('CLAUDE_CODE_SESSION_KIND'),
    $.env.get('WT_SESSION'),
  ]).then(
    values => seesPictures(k, values),
    () => false,
  )

  return k.picturesLoad
}

// Whether she is drawn as a real picture: where the terminal draws one,
// unless the person turned pictures off.
async function picturesOf($: EngineInterface, k: Kami): Promise<boolean> {
  return k.settings.pictures !== 'off' && (await terminalSeesPictures($, k))
}

// Claude's theme (`auto` where it says none), and from it her colour's
// ground: a change redraws her stand and the menu.
async function themeOf($: EngineInterface, k: Kami): Promise<string> {
  const theme = await $.config.list().then(
    rows => String(rows.find(row => row.key === 'theme')?.value ?? 'auto'),
    () => 'auto',
  )
  const ground = groundOf(theme)
  if (ground !== k.ground) {
    k.ground = ground
    $.ui.invalidate('ui.render')
  }

  return theme
}

// Whether she can be drawn in this terminal, and how; starts her clock.
async function lookFor($: EngineInterface, k: Kami, viewport: Drawing['viewport']): Promise<Look | null> {
  if (viewport?.isFullscreen === false) {
    k.isClassic = true
    if (!k.hasWarned) {
      k.hasWarned = true
      await languageOf($, k)
      $.ui.toast(
        say(k, {
          en: 'She only dances in fullscreen mode. Type /tui fullscreen to turn it on.',
          vi: 'Cô bé chỉ nhảy ở chế độ toàn màn hình. Gõ /tui fullscreen để bật.',
        }),
        { timeoutMs: 8000 },
      )
      note(k, 'not fullscreen')
    }

    return null
  }
  await (k.themeLoad ??= themeOf($, k))
  const isPicture = await picturesOf($, k)
  const root = $.plugin.root
  const tall = Number(k.size) || 4
  let sprite: Sprite | null = null
  let entry = `${STYLE}-${k.size}`
  if (!isPicture) {
    sprite = await spriteOf($, k, entry)
    if (sprite === null) {
      entry = `${STYLE}-4`
      sprite = await spriteOf($, k, entry)
    }
  }
  const box: Size | null = isPicture ? { cols: Math.max(1, Math.round(tall * 2 * PICTURE_ASPECT)), rows: tall } : sprite
  if (box === null || (viewport?.columns ?? 0) < box.cols + 10) {
    return null
  }
  await readClock($, k)
  k.isPicture = isPicture
  k.root = root
  // In pixels at 1x, so at 2x she walks as fast, two of its pixels a frame.
  k.speed = isPicture ? pictureSpeed(PICTURE_W / box.cols, PICTURE_SPEED_CAP) : SEXTANT_SPEED
  if (isPicture) {
    k.scale = tall >= SHARP_FROM ? 2 : 1
    await loadRows($, k, tall)
  }
  runClock($, k)
  const cell = isPicture ? await cellPixelsOf($) : undefined

  return { box, sprite, entry, root, cell }
}

// One cell's size in pixels as the terminal last said it; none where it did
// not say (as in tmux), or said nothing usable. Read while drawing, so a new
// size (a font change) draws her again.
async function cellPixelsOf($: EngineInterface): Promise<CellPixels | undefined> {
  const read = await $.state.get({ plugin: 'engine', key: 'cellPixels' }).catch(() => undefined)
  const cell = read?.value

  return cell !== undefined && cell.width > 0 && cell.height > 0 ? { width: cell.width, height: cell.height } : undefined
}

// The clock at the period of what she does now: BLIT_TICK_MS while she walks
// in pictures, a look each REST_MS for her next drawing while she
// dances in place, SEXTANT_MS in block characters, IDLE_MS with no one to
// draw.
function runClock($: EngineInterface, k: Kami) {
  const now = nowOf(k)
  const ms =
    k.host === null || !k.isOn
      ? IDLE_MS
      : k.still !== null
        ? IDLE_MS
        : !k.isPicture
          ? SEXTANT_MS
          : isWalking(k.walk, now) || now >= k.walk.restUntil
            ? BLIT_TICK_MS
            : REST_MS
  if (k.clock?.ms === ms) {
    return
  }
  k.clock?.cancel()
  const timer = $.clock.every(ms, () => tick($, k))
  k.clock = { ms, cancel: () => timer.cancel() }
}

function tick($: EngineInterface, k: Kami) {
  k.time += k.clock?.ms ?? 0
  const now = nowOf(k)
  const here = k.host
  if (here !== null && k.isOn) {
    stepWalk(k, here.spot, now)
    if (k.isPicture) {
      pictureTick($, k, here, now)
    } else {
      sextantTick($, k, now)
    }
  }
  const isWalkingNow = here !== null && k.isOn && isWalking(k.walk, now)
  if (k.wasWalking && !isWalkingNow) {
    walkEnded($, k)
  }
  k.wasWalking = isWalkingNow
  runClock($, k)
}

// A walk is over: its pace to the log, and to the menu where it is open.
function walkEnded($: EngineInterface, k: Kami) {
  if (k.pace.last === null) {
    return
  }
  paceStopped(k.pace)
  const report = paceReport(k.pace)
  if (report !== null) {
    note(
      k,
      `pace ${report.perSecond}/s, gap p99 ${report.gapP99} ms, make p50 ${report.makeP50} p99 ${report.makeP99} ms, ` +
        `pulses ${k.pulses}`,
    )
  }
  k.pulses = 0
  void $.ui.panes().then(
    panes => {
      if (panes.some(pane => pane.id === SETTINGS_PANE)) {
        $.ui.invalidate('ui.render')
      }
    },
    () => undefined,
  )
}

// Milliseconds, as finely as the runtime tells them.
const HI_RES = (globalThis as { performance?: { now(): number } }).performance
function msNow(): number {
  return HI_RES === undefined ? Date.now() : HI_RES.now()
}

// The time the gap between frames is kept on: the finest clock where the
// ticks keep the wall clock's time, else (a test's clock) theirs.
function gapNow(k: Kami): number {
  return k.isWallClock ? msNow() : k.time
}

// In block characters: a step into another column moves her box, on a
// redraw; near the end of the window of the dance she was handed, a redraw
// hands her the next one (asked again each half second until it is drawn).
function sextantTick($: EngineInterface, k: Kami, now: number) {
  k.frame += 1
  if (Math.round(walkAt(k.walk, now)) !== k.drawnCell) {
    if (now - k.askedAt >= 1000) {
      k.askedAt = now
      $.ui.invalidate('ui.render')
    }
    return
  }
  const w = k.window
  if (w && k.still === null && w.length < w.total && k.frame - k.windowAskedAt >= 6) {
    const into = (frameNow(w.fps, w.total) - w.first + w.total) % w.total
    if (into >= w.length - WINDOW_SLACK) {
      k.windowAskedAt = k.frame
      $.ui.invalidate('ui.render')
    }
  }
}

// Her drawing at `now`: 60 a second.
function drawingAt(now: number): number {
  return Math.floor((now * PICTURE_FPS) / 1000) % PICTURE_FRAMES
}

// The drawing she shows at `now`: the one she holds, where the viewer asked
// for less motion.
function drawingOf(k: Kami, now: number): number {
  return k.still ?? drawingAt(now)
}

// The viewer asked for less motion or left the window, or neither holds any
// more (a Client's post): she ends her walk where she is and holds the drawing
// she shows, or dances on. A tab nobody sees costs as much as the one in view
// otherwise: Claude and a multiplexer go through every frame of each.
function holdStill($: EngineInterface, k: Kami, rest: 'still' | 'away' | 'moving') {
  const isStill = rest !== 'moving'
  k.isAway = rest === 'away'
  if (isStill === (k.still !== null)) {
    return
  }
  const now = nowOf(k)
  k.still = isStill ? drawingAt(now) : null
  if (isStill && k.host !== null) {
    keepWalk(k, k.host.spot, now)
  }
  note(k, isStill ? `${k.isAway ? 'window not in focus' : 'motion reduced'}: she holds drawing ${k.still}` : 'motion back')
  runClock($, k)
  $.ui.invalidate('ui.render')
}

// Her pixel in the canvas at `now`.
function xOf(c: Canvas, walk: Walk, now: number): number {
  const at = Math.min(c.spot.to, Math.max(c.spot.from, walkAt(walk, now)))

  return Math.round((at - c.spot.from) * c.pxPerCol)
}

function fromBase64(base64: string): Uint8Array {
  return (Uint8Array as unknown as { fromBase64(text: string): Uint8Array }).fromBase64(base64)
}

function toBase64(bytes: Uint8Array): string {
  return (bytes as unknown as { toBase64(): string }).toBase64()
}

function fileOf($: EngineInterface, scale: number, name: string): Promise<Uint8Array> {
  return $.fs
    .read(`${$.plugin.root}/assets/rows/${scale}x/${name}.bin`, { as: 'bytes' })
    .then(read => fromBase64((read as { base64: string }).base64))
}

const PACKS = Math.ceil(PICTURE_FRAMES / PICTURE_PACK)

// Asks for the pack (a sixth of a second of the dance) holding her drawing
// at `now` and the two after, so each drawing is there before its turn, and
// lets go of the rows of every other but the last, so she keeps a few packs
// in memory. A pack that could not be read is not asked again until let go.
// Resolves once the pack she dances now is read (or could not be).
function keepRows($: EngineInterface, k: Kami, now: number): Promise<void> {
  const pack = Math.floor(drawingOf(k, now) / PICTURE_PACK)
  const wanted = [pack, (pack + 1) % PACKS, (pack + 2) % PACKS]
  const kept = new Set([...wanted, (pack + PACKS - 1) % PACKS])
  for (const n of k.packs.keys()) {
    if (!kept.has(n)) {
      k.packs.delete(n)
      k.frames.fill(undefined, n * PICTURE_PACK, (n + 1) * PICTURE_PACK)
    }
  }
  for (const n of wanted) {
    if (!k.packs.has(n)) {
      const scale = k.scale
      const read = fileOf($, scale, `p${String(n).padStart(4, '0')}`).then(
        bytes => {
          if (k.packs.has(n) && k.scale === scale) {
            parsePack(bytes).forEach((rows, i) => {
              k.frames[n * PICTURE_PACK + i] = rows
            })
          }
        },
        (err: unknown) => {
          note(k, `p${n} rows: ${String(err)}`)
        },
      )
      k.packs.set(n, read)
    }
  }

  return k.packs.get(pack) ?? Promise.resolve()
}

// Reads her stand at this height and the pack of drawings she dances now.
function loadRows($: EngineInterface, k: Kami, tall: number): Promise<void> {
  k.rowsLoad ??= (async () => {
    k.stand = await fileOf($, k.scale, `stand-${tall}`)
      .then(parseRows)
      .catch((err: unknown) => {
        note(k, `stand-${tall} rows: ${String(err)}`)
        return undefined
      })
    await keepRows($, k, nowOf(k))
  })()

  return k.rowsLoad
}

// A strip of the frame with her drawing `drawing` at pixel `x`, as PNG bytes
// in base64: the last sent where that is the same frame; a clear pixel until
// her rows are read. A drawing not read yet is stood in for by the last sent.
function stripPng(k: Kami, c: Canvas, strip: Strip, drawing: number, x: number): string {
  const sent = k.sent
  if (sent !== null && sent.drawing === drawing && sent.x === x) {
    const kept = sent.pngs.get(strip.key)
    if (kept !== undefined) {
      return kept
    }
  }
  const rows = k.frames[drawing] ?? (sent === null ? undefined : k.frames[sent.drawing]) ?? k.frames.find(Boolean)
  if (rows === undefined) {
    return CLEAR_PNG
  }
  const layers: Layer[] = [{ rows, x: x + c.x0, y: c.y0 }]
  if (c.hasStand && k.stand !== undefined) {
    layers.push({ rows: k.stand, x: x + c.x0, y: c.standY })
  }
  const data = toBase64(png(c.width, strip.y0, strip.y1, layers))
  if (sent === null || sent.drawing !== drawing || sent.x !== x) {
    k.sent = { drawing, x, pngs: new Map() }
  }
  k.sent?.pngs.set(strip.key, data)

  return data
}

// In pictures: while she walks a frame every tick, each strip swapped, so the
// terminal has a fresh one at each of its frames; while she dances in place,
// one when her drawing changes. Nothing until the tree for her spot is drawn.
function pictureTick($: EngineInterface, k: Kami, here: Host, now: number) {
  const c = k.canvas
  if (c === null || c.requestId !== here.id || !isSame(c.spot, here.spot)) {
    return
  }
  void keepRows($, k, now)
  if (k.isRedrawing) {
    if (now - k.askedAt >= 100) {
      k.askedAt = now
      $.ui.invalidate('ui.render')
    }
    return
  }
  const drawing = drawingOf(k, now)
  const x = xOf(c, k.walk, now)
  const isWalkingNow = isWalking(k.walk, now)
  if (!isWalkingNow && k.sent?.drawing === drawing && k.sent.x === x) {
    return
  }
  if (isWalkingNow) {
    const at = gapNow(k)
    if (at - k.lastBlit < BLIT_GAP_MS) {
      return
    }
    k.lastBlit = at
  }
  const t0 = msNow()
  for (const strip of c.strips) {
    const source = { png: stripPng(k, c, strip, drawing, x) }
    void $.ui.blit({ requestId: here.id, key: strip.key, source, columns: c.columns, rows: strip.rows }).then(
      answer => blitAnswered($, k, answer),
      (err: unknown) => blitAnswered($, k, { deny: String(err) }),
    )
  }
  if (isWalkingNow) {
    const t1 = msNow()
    paced(k.pace, t1, t1 - t0)
  }
}

// Keeps the row's site up to date with what it shows and where it is, picks
// her host, and answers whether she stands in this row.
function visit(
  $: EngineInterface,
  k: Kami,
  kind: Kind,
  key: string,
  at: Drawing,
  look: Look,
  guess: (site: Site, laidOut: number) => Laid | null,
): { site: Site; spot: Spot } | null {
  const { box } = look
  const id = at.requestId
  const columns = at.viewport?.columns ?? 0
  let site = k.sites.get(id)
  if (site === undefined) {
    k.seq += 1
    site = { id, kind, seq: k.seq, key: '', columns: 0, onScreen: undefined, onScreenAt: 0, drewTree: false }
    k.sites.set(id, site)
  }
  if (site.key !== key || site.columns !== columns) {
    site.key = key
    site.columns = columns
    site.laidOut = undefined
    site.spots = undefined
  }

  const seen = at.onScreen
  const offset = k.treeOffset[kind]
  if (seen === null) {
    site.onScreen = null
    site.onScreenAt = ++k.screenTick
  } else if (seen !== undefined) {
    if (site.drewTree && site.laidOut !== undefined && seen.of !== site.laidOut - offset) {
      const learned = Math.min(1, Math.max(0, site.laidOut - seen.of))
      if (learned !== offset) {
        note(k, `${kind} treeOffset ${offset} -> ${learned} (laid out ${site.laidOut}, tree ${seen.of})`)
        k.treeOffset[kind] = learned
        $.ui.invalidate('ui.render')
      }
    }
    const shift = site.drewTree ? k.treeOffset[kind] : 0
    site.onScreen = { first: seen.first + shift, last: seen.last + shift, of: seen.of + shift }
    site.onScreenAt = ++k.screenTick
    site.laidOut ??= seen.of + shift
  }

  if (site.spots === undefined && site.laidOut !== undefined) {
    const laid = guess(site, site.laidOut)
    // A picture over a diff's coloured rows is drawn a strip a run of one
    // colour: STRIPS at most.
    const isPicture = look.sprite === null
    const rules: Rules = {
      canGround: laid?.isLoose !== true,
      fits: top => !isPicture || runsOf(laid?.bands, top, box.rows).length <= STRIPS,
    }
    site.spots = laid === null ? [] : findSpots(laid.rows, laid.right, box, rules)
    site.bands = laid?.bands
    const spots = site.spots.map(
      spot => `${spot.top},${spot.from}-${spot.to}${spot.stand ? '+stand' : ''}${spot.ground ? '+ground' : ''}`,
    )
    note(
      k,
      `#${site.seq} ${kind} ${id.slice(0, 8)} cols ${columns} laid ${site.laidOut} ` +
        `guess ${laid?.rows.length ?? 'none'}${laid?.isLoose ? ' loose' : ''} spots ${spots.join(' ') || 'none'}`,
    )
  }

  const nextHost = pickHost(k, box)
  const where = (h: Host | null): string =>
    h ? `${h.id.slice(0, 8)}@${h.spot.top}:${h.spot.from}-${h.spot.to}${h.spot.stand ? '+stand' : ''}` : 'none'
  if (where(nextHost) !== where(k.host)) {
    note(k, `host ${where(k.host)} -> ${where(nextHost)}`)
    if (nextHost !== null) {
      if (k.host?.id === nextHost.id && k.host.spot.top === nextHost.spot.top) {
        keepWalk(k, nextHost.spot, nowOf(k))
      } else {
        k.seed = (hash(nextHost.id) ^ nextHost.spot.top) >>> 0 || 1
        startWalk(k, nextHost.spot, nowOf(k))
      }
    }
    k.host = nextHost
    k.drawnCell = null
    $.ui.invalidate('ui.render')
    runClock($, k)
  }

  const here = k.host
  if (here?.id !== id) {
    site.drewTree = false

    return null
  }
  site.drewTree = true

  return { site, spot: here.spot }
}

// Her canvas in pixels: as wide as her walk, a column `pxPerCol` pixels,
// and `yOf` the pixel row each of her rows starts at.
type Fit = {
  pxPerCol: number
  width: number
  yOf: (row: number) => number
  x0: number
  y0: number
  standY: number
}

// Her canvas for the cells she is drawn for (1:2, PICTURE_ASPECT): her
// picture fills her box, her stand's rows the row under it.
function drawnFor(k: Kami, box: Size, walk: number, pictureW: number, pictureH: number): Fit {
  const pxPerCol = pictureW / box.cols
  const standPx = k.stand?.height ?? Math.round(pictureH / box.rows)

  return {
    pxPerCol,
    width: Math.round(walk * pxPerCol) + pictureW + 2 * PICTURE_PAD,
    yOf: row => (row < box.rows ? Math.round((row * pictureH) / box.rows) : pictureH + (row > box.rows ? standPx : 0)),
    x0: 0,
    y0: 0,
    standY: pictureH,
  }
}

// Her canvas for the terminal's own cells, each strip the shape of its box.
// Claude places a picture by Unicode placeholders (kitty's `U=1`), and the
// terminal fits such a picture into its cells keeping its shape, centred
// (Ghostty 1.4.0, src/terminal/kitty/graphics_unicode.zig): a strip of
// another shape than its box leaves the box's ground showing above and below
// it, a line across her where a diff's rows change colour. Her columns and
// rows are as many pixels as the cell's sides in proportion, at least her
// picture's in her box; she stands on its bottom, centred across it.
function fitCells(cell: CellPixels, box: Size, walk: number, span: number, pictureW: number, pictureH: number): Fit {
  const ratio = cell.height / cell.width
  const herW = pictureW + 2 * PICTURE_PAD
  const pxPerCol = Math.max(herW / box.cols, pictureH / box.rows / ratio)
  const pxPerRow = pxPerCol * ratio
  const x0 = Math.floor((box.cols * pxPerCol - herW) / 2)
  const standY = Math.round(box.rows * pxPerRow)

  return {
    pxPerCol,
    width: Math.max(Math.round(span * pxPerCol), Math.round(walk * pxPerCol) + x0 + herW),
    yOf: row => Math.round(row * pxPerRow),
    x0,
    y0: standY - pictureH,
    standY,
  }
}

// Her stand, `cols` cells wide: a row of thin bars under her middle, in the
// chat and under her in the menu.
function standBars(cols: number): string {
  const barWidth = Math.max(3, Math.round(cols * 0.6))
  const barLeft = Math.floor((cols - barWidth) / 2)

  return ' '.repeat(barLeft) + '▔'.repeat(barWidth) + ' '.repeat(Math.max(0, cols - barLeft - barWidth))
}

// Her box laid over the row: the dancer, and her stand under her. Her empty
// cells take the colour of the row under them, if it has one.
function overlay(k: Kami, parts: Parts, look: Look, site: Site, spot: Spot): RenderNode {
  const { Box, Client, Image, Text } = parts as unknown as Record<
    keyof Parts,
    (props: Record<string, unknown>) => RenderNode
  >
  const { box, sprite, entry } = look
  const bandOf = (row: number): string | undefined => site.bands?.[spot.top + row]
  const tall = tallOf(spot, box)
  const laid = site.laidOut ?? spot.top + tall
  const span = spot.to - spot.from + box.cols
  // The box of her whole walk, in the row's flow after the engine's drawing,
  // `laid` rows tall: pulled up to her top row, and the rows she takes given
  // back under her. It writes every cell of the walk (her picture's, or room
  // either side of her as spaces on the row's ground), so a step leaves
  // nothing of her behind: the terminal does not wipe what a box in the flow
  // drew where it no longer is, as it does for an absolute one.
  const place = (children: (RenderNode | null)[]) => (
    <Box
      key="spot"
      flexDirection="row"
      flexShrink={0}
      alignSelf="flex-start"
      width={span}
      height={tall}
      marginTop={spot.top - laid}
      marginBottom={laid - spot.top - tall}
      marginLeft={spot.from}
    >
      {children}
    </Box>
  )

  if (sprite === null) {
    // Her picture as wide as her walk, she and her stand at her pixel in it;
    // a strip a run of rows of one ground (a diff's red and green), each a
    // box of that ground holding the canvas's pixel rows for it, so the clear
    // pixels show the row's colour, not the terminal's.
    const pictureW = PICTURE_W * k.scale
    const pictureH = PICTURE_H * k.scale
    const { pxPerCol, width, yOf, x0, y0, standY } = look.cell
      ? fitCells(look.cell, box, spot.to - spot.from, span, pictureW, pictureH)
      : drawnFor(k, box, spot.to - spot.from, pictureW, pictureH)
    const strips = runsOf(site.bands, spot.top, tall).map((run, i) => ({
      key: i === 0 ? 'dancer' : `dancer-${i}`,
      y0: yOf(run.from),
      y1: yOf(run.to),
      rows: run.to - run.from,
      band: run.band,
    }))
    const c: Canvas = {
      requestId: site.id,
      spot,
      columns: span,
      width,
      pxPerCol,
      hasStand: spot.stand,
      strips,
      x0,
      y0,
      standY,
    }
    k.canvas = c
    const now = nowOf(k)
    const drawing = drawingOf(k, now)
    const x = xOf(c, k.walk, now)
    const image = (strip: Strip) => (
      <Image key={strip.key} source={{ png: stripPng(k, c, strip, drawing, x) }} columns={span} rows={strip.rows} alt=" " />
    )
    // No room of its own (it draws nothing): the frames' pulse.
    const pulse = <Client key="pulse" module="./pulse.tsx" props={{}} />
    const only = strips[0]
    if (strips.length === 1 && only !== undefined && only.band === undefined) {
      return place([image(only), pulse])
    }

    return place([
      <Box key="strips" flexDirection="column" width={span} height={tall} flexShrink={0}>
        {strips.map(strip => (
          <Box key={`ground-${strip.key}`} width={span} height={strip.rows} flexShrink={0} backgroundColor={strip.band}>
            {image(strip)}
          </Box>
        ))}
      </Box>,
      pulse,
    ])
  }

  // In block characters her box steps whole columns, on a redraw.
  const cell = Math.min(spot.to, Math.max(spot.from, Math.round(walkAt(k.walk, nowOf(k)))))
  k.drawnCell = cell
  k.askedAt = -Infinity
  const grounds = Array.from({ length: box.rows }, (_, row) => bandOf(row) ?? null)
  const hasGrounds = grounds.some(ground => ground !== null)
  // The window of the dance: kept while WINDOW_SLACK frames of it are left.
  const total = sprite.frames.length
  const length = Math.min(total, Math.max(WINDOW_SLACK * 2, Math.floor(WINDOW_CHARS / (k.longest.get(entry) ?? 1))))
  const now = frameNow(sprite.fps, total)
  const w = k.window
  const isKept =
    w !== null &&
    w.entry === entry &&
    (length === total || k.still !== null || (now - w.first + total) % total < w.length - WINDOW_SLACK)
  const first = length === total ? 0 : isKept && w ? w.first : now
  k.window = { entry, first, length, total, fps: sprite.fps }
  const key = `${entry}|${first}|${length}|${hasGrounds ? grounds.join(',') : ''}`
  if (k.handed?.key !== key) {
    const frames = length === total ? sprite.frames : Array.from({ length }, (_, i) => sprite.frames[(first + i) % total] ?? '')
    k.handed = { key, sprite: { ...sprite, frames, first, total, ...(hasGrounds ? { grounds } : {}) } }
  }
  const dancer = <Client key="dancer" module="./dancer.tsx" props={k.handed.sprite} width={box.cols} height={box.rows} />
  const stand = !spot.stand ? null : (
    <Text key="stand" color={ACCENTS[k.ground]} backgroundColor={bandOf(box.rows)}>
      {standBars(box.cols)}
    </Text>
  )
  const room = (key: string, width: number) =>
    width <= 0 ? null : (
      <Box key={key} flexDirection="column" width={width} height={tall} flexShrink={0}>
        {Array.from({ length: tall }, (_, row) => (
          <Text backgroundColor={bandOf(row)}>{' '.repeat(width)}</Text>
        ))}
      </Box>
    )

  return place([
    room('before', cell - spot.from),
    <Box key="her" flexDirection="column" width={box.cols} height={tall} flexShrink={0}>
      {dancer}
      {stand}
    </Box>,
    room('after', spot.to - cell),
  ])
}

// The engine's drawing with her box over it. The drawing is keyed by where
// her box lies, so a new place draws the row afresh: Claude copies a drawing
// it has not redrawn from the last screen, the cells her old box wrote over it
// and all. At a new width it draws the last tree once before ours, her box
// still where the old width put it: that box blanked the end of a long line
// for good (the critique's F3, the chat beside the open menu).
function hosted(k: Kami, parts: Parts, look: Look, site: Site, spot: Spot, drawing: RenderNode): RenderElement {
  const { Box } = parts as unknown as Record<keyof Parts, (props: Record<string, unknown>) => RenderNode>
  const place = `${site.columns} ${site.laidOut ?? '-'} ${spot.top} ${spot.from}-${spot.to}`

  return (
    <Box flexDirection="column">
      <Box key={`drawing ${place}`} flexDirection="column">
        {drawing}
      </Box>
      {overlay(k, parts, look, site, spot)}
    </Box>
  )
}

// ---- the module -------------------------------------------------------------

export const register: Register = (on, options) => {
  const settings = settingsOf(options)
  const k: Kami = {
    settings,
    pending: {},
    saveTimer: null,
    written: {},
    hasWritten: false,
    saveError: null,
    menuFocus: null,
    isTerminalIdle: false,
    size: settings.size,
    sites: new Map(),
    log: [],
    isLogDirty: false,
    seq: 0,
    screenTick: 0,
    host: null,
    walk: { from: 0, to: 0, start: 0, ms: 0, restUntil: 0 },
    speed: SEXTANT_SPEED,
    seed: 1,
    drawnCell: null,
    askedAt: -Infinity,
    isOn: settings.show !== 'off',
    lang: 'en',
    langLoad: null,
    hasWarned: false,
    treeOffset: { message: 0, diff: 0 },
    fit: null,
    frame: 0,
    clock: null,
    lastBlit: -Infinity,
    isWallClock: true,
    time: 0,
    isPicture: false,
    root: '',
    scale: 1,
    frames: [],
    packs: new Map(),
    stand: undefined,
    ground: 'dark',
    canvas: null,
    sent: null,
    denies: 0,
    isRedrawing: false,
    program: undefined,
    term: undefined,
    isWindowsTerminal: false,
    isForced: false,
    isClassic: false,
    isBackground: false,
    isDrawn: false,
    refusal: null,
    pace: newPace(),
    wasWalking: false,
    pulses: 0,
    still: null,
    isAway: false,
    spriteLoads: new Map(),
    longest: new Map(),
    handed: null,
    window: null,
    windowAskedAt: 0,
  }

  on('session.start', async ($, e, next) => {
    k.logPath = (await $.env.get('KAMI_DANCE_LOG')) || undefined
    await languageOf($, k)
    await $.command.register({
      name: 'dance',
      description: say(k, {
        en: 'Open the dancing girl’s settings, or set them: on/off, height',
        vi: 'Mở cài đặt của cô bé nhảy múa, hoặc đặt nhanh: on/off, chiều cao',
      }),
      argumentHint: say(k, {
        en: '[on|off] [3-15] | help (none: the settings menu)',
        vi: '[on|off] [3-15] | help (để trống: bảng cài đặt)',
      }),
    })
    $.clock.every(2000, () => {
      const path = k.logPath
      if (k.isLogDirty && path) {
        k.isLogDirty = false
        void $.fs.write(path, `${k.log.join('\n')}\n`).catch(() => undefined)
      }
    })
    // A reload (a setting changed) draws the open menu again with what it brought.
    $.ui.invalidate('ui.render')

    return next(e)
  })

  // Leaving Claude with a press of the menu still waiting: write it now.
  on('session.end', async ($, e, next) => {
    if (k.saveTimer !== null) {
      await flush($, k)
    }

    return next(e)
  })

  // `/dance` alone opens the settings menu, and closes it when open, saying
  // nothing, as Escape does; `/dance off`, `/dance 6`, `/dance on 6` (either
  // word, any order) set those settings straight away. Its lines are the
  // person's alone: the model never reads them.
  on('command.run', { command: 'dance' }, async ($, e) => {
    const words = e.args.trim().toLowerCase().split(/\s+/).filter(Boolean)
    await languageOf($, k)
    if (words.length === 0) {
      if ((await $.ui.panes()).some(pane => pane.id === SETTINGS_PANE)) {
        await $.ui.close({ id: SETTINGS_PANE })

        return {}
      }
      await $.ui.open({
        id: SETTINGS_PANE,
        title: say(k, { en: 'kami-dance: settings', vi: 'kami-dance: cài đặt' }),
        focus: true,
        closeOnEscape: true,
        rows: 24,
        columns: 60,
      })
      k.saveError = null

      // Not in fullscreen the menu's first line says so, as the toast did.
      return shown(
        say(k, {
          en: 'Opened the dancer’s settings: ↑ ↓ move between settings, ← → change one, Esc or /dance closes.',
          vi: 'Đã mở bảng cài đặt của cô bé: ↑ ↓ chuyển giữa các cài đặt, ← → đổi một cài đặt, Esc hoặc /dance để đóng.',
        }),
      )
    }
    if (words.length === 1 && (words[0] === 'help' || words[0] === '?')) {
      return shown(say(k, DANCE_HELP))
    }
    const sizes = words.filter(word => SIZES.includes(word))
    const shows: string[] = words.filter(word => word === 'on' || word === 'off')
    const unknown = words.filter(word => !sizes.includes(word) && !shows.includes(word))
    if (unknown.length > 0 || sizes.length > 1 || shows.length > 1) {
      const word = unknown[0]
      const what =
        word === undefined
          ? say(k, {
              en: 'Use at most one height and one of on, off: /dance on 6.',
              vi: 'Dùng tối đa một chiều cao và một trong on, off: /dance on 6.',
            })
          : /^\d+$/.test(word)
            ? say(k, { en: `“${word}” isn't a height: 3 to 15.`, vi: `“${word}” không phải chiều cao: 3 đến 15.` })
            : say(k, { en: `/dance doesn't know “${word}”.`, vi: `/dance không hiểu “${word}”.` })

      return shown(`${what}\n${say(k, DANCE_HELP)}`)
    }
    const before = { ...k.settings, ...k.pending }
    const deny = await saveSettings($, k, { show: shows[0], size: sizes[0] })
    if (deny !== undefined) {
      return shown(deny)
    }
    const now = { ...k.settings, ...k.pending }
    if (sizes.length === 0) {
      return shown(
        now.show === 'off'
          ? say(k, { en: 'She is hidden; /dance on brings her back.', vi: 'Cô bé đã ẩn; /dance on để hiện lại.' })
          : say(k, { en: 'She is shown.', vi: 'Cô bé đã hiện.' }),
      )
    }
    if (now.size === before.size) {
      return shown(say(k, { en: `She is already ${now.size} rows tall.`, vi: `Cô bé đang cao ${now.size} dòng rồi.` }))
    }

    return shown(
      say(k, {
        en: `The dancer: ${now.size} rows tall. The mod reloads with the new setting.`,
        vi: `Cô bé: cao ${now.size} dòng. Mod nạp lại với cài đặt mới.`,
      }),
    )
  })

  // The settings menu: a row a setting, each choice a button, the one set
  // marked; under it, how she is drawn here and a look at her as set.
  on('ui.render', { component: 'Pane', requestId: SETTINGS_PANE }, async ($, e) => {
    const { Box, Button, Text } = $.ui.resolve(e)
    await languageOf($, k)
    const now: Settings = { ...k.settings, ...k.pending }
    const pick = (field: Field, value: string) => () => saveSoon($, k, { [field]: value })
    // How she is drawn in this terminal with these settings.
    const isTerminal = e.surface === 'terminal'
    const canPicture = isTerminal && (await terminalSeesPictures($, k))
    const isPicture = canPicture && now.pictures !== 'off'
    const isClassic = e.viewport?.isFullscreen === false || k.isClassic
    const isStill =
      (k.still !== null && !k.isAway) || (await $.settings.read({ key: 'prefersReducedMotion' }).catch(() => undefined)) === true
    const isHidden = now.show === 'off'
    // Beside a row's choices, what she is where it is not what is set: a
    // picture or block characters under Pictures, walking held by Reduce motion.
    const tagOf = (setting: Setting): string | null =>
      !isTerminal || isHidden || isClassic
        ? null
        : setting.field === 'pictures'
          ? isPicture && k.refusal === null
            ? say(k, { en: '· real picture', vi: '· ảnh thật' })
            : say(k, { en: '· blocks', vi: '· ký tự khối' })
          : setting.field === 'walk' && now.walk === 'on' && isStill
            ? say(k, { en: '· paused', vi: '· tạm dừng' })
            : null
    // A button's name where a surface reads it out (the desktop app's screen
    // readers): its row, its choice, and whether it is the one set.
    const nameOf = (setting: Setting, choice: Choice, isSet: boolean) =>
      `${setting.label[k.lang]}: ${choice.label[k.lang]}${isSet ? say(k, { en: ', set', vi: ', đang chọn' }) : ''}`
    const control = (setting: Setting, isFirst: boolean) => {
      const value = now[setting.field]
      if (setting.field === 'size') {
        const at = SIZES.indexOf(value)
        const step = (by: number) => () => stepSize($, k, by)

        // At an end its button stays dim with the focus on it too (a Button's
        // own dimColor gives way to the focus): there is no further to go.
        const sign = (glyph: string, isEnd: boolean) => (isEnd ? <Text dimColor>{glyph}</Text> : glyph)

        return (
          <Box flexDirection="row" flexWrap="wrap" columnGap={1}>
            <Button
              key="size-down"
              label={say(k, { en: `Height ${value} rows: one row shorter`, vi: `Cao ${value} dòng: thấp đi một dòng` })}
              dimColor={at <= 0}
              onPress={step(-1)}
            >
              {sign('−', at <= 0)}
            </Button>
            <Box flexShrink={0}>
              <Text color={accent} bold>
                {say(k, { en: `${value} rows`, vi: `${value} dòng` })}
              </Text>
            </Box>
            <Button
              key="size-up"
              label={say(k, { en: `Height ${value} rows: one row taller`, vi: `Cao ${value} dòng: cao thêm một dòng` })}
              dimColor={at >= SIZES.length - 1}
              onPress={step(1)}
            >
              {sign('+', at >= SIZES.length - 1)}
            </Button>
            <Box flexShrink={0}>
              <Text dimColor>{say(k, { en: '(3 to 15)', vi: '(3 đến 15)' })}</Text>
            </Box>
          </Box>
        )
      }

      return (
        <Box flexDirection="row" flexWrap="wrap" columnGap={2} flexShrink={1}>
          {setting.choices.map(choice => {
            const isSet = choice.value === value

            return (
              <Button
                key={`${setting.field}-${choice.value}`}
                label={nameOf(setting, choice, isSet)}
                plain
                {...(isFirst && isSet ? { autoFocus: true as const } : {})}
                onPress={pick(setting.field, choice.value)}
              >
                {isSet && isMuted(setting) ? (
                  <Text bold dimColor>{`● ${choice.label[k.lang]}`}</Text>
                ) : isSet ? (
                  <Text color={accent} bold>
                    {`● ${choice.label[k.lang]}`}
                  </Text>
                ) : (
                  <Text dimColor>{`○ ${choice.label[k.lang]}`}</Text>
                )}
              </Button>
            )
          })}
          {tagOf(setting) !== null && <Text dimColor>{tagOf(setting)}</Text>}
        </Box>
      )
    }

    // Where the pane sits (Pane props): `dock` beside the chat (fullscreen,
    // from 110 columns: 48 to 60 of them here), or `inline` above the prompt,
    // as tall as the layout spares (6 to 11 rows seen in 80 to 105 columns).
    // Any other seat is drawn as the dock. In a narrow pane (a dock dragged
    // under 40 columns) each label sits above its choices, so the choices keep
    // the width.
    const columns = e.props.bodyColumns ?? 60
    const isInline = e.props.placement === 'inline'
    const roomRows = e.props.scroll?.bodyRows ?? 24
    const isNarrow = columns < NARROW_COLS
    // Cells across the rows: a label's column, then the widest choices (two
    // cells between choices) or the height's [ − ] 15 rows [ + ] (3 to 15), at
    // its widest so she keeps her place as the height changes.
    const controlCols = (setting: Setting) =>
      setting.field === 'size'
        ? 5 + 1 + say(k, { en: '15 rows', vi: '15 dòng' }).length + 1 + 5 + 1 +
          say(k, { en: '(3 to 15)', vi: '(3 đến 15)' }).length
        : setting.choices.reduce((cols, choice, i) => cols + (i > 0 ? 2 : 0) + 2 + choice.label[k.lang].length, 0) +
          (tagOf(setting) === null ? 0 : 2 + (tagOf(setting) ?? '').length)
    const rowsCols = isNarrow
      ? Math.max(...SETTINGS.map(setting => Math.max(setting.label[k.lang].length, 2 + controlCols(setting))))
      : LABEL_COLS + Math.max(...SETTINGS.map(controlCols))
    const theme = await themeOf($, k)
    // What is set, in her colour for the ground Claude draws on. Under the
    // auto theme Claude does not say that ground (the Terminal row is the
    // person's word for the diff, a default until they pick): the terminal's
    // own text colour there, ● and bold still marking it. Her stand keeps
    // her colour.
    const accent = theme === 'auto' ? undefined : ACCENTS[k.ground]
    // The Terminal row is read only under the auto theme (see the theme note below):
    // under another its row says so, with nothing to press.
    const isIdle = (setting: Setting) => setting.field === 'autoTheme' && theme !== 'auto'
    k.isTerminalIdle = theme !== 'auto'
    // With her hidden, the rows that shape her wait: their labels dim.
    const isMuted = (setting: Setting) => isHidden && setting.field !== 'show'
    const controlOf = (setting: Setting, isFirst: boolean) =>
      isIdle(setting) ? (
        <Text dimColor>{say(k, { en: 'used only with the auto theme', vi: 'chỉ dùng khi theme là auto' })}</Text>
      ) : (
        control(setting, isFirst)
      )
    const rows = (
      <Box flexDirection="column">
        {SETTINGS.map((setting, i) =>
          isNarrow ? (
            <Box flexDirection="column">
              <Text bold={!isIdle(setting) && !isMuted(setting)} dimColor={isIdle(setting) || isMuted(setting)}>
                {setting.label[k.lang]}
              </Text>
              <Box paddingLeft={2}>{controlOf(setting, i === 0)}</Box>
            </Box>
          ) : (
            <Box flexDirection="row">
              <Box width={LABEL_COLS} flexShrink={0}>
                <Text bold={!isIdle(setting) && !isMuted(setting)} dimColor={isIdle(setting) || isMuted(setting)}>
                  {setting.label[k.lang]}
                </Text>
              </Box>
              {controlOf(setting, i === 0)}
            </Box>
          ),
        )}
      </Box>
    )
    // A close button where the surface has no Escape of its own to say; the
    // terminal's pane has its ✕, Escape and /dance.
    if (e.surface !== 'terminal') {
      return (
        <Box flexDirection="column">
          {rows}
          <Box flexDirection="row" columnGap={2} marginTop={1}>
            <Button key="close" role="dismiss" onPress={() => void $.ui.close({ id: SETTINGS_PANE })}>
              {say(k, { en: 'close', vi: 'đóng' })}
            </Button>
          </Box>
        </Box>
      )
    }

    // How she is drawn in this terminal with these settings, and a look at
    // her as set: a picture's first frame, or the block characters dancing.
    const { Client, Image } = $.ui.resolve(e)
    const check = k.isDrawn
      ? { en: 'Check: Claude took her picture.', vi: 'Kiểm tra: Claude đã nhận ảnh của cô.' }
      : { en: 'Check: asking Claude whether it sends pictures here…', vi: 'Kiểm tra: đang hỏi Claude có gửi ảnh tới terminal này không…' }
    const seen = k.isWindowsTerminal ? 'Windows Terminal' : (k.program ?? k.term)
    const drawnHere = isClassic
      ? say(k, {
          en: 'Claude isn\'t in fullscreen mode, so she doesn\'t dance: type /tui fullscreen (Claude restarts and resumes).',
          vi: 'Claude không ở chế độ toàn màn hình nên cô không nhảy: gõ /tui fullscreen (Claude mở lại và tiếp tục phiên).',
        })
      : k.refusal !== null && now.pictures !== 'off'
        ? say(k, {
            en: `Claude doesn't draw pictures here: she is drawn in block characters (sextants). ${pictureFix(k, true)}`,
            vi: `Claude không vẽ ảnh ở đây: cô được vẽ bằng ký tự khối (sextant). ${pictureFix(k, true)}`,
          })
        : isPicture
          ? k.program === 'tmux'
            ? say(k, {
                en: `Inside tmux: a real picture where tmux passes it to the terminal outside. ${check.en}`,
                vi: `Trong tmux: là ảnh thật nếu tmux chuyển ảnh ra terminal bên ngoài. ${check.vi}`,
              })
            : k.isForced
              ? say(k, {
                  en:
                    'Pictures are forced on (CLAUDE_CODE_FORCE_TERMINAL_IMAGES): if she doesn\'t show here, this ' +
                    `terminal can't draw them; set Pictures to off. ${check.en}`,
                  vi:
                    'Ảnh thật bị ép bật (CLAUDE_CODE_FORCE_TERMINAL_IMAGES): nếu không thấy cô ở đây, terminal ' +
                    `này không vẽ được ảnh; đặt Ảnh thật là tắt. ${check.vi}`,
                })
              : say(k, {
                  en: `This terminal draws pictures, so she is a real picture. ${check.en}`,
                  vi: `Terminal này vẽ ảnh thật, nên cô là ảnh thật. ${check.vi}`,
                })
          : canPicture
            ? say(k, {
                en: 'Pictures off: she is drawn in block characters (sextants).',
                vi: 'Ảnh thật tắt: cô được vẽ bằng ký tự khối (sextant).',
              })
            : k.isBackground
              ? say(k, {
                  en:
                    'Started with claude --bg: she is drawn in block characters (sextants), because on attaching ' +
                    '(claude attach) Claude sometimes prints a picture\'s data as text.',
                  vi:
                    'Phiên chạy bằng claude --bg: cô được vẽ bằng ký tự khối (sextant), vì khi gắn vào xem ' +
                    '(claude attach), Claude có lúc in dữ liệu ảnh thành chữ.',
                })
              : say(k, {
                  en:
                    `This terminal${seen ? ` (${seen})` : ''} doesn't draw pictures: she is drawn in block ` +
                    'characters (sextants). Ghostty, kitty and iTerm2 3.5 or later draw her as a picture; herdr ' +
                    'does too with CLAUDE_CODE_FORCE_TERMINAL_IMAGES=1.' +
                    (k.isWindowsTerminal
                      ? ' Boxes instead of her? Set the font to Cascadia Mono 2404.23 or later.'
                      : ''),
                  vi:
                    `Terminal này${seen ? ` (${seen})` : ''} không vẽ ảnh thật: cô được vẽ bằng ký tự khối ` +
                    '(sextant). Ghostty, kitty và iTerm2 3.5 trở lên vẽ cô bằng ảnh thật; herdr cũng vậy khi có ' +
                    'CLAUDE_CODE_FORCE_TERMINAL_IMAGES=1.' +
                    (k.isWindowsTerminal
                      ? ' Thấy ô vuông thay vì cô? Đặt font là Cascadia Mono 2404.23 trở lên.'
                      : ''),
                })
    // The same, short, for the few rows above the prompt: a fix there points
    // to the chat, where the refusal's whole fix was written (refusePictures).
    const drawnShortHere = isClassic
      ? say(k, {
          en: 'Not in fullscreen mode, so she doesn\'t dance: type /tui fullscreen.',
          vi: 'Không ở chế độ toàn màn hình nên cô không nhảy: gõ /tui fullscreen.',
        })
      : k.refusal !== null && now.pictures !== 'off'
        ? say(k, {
            en: 'Claude draws no pictures here: the fix is in the chat above.',
            vi: 'Claude không vẽ ảnh ở đây: cách sửa ở trong chat phía trên.',
          })
        : isPicture
          ? k.program === 'tmux'
            ? say(k, {
                en: 'Inside tmux: a real picture where tmux passes it on.',
                vi: 'Trong tmux: là ảnh thật nếu tmux chuyển ảnh ra ngoài.',
              })
            : k.isForced
              ? say(k, {
                  en: 'Pictures are forced on: if she doesn\'t show, set Pictures to off.',
                  vi: 'Ảnh thật bị ép bật: nếu không thấy cô, đặt Ảnh thật là tắt.',
                })
              : say(k, { en: 'A real picture in this terminal.', vi: 'Ảnh thật trong terminal này.' })
          : canPicture
            ? say(k, { en: 'Pictures off: block characters.', vi: 'Ảnh thật tắt: ký tự khối.' })
            : k.isBackground
              ? say(k, { en: 'A claude --bg session: block characters.', vi: 'Phiên claude --bg: ký tự khối.' })
              : say(k, {
                  en:
                    `Block characters: this terminal${seen ? ` (${seen})` : ''} draws no pictures.` +
                    (k.isWindowsTerminal ? ' Boxes instead of her? Font: Cascadia Mono 2404.23 or later.' : ''),
                  vi:
                    `Ký tự khối: terminal này${seen ? ` (${seen})` : ''} không vẽ ảnh.` +
                    (k.isWindowsTerminal ? ' Thấy ô vuông? Font: Cascadia Mono 2404.23 trở lên.' : ''),
                })
    // With her hidden, one line in their place: how to bring her back.
    const drawnAs = isHidden
      ? say(k, { en: 'She is hidden: Dancer ● on brings her back.', vi: 'Cô bé đang ẩn: chọn Cô bé ● hiện để cô quay lại.' })
      : drawnHere
    const drawnShort = isHidden ? say(k, { en: 'She is hidden.', vi: 'Cô bé đang ẩn.' }) : drawnShortHere
    const report = paceReport(k.pace)
    const motion = isStill
      ? say(k, {
          en: 'Reduce motion is on (in /config): she holds one drawing and doesn\'t walk.',
          vi: 'Reduce motion đang bật (trong /config): cô giữ yên một khung hình, không đi lại.',
        })
      : null
    const isSmooth = report !== null && report.gapP99 <= SMOOTH_GAP_MS
    const smoothness =
      !isPicture || k.refusal !== null || isStill || isClassic || isHidden
        ? null
        : report !== null
          ? say(k, {
              en:
                `Smoothness: ${isSmooth ? 'smooth' : 'machine busy, some frames repeat'}. Last ${report.frames} ` +
                `frames: ${report.perSecond} a second to Claude (it shows about 60) · slowest 1% ` +
                `${report.gapP99} ms apart · a frame made in ${report.makeP50} ms (slowest 1% ${report.makeP99} ms).`,
              vi:
                `Độ mượt: ${isSmooth ? 'mượt' : 'máy bận, vài khung lặp lại'}. ${report.frames} khung gần nhất: ` +
                `${report.perSecond} khung/giây gửi Claude (Claude hiện khoảng 60) · chậm nhất 1% cách ` +
                `${report.gapP99} ms · dựng một khung ${report.makeP50} ms (chậm nhất 1% ${report.makeP99} ms).`,
            })
          : now.walk === 'off'
            ? say(k, {
                en: 'Smoothness: walking is off, so there is nothing to measure.',
                vi: 'Độ mượt: Đi lại đang tắt nên chưa có gì để đo.',
              })
            : say(k, {
                en: 'Smoothness: measured once she has walked in the chat.',
                vi: 'Độ mượt: đo khi cô đã đi một lượt trong chat.',
              })
    const tall = Number(now.size) || 4
    let preview: RenderNode | null = null
    let previewCols = 0
    if (isHidden) {
      // Nothing to look at: she is hidden.
    } else if (isPicture) {
      const cols = Math.max(1, Math.round(tall * 2 * PICTURE_ASPECT))
      previewCols = cols
      // Her first drawing, made as she is made in the chat; the PNG file
      // where her rows cannot be read.
      const first = await fileOf($, tall >= SHARP_FROM ? 2 : 1, 'p0000')
        .then(bytes => parsePack(bytes)[0])
        .catch(() => undefined)
      const source =
        first === undefined
          ? { file: `${$.plugin.root}/assets/png/f0000.png`, format: 'png' as const }
          : { png: toBase64(png(first.width, 0, first.height, [{ rows: first, x: 0, y: 0 }])) }
      preview = <Image key="preview" source={source} columns={cols} rows={tall} alt=" " />
      // Whether the engine draws it is known only from a swap's answer: one
      // once it is mounted, and a refusal draws her in sextants here too.
      if (!k.isDrawn) {
        $.clock.after(PROBE_MS, () => {
          void $.ui.blit({ requestId: SETTINGS_PANE, key: 'preview', source }).then(
            answer => {
              if (answer.deny === undefined) {
                if (!k.isDrawn) {
                  k.isDrawn = true
                  $.ui.invalidate('ui.render')
                }
              } else if (isAltRefusal(answer)) {
                refusePictures($, k, answer)
              }
            },
            () => undefined,
          )
        })
      }
    } else {
      const entry = `${STYLE}-${now.size}`
      const sprite = await spriteOf($, k, entry)
      if (sprite !== null) {
        previewCols = sprite.cols
        const count = Math.max(1, Math.floor(WINDOW_CHARS / (k.longest.get(entry) ?? 1)))
        const sample = { ...sprite, frames: sprite.frames.slice(0, Math.min(SAMPLE_FRAMES, count)) }
        preview = (
          <Client
            key={`preview-${entry}`}
            module="./dancer.tsx"
            props={sample}
            width={sprite.cols}
            height={sprite.rows}
          />
        )
      }
    }

    // A line that carries a fix is drawn at full strength.
    const needsFix = isClassic || (k.refusal !== null && now.pictures !== 'off')
    // She stands on her stand, as in the chat: her column a row taller than her.
    const her =
      preview === null ? null : (
        <Box key="her" flexDirection="column" width={previewCols} flexShrink={0}>
          {preview}
          <Text color={ACCENTS[k.ground]}>{standBars(previewCols)}</Text>
        </Box>
      )
    const rowsBox = (pad: number) => (
      <Box width={Math.min(rowsCols, columns)} flexShrink={0} alignSelf="flex-start" paddingBottom={pad}>
        {rows}
      </Box>
    )

    // Above the prompt: the settings, her if she fits, and the short line with
    // the keys, side by side, so nothing waits below the few rows there are.
    // The row is as tall as the settings (or she, if taller): the notes are
    // cut there rather than push her stand out of the pane.
    if (isInline) {
      const restCols = columns - rowsCols - STAGE_GAP
      const isSideBySide = restCols >= NOTE_MIN_COLS
      const rowsRows = SETTINGS.length * (isNarrow ? 2 : 1)
      // Fewer rows than settings (80 x 20 gives 4): the notes keep to the
      // window as it scrolls and lead with the rows out of it, by name.
      const isCramped = isSideBySide && !isNarrow && roomRows < rowsRows
      const offset = isCramped ? Math.max(0, Math.min(e.props.scroll?.offset ?? 0, rowsRows - roomRows)) : 0
      const outOfView = (rows: Setting[], mark: string) =>
        rows.length === 0 ? [] : [`${mark} ${rows.map(setting => setting.label[k.lang]).join(', ')}`]
      const cue = isCramped
        ? [...outOfView(SETTINGS.slice(0, offset), '↑'), ...outOfView(SETTINGS.slice(offset + roomRows), '↓')].join('  ')
        : ''
      const isHerFitting =
        her !== null &&
        !isCramped &&
        tall + 1 <= roomRows &&
        restCols - previewCols - STAGE_GAP >= NOTE_MIN_COLS
      const notesCols = restCols - (isHerFitting ? previewCols + STAGE_GAP : 0)
      // The keys as long as the room allows; the chat line over the pane says them all.
      const keys = [
        { en: '↑↓ move · ←→ change · Esc closes', vi: '↑↓ chuyển · ←→ đổi · Esc đóng' },
        { en: '↑↓ move · ←→ change', vi: '↑↓ chuyển · ←→ đổi' },
        { en: '←→ change', vi: '←→ đổi' },
      ].map(words => say(k, words))
      // Two rows at most beside the rows: past that, the terminal's name in
      // brackets goes first.
      const drawnBeside = drawnShort.length > 2 * notesCols ? drawnShort.replace(/ \([^)]*\)/, '') : drawnShort
      const notes = isCramped ? (
        <Box
          flexDirection="column"
          flexGrow={1}
          flexShrink={1}
          alignSelf="flex-start"
          marginTop={offset}
          height={roomRows}
          overflow="hidden"
        >
          <Text bold>{cue}</Text>
          <Text dimColor={!needsFix && k.saveError === null}>{k.saveError ?? drawnBeside}</Text>
          <Text dimColor>{keys.find(line => line.length <= notesCols) ?? keys[keys.length - 1]}</Text>
        </Box>
      ) : (
        <Box flexDirection="column" flexGrow={1} flexShrink={1} alignSelf="flex-start" overflow="hidden">
          <Text dimColor={!needsFix && k.saveError === null}>{k.saveError ?? drawnBeside}</Text>
          {her !== null && !isHerFitting && (
            <Text dimColor>
              {say(k, { en: `${tall} rows tall: see her in the chat.`, vi: `Cao ${tall} dòng: xem cô trong chat.` })}
            </Text>
          )}
          <Box marginTop={1}>
            <Text dimColor>
              {keys.find(line => line.length <= notesCols) ?? keys[keys.length - 1]}
            </Text>
          </Box>
        </Box>
      )

      return isSideBySide ? (
        <Box
          flexDirection="row"
          alignItems="flex-end"
          columnGap={STAGE_GAP}
          height={Math.max(rowsRows, isHerFitting ? tall + 1 : 0)}
        >
          {rowsBox(0)}
          {isHerFitting && her}
          {notes}
        </Box>
      ) : (
        <Box flexDirection="column">
          {rows}
          <Box marginTop={1}>{notes}</Box>
        </Box>
      )
    }

    // Beside the chat: her and the settings first, she at their right on the
    // row under them (her stand's), the rows never moving as she grows; where
    // she is too wide for that, right under them at the right (her drawing's
    // own empty rows part them). Then the keys, how she is drawn here, and the
    // notes.
    const isBeside = her !== null && rowsCols + STAGE_GAP + previewCols <= columns
    const stage = isBeside ? (
      <Box flexDirection="row" alignItems="flex-end" columnGap={STAGE_GAP}>
        {rowsBox(1)}
        {her}
      </Box>
    ) : (
      <Box flexDirection="column">
        {rowsBox(her === null ? 1 : 0)}
        {her !== null && (
          <Box flexDirection="row" justifyContent="flex-end">
            {her}
          </Box>
        )}
      </Box>
    )

    return (
      <Box flexDirection="column">
        {stage}
        {k.saveError !== null ? (
          <Text>{k.saveError}</Text>
        ) : (
          <Text dimColor>
            {say(k, {
              en: '↑↓ move · ←→ change · Esc closes',
              vi: '↑↓ chuyển · ←→ đổi · Esc đóng',
            })}
          </Text>
        )}
        <Box marginTop={1}>
          <Text dimColor={!needsFix}>{drawnAs}</Text>
        </Box>
        <Box flexDirection="column" marginTop={1}>
          {motion !== null && <Text dimColor>{motion}</Text>}
          {smoothness !== null && <Text dimColor>{smoothness}</Text>}
          {theme === 'auto' && (
            <Text dimColor>
              {say(k, {
                en:
                  'Terminal: under the auto theme Claude doesn\'t tell a mod whether the terminal is light or ' +
                  'dark; pick the one it is, so the colours around her in a diff match.',
                vi:
                  'Terminal: khi dùng theme auto, Claude không cho mod biết nền terminal sáng hay tối (light, ' +
                  'dark); chọn đúng để màu quanh cô trong diff khớp.',
              })}
            </Text>
          )}
          <Text dimColor>
            {say(k, {
              en: 'Saved for every later session; each change reloads the mod.',
              vi: 'Lưu cho mọi phiên sau; mỗi lần đổi, mod tải lại.',
            })}
          </Text>
        </Box>
      </Box>
    )
  })

  // The menu's keys: a row is one stop. Up, Down and Tab go from row to row,
  // onto the choice set there; Left and Right change it, a choice or a row of
  // height at a time. A click still picks any choice. On Claude's ✕, or before
  // any move was heard, Claude moves the focus.
  on('ui.focus', { component: 'Pane', requestId: SETTINGS_PANE }, async ($, e, next) => {
    const answer = await next(e)
    if (answer.deny === undefined) {
      k.menuFocus = e.element ?? null
      await $.state.set(MENU_FOCUS, k.menuFocus).catch(() => undefined)
    }

    return answer
  })
  on('ui.key', { component: 'Pane', requestId: SETTINGS_PANE }, async ($, e, next) => {
    // A reload forgets it: the session kept it.
    k.menuFocus ??= (await $.state.get(MENU_FOCUS).catch(() => undefined))?.value ?? null
    const row = rowOfKey(k.menuFocus)
    const setting = SETTINGS[row]
    if (setting === undefined || e.ctrl || e.meta) {
      return next(e)
    }
    // The focus, then the pane's window over it, where the pane is shorter
    // than the rows (nothing moves where it shows already).
    const focus = (key: string) =>
      void $.ui
        .focus({ requestId: SETTINGS_PANE, key })
        .then(() => $.ui.scroll({ to: { key }, in: SETTINGS_PANE }))
        .catch(() => undefined)
    if (e.key === 'up' || e.key === 'down' || e.key === 'tab') {
      const stops = SETTINGS.flatMap((s, i) => (s.field === 'autoTheme' && k.isTerminalIdle ? [] : [i]))
      const by = e.key === 'up' || (e.key === 'tab' && e.shift) ? -1 : 1
      const to = SETTINGS[stops[(stops.indexOf(row) + by + stops.length) % stops.length] ?? row] ?? setting
      focus(stopOf(k, to))

      return {}
    }
    if (e.key !== 'left' && e.key !== 'right') {
      return next(e)
    }
    const by = e.key === 'left' ? -1 : 1
    if (setting.field === 'size') {
      stepSize($, k, by)
      focus(by < 0 ? 'size-down' : 'size-up')

      return {}
    }
    const values = setting.choices.map(choice => choice.value)
    const value = values[values.indexOf(k.pending[setting.field] ?? k.settings[setting.field]) + by]
    if (value !== undefined) {
      saveSoon($, k, { [setting.field]: value })
      focus(`${setting.field}-${value}`)
    }

    return {}
  })

  // The pulse beside her picture (./pulse.tsx) says a frame went by: her next
  // frame goes now, to be there for the engine's next (while she dances in
  // place, only when her drawing has changed).
  on('ui.message', async ($, e, next) => {
    // A Client of hers (her block characters, the pulse beside her picture,
    // the menu's look at her) says the viewer asked for less motion, left the
    // window, or neither any more.
    if (e.data === 'still' || e.data === 'away' || e.data === 'moving') {
      holdStill($, k, e.data)

      return {}
    }
    if (e.element !== 'pulse') {
      return next(e)
    }
    // Frames go by, so she is not to hold still any more.
    holdStill($, k, 'moving')
    const here = k.host
    if (here === null || !k.isOn || !k.isPicture || here.id !== e.requestId) {
      return {}
    }
    const now = nowOf(k)
    if (isWalking(k.walk, now)) {
      k.pulses += 1
    }
    pictureTick($, k, here, now)

    return {}
  })

  on('ui.render', { component: 'AssistantMessage' }, async ($, e, next) => {
    if (e.surface !== 'terminal' || !k.isOn || k.settings.places === 'diffs') {
      return next(e)
    }
    const look = await lookFor($, k, e.viewport)
    if (look === null) {
      return next(e)
    }
    const at = { requestId: e.requestId, viewport: e.viewport, onScreen: e.props.onScreen }
    const here = visit($, k, 'message', e.props.text, at, look, (site, laidOut) => messageRows(k, site, laidOut))
    if (here === null) {
      return next(e)
    }

    return hosted(k, $.ui.resolve(e), look, here.site, here.spot, await next(e))
  })

  // A file change's diff: its patch says what each row holds.
  on('ui.render', { component: 'ToolResult' }, async ($, e, next) => {
    if (
      e.surface !== 'terminal' ||
      !k.isOn ||
      k.settings.places === 'messages' ||
      !DIFF_TOOLS.has(e.props.tool) ||
      e.props.isErrored
    ) {
      return next(e)
    }
    const output = e.props.output as { structuredPatch?: readonly Hunk[]; staged?: boolean } | undefined
    const patch = output?.structuredPatch
    if (!Array.isArray(patch) || patch.length === 0 || output?.staged) {
      return next(e)
    }
    const look = await lookFor($, k, e.viewport)
    if (look === null) {
      return next(e)
    }
    const key = patch
      .map(hunk => `${hunk.oldStart},${hunk.oldLines},${hunk.newStart},${hunk.newLines}\n${hunk.lines.join('\n')}`)
      .join('\n@@ ')
    k.groundsLoad ??= $.config.list().then(
      rows => {
        const theme = String(rows.find(row => row.key === 'theme')?.value ?? 'auto')
        const ground = theme === 'auto' ? k.settings.autoTheme : theme
        note(k, `theme ${theme}${theme === 'auto' ? ` (as ${ground})` : ''}`)

        return DIFF_GROUNDS[ground] ?? null
      },
      () => null,
    )
    const grounds = await k.groundsLoad
    const guess = (site: Site, laidOut: number): Laid | null => {
      const laid = diffLayout(patch, site.columns, grounds)

      return laid.rows.length === laidOut ? laid : null
    }
    const at = { requestId: e.requestId, viewport: e.viewport, onScreen: e.props.onScreen }
    const here = visit($, k, 'diff', key, at, look, guess)
    if (here === null) {
      return next(e)
    }

    return hosted(k, $.ui.resolve(e), look, here.site, here.spot, await next(e))
  })
}
