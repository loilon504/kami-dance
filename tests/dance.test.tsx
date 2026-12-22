import type { ConfigRow, On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'
import { type Picture, packFile, readPng, rowsFile } from './png'

// Two-frame sprites, 7 columns by 4 rows, in the shape an assets/sprites file
// holds: a cell is '.' (empty) or glyph + fg letter + bg letter.
function frame(cells: string[]): string {
  return cells.join('')
}

const BLANK_ROW = ['.', '.', '.', '.', '.', '.', '.']
const BODY_ROW = ['.', '▀ab', '█a.', '█a.', '▄b.', '.', '.']

function sprite(style: string) {
  return {
    style,
    cols: 7,
    rows: 4,
    fps: 12,
    palette: ['#e8c890', '#c03030'],
    alphabet: 'ab',
    frames: [
      frame([...BLANK_ROW, ...BODY_ROW, ...BODY_ROW, ...BLANK_ROW]),
      frame([...BODY_ROW, ...BODY_ROW, ...BLANK_ROW, ...BLANK_ROW]),
    ],
  }
}

// The sprite file a path names, assets/sprites/<style>-<height>.json.
function spriteFile(path: string): string {
  const style = /\/assets\/sprites\/([a-z]+)-\d+\.json$/.exec(path)?.[1]
  if (style === undefined) {
    throw new Error(`not a sprite file: ${path}`)
  }

  return JSON.stringify(sprite(style))
}

const TEXT = [
  'Short line',
  '- a',
  '- b',
  '- c',
  '- d',
  '- e',
  '',
  'This is a long line of words that runs far to the right of the terminal window',
].join('\n')

// Row 0 is the blank row above the message, then 8 rows as the text lays out.
const LAID_OUT = 9

const VIEW = { columns: 100, rows: 40, isFullscreen: true }

// The props of her box, which sits in the row's flow after the engine's
// drawing: its top margin pulls it up from the end of the row's rows, its
// bottom margin gives the rows back.
type Placed = { marginTop: number; marginBottom: number; marginLeft: number; height: number; position?: string }

async function placedOf(ui: { find(query: { key: string }): Promise<unknown> }): Promise<Placed | undefined> {
  const node = (await ui.find({ key: 'spot' })) as { props?: Placed } | undefined

  return node?.props
}

// Her left column: her box spans her whole walk, room drawn either side of her.
async function leftOf(ui: { find(query: { key: string }): Promise<unknown> }): Promise<number | undefined> {
  const placed = await placedOf(ui)
  const before = (await ui.find({ key: 'before' })) as { props?: { width?: number } } | undefined

  return placed === undefined ? undefined : placed.marginLeft + (before?.props?.width ?? 0)
}

// Her top row in the row's own rows, the row laying out `of` of them.
async function topOf(ui: { find(query: { key: string }): Promise<unknown> }, of: number): Promise<number | undefined> {
  const placed = await placedOf(ui)

  return placed === undefined ? undefined : placed.marginTop + of
}

test('a message whose rows fit hosts the dancer, and loses her off screen', async ($, on) => {
  on('fs.read', (_, e) => {
    expect(e.path).toEndWith('/assets/sprites/sextant-4.json')

    return { value: spriteFile(e.path) }
  })
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-1',
    viewport: VIEW,
    props: { text: TEXT, isFirstOfReply: true },
  })
  // Not laid out yet: no rows to check the guess against.
  expect(JSON.stringify(await ui.drawn())).not.toContain('Client')

  await ui.redraw({ text: TEXT, isFirstOfReply: true, onScreen: { first: 0, last: LAID_OUT - 1, of: LAID_OUT } })
  const box = JSON.stringify(await ui.drawn())
  expect(box).toContain('Client')
  // In the flow, not absolute (an absolute box whose top is above the screen
  // is pinned to its top row), and taking no rows of the message's own.
  expect(box).not.toContain('"position":"absolute"')
  const placed = await placedOf(ui)
  expect(placed).toBeDefined()
  expect((placed?.marginTop ?? 1) + (placed?.height ?? 0) + (placed?.marginBottom ?? 0)).toBe(0)
  const top = await topOf(ui, LAID_OUT)
  expect(top).toBeGreaterThanOrEqual(0)
  expect((top ?? 0) + (placed?.height ?? 0)).toBeLessThanOrEqual(LAID_OUT)

  const dancer = JSON.stringify(await ui.drawn({ in: 'dancer' }))
  expect(dancer).toContain('▀')
  expect(dancer).toContain('#c03030')

  await ui.redraw({ text: TEXT, isFirstOfReply: true, onScreen: null })
  expect(JSON.stringify(await ui.drawn())).not.toContain('Client')
  await ui.unmount()
})

test('a guess that does not match the rows laid out hosts nobody', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-3',
    viewport: VIEW,
    props: { text: TEXT, isFirstOfReply: true },
  })
  await ui.redraw({ text: TEXT, isFirstOfReply: true, onScreen: { first: 0, last: 14, of: 15 } })
  expect(JSON.stringify(await ui.drawn())).not.toContain('Client')
  await ui.unmount()
})

test('a tall dancer, too many characters for one handing, gets a window of her dance', async ($, on) => {
  // 418 frames of 3,000 characters each: 60,000 characters hold 20, and a
  // window is never under 24.
  const tall = sprite('sextant')
  const frames = Array.from({ length: 418 }, (_, i) => (tall.frames[i % 2] ?? '') + '.'.repeat(3000))
  on('fs.read', () => ({ value: JSON.stringify({ ...tall, frames }) }))
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-tall',
    viewport: VIEW,
    props: { text: TEXT, isFirstOfReply: true },
  })
  await ui.redraw({ text: TEXT, isFirstOfReply: true, onScreen: { first: 0, last: LAID_OUT - 1, of: LAID_OUT } })
  const handed = (await ui.find({ key: 'dancer' }))?.props as { props?: { frames: string[]; total: number } }
  expect(handed.props?.frames).toHaveLength(24)
  expect(handed.props?.total).toBe(418)
  await ui.unmount()
})

test('the main screen draws as the engine does', async $ => {
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-2',
    viewport: { columns: 100, rows: 40, isFullscreen: false },
    props: { text: TEXT, isFirstOfReply: true },
  })
  expect(JSON.stringify(await ui.drawn())).not.toContain('Client')
  await ui.unmount()
})

// Her drawings and stands as rows files (assets/rows/<scale>x), the drawings
// in packs of 10: drawing n a column of opaque pixels at her left edge, its
// red n % 256; her stand a green one. Each path read is kept in `reads`.
const DRAWINGS = 2090
const PICTURE_FILES = new Map<string, { base64: string }>()
const reads: string[] = []
function pictureFile(path: string): { base64: string } | undefined {
  const pack = /\/assets\/rows\/(\d)x\/p(\d{4})\.bin$/.exec(path)
  const stand = /\/assets\/rows\/(\d)x\/stand-(\d+)\.bin$/.exec(path)
  if (pack === null && stand === null) {
    return undefined
  }
  reads.push(path)
  let file = PICTURE_FILES.get(path)
  if (file === undefined) {
    const scale = Number((pack ?? stand)?.[1] ?? 1)
    const width = 168 * scale + 2
    if (stand !== null) {
      file = { base64: rowsFile(width, Math.round((192 * scale) / Number(stand[2])), marked(width, [0, 255, 0, 255])) }
    } else {
      const first = Number(pack?.[2] ?? 0) * 10
      const drawings = Array.from({ length: Math.min(10, DRAWINGS - first) }, (_, i) => first + i)
      file = { base64: packFile(drawings.map(n => rowsFile(width, 192 * scale, marked(width, [n % 256, 0, 0, 255])))) }
    }
    PICTURE_FILES.set(path, file)
  }

  return file
}

// A row `width` pixels wide, clear but for `pixel` in its second column.
function marked(width: number, pixel: number[]): number[] {
  return Array.from({ length: width * 4 }, (_, i) => (i >= 4 && i < 8 ? (pixel[i - 4] ?? 0) : 0))
}

function kitty(_: unknown, e: { name: string }) {
  return { value: e.name === 'KITTY_WINDOW_ID' ? '1' : undefined }
}

// Answers fs.read with her rows files, and sprites for anything else.
function withPictures(on: On) {
  on('fs.read', (_, e) => ({ value: pictureFile(e.path) ?? spriteFile(e.path) }))
}

// Her pixel in a picture of her walk: the left edge of her drawing, a clear
// column before the first opaque one.
function herX(picture: Picture): number {
  for (let x = 0; x < picture.width; x++) {
    if (picture.pixel(x, 0)[3] === 255) {
      return x - 1
    }
  }

  return -1
}

type ImageNode = { props: { source: { png: string }; columns: number; rows: number } }

// The PNG a blit sends.
function sourceOf(e: unknown): string {
  return (e as { source: { png: string } }).source.png
}

test('in kitty she is a real picture as wide as her walk, made from her rows', async ($, on) => {
  on('env.get', kitty)
  withPictures(on)
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-4',
    viewport: VIEW,
    props: { text: TEXT, isFirstOfReply: true },
  })
  await ui.redraw({ text: TEXT, isFirstOfReply: true, onScreen: { first: 0, last: LAID_OUT - 1, of: LAID_OUT } })
  const spot = (await ui.find({ key: 'spot' })) as unknown as { props: { width: number } }
  const image = (await ui.find({ key: 'dancer' })) as unknown as ImageNode
  expect(image.props.columns).toBe(spot.props.width)
  // Height 4: she is 7 columns of 24 pixels, a clear one either side; her
  // stand a row of 48 under her where she has one.
  const picture = readPng(image.props.source.png)
  expect(picture.width).toBe(Math.round((spot.props.width - 7) * 24) + 170)
  expect(picture.height).toBe(image.props.rows === 5 ? 240 : 192)
  // She starts at the right end of her walk.
  expect(herX(picture)).toBe(picture.width - 170)
  // No block characters: the one Client is the frames' pulse, which draws nothing.
  expect(((await ui.findAll({ type: 'Client' })) as unknown as { key: string }[]).map(c => c.key)).toEqual(['pulse'])
  await ui.unmount()
})

// From height 9 on her pictures are twice the pixels (assets/rows/2x), below
// it 168 x 192 (1x); her stand comes from the same size.
for (const [size, scale] of [
  ['8', 1],
  ['9', 2],
] as const) {
  test(`at height ${size} in kitty her pictures are ${scale}x`, { options: { size } }, async ($, on) => {
    on('env.get', kitty)
    withPictures(on)
    const props = { text: SHORT, isFirstOfReply: true }
    const ui = await $.ui.mount({
      plugin: 'kami-dance',
      surface: 'terminal',
      component: 'AssistantMessage',
      requestId: `msg-scale-${size}`,
      viewport: VIEW,
      props,
    })
    await ui.redraw({ ...props, onScreen: { first: 0, last: SHORT_ROWS - 1, of: SHORT_ROWS } })
    const picture = readPng(((await ui.find({ key: 'dancer' })) as unknown as ImageNode).props.source.png)
    expect(picture.width - herX(picture)).toBe(168 * scale + 2)
    expect(picture.height).toBe(192 * scale + Math.round((192 * scale) / Number(size)))
    expect(picture.pixel(herX(picture) + 1, 192 * scale)).toEqual([0, 255, 0, 255])
    await ui.unmount()
  })
}

test(
  'she reads her drawings a sixth of a second at a time, only those she dances next',
  { options: { size: '7' }, timeoutMs: 30000 },
  async ($, on) => {
    const clock = mock.clock(on)
    on('env.get', kitty)
    withPictures(on)
    on('ui.blit', () => ({ value: {} }))
    const props = { text: SHORT, isFirstOfReply: true }
    const ui = await $.ui.mount({
      plugin: 'kami-dance',
      surface: 'terminal',
      component: 'AssistantMessage',
      requestId: 'msg-packs',
      viewport: VIEW,
      props,
    })
    reads.length = 0
    await ui.redraw({ ...props, onScreen: { first: 0, last: SHORT_ROWS - 1, of: SHORT_ROWS } })
    for (let s = 0; s < 5; s++) {
      await clock.advance(1000)
    }
    // Five seconds on: six a second (the first three read as she was
    // mounted), not all 209 at once.
    const packs = new Set(reads.filter(path => /\/1x\/p\d{4}\.bin$/.test(path)))
    expect(packs.size).toBeGreaterThanOrEqual(27)
    expect(packs.size).toBeLessThanOrEqual(34)
    await ui.unmount()
  },
)

// A short line and ten list items: room for a box 7 rows tall with a row
// under it, but no words under her feet.
const SHORT = ['Short line', ...'abcdefghij'.split('').map(c => `- ${c}`)].join('\n')
const SHORT_ROWS = 12

test(
  'at height 7 in kitty she dances in place, then walks at 60 frames a second, a pixel a frame at most, eased',
  { options: { size: '7' }, timeoutMs: 60000 },
  async ($, on) => {
    const clock = mock.clock(on)
    on('env.get', kitty)
    withPictures(on)
    const blits: { at: number; png: string }[] = []
    on('ui.blit', (_, e) => {
      if (e.key === 'dancer') {
        blits.push({ at: clock.now(), png: sourceOf(e) })
      }

      return { value: {} }
    })
    const props = { text: SHORT, isFirstOfReply: true }
    const ui = await $.ui.mount({
      plugin: 'kami-dance',
      surface: 'terminal',
      component: 'AssistantMessage',
      requestId: 'msg-6',
      viewport: VIEW,
      props,
    })
    await ui.redraw({ ...props, onScreen: { first: 0, last: SHORT_ROWS - 1, of: SHORT_ROWS } })
    const first = readPng(((await ui.find({ key: 'dancer' })) as unknown as ImageNode).props.source.png)
    const right = first.width - 170
    expect(herX(first)).toBe(right)
    // Her stand under her, in her picture.
    expect(first.height).toBe(192 + 27)
    expect(first.pixel(right + 1, 192)).toEqual([0, 255, 0, 255])

    for (let ms = 0; ms < 12000; ms += 50) {
      await clock.advance(50)
    }
    const frames = blits.map(blit => {
      const picture = readPng(blit.png, 1)
      const x = herX(picture)

      return { at: blit.at, x, drawing: picture.pixel(x + 1, 0)[0] ?? -1 }
    })
    const moved = frames.findIndex(f => f.x !== right)
    expect(moved).toBeGreaterThan(0)
    // Dancing in place first: a frame as her drawing changes, sixty a second
    // (up to half a second before she moves: her eased start sends a frame a
    // tick while still on her first pixel).
    const resting = frames.filter(f => f.at < (frames[moved]?.at ?? 0) - 500)
    const restSeconds = ((resting.at(-1)?.at ?? 0) - (resting[0]?.at ?? 0)) / 1000
    expect(resting.length / restSeconds).toBeGreaterThan(55)
    expect(resting.length / restSeconds).toBeLessThan(65)
    expect(new Set(resting.map(f => f.drawing)).size).toBeGreaterThan(resting.length - 2)
    // Then walking: a frame every tick, more than 60 a second, never more
    // than a pixel on from the last.
    // Her walk ends where she stays on a pixel for 300 ms (she rests 2 s on).
    let end = moved
    for (let i = moved + 1; i < frames.length; i++) {
      if (frames[i]?.x !== frames[i - 1]?.x) {
        end = i
      } else if ((frames[i]?.at ?? 0) - (frames[end]?.at ?? 0) > 300) {
        break
      }
    }
    const walking = frames.slice(moved - 1, end + 1)
    const walkSeconds = ((walking.at(-1)?.at ?? 0) - (walking[0]?.at ?? 0)) / 1000
    expect(walking.length / walkSeconds).toBeGreaterThan(60)
    const steps = walking.slice(1).map((f, i) => Math.abs(f.x - (walking[i]?.x ?? f.x)))
    expect(Math.max(...steps)).toBeLessThanOrEqual(1)
    expect(Math.min(...frames.map(f => f.x))).toBeLessThan(right - 6 * 14)
    // Eased: slower in its first tenth than in its middle.
    const tenth = Math.max(2, Math.floor(walking.length / 10))
    const middle = Math.floor(walking.length / 2)
    const gone = (from: number) => Math.abs((walking[from + tenth]?.x ?? 0) - (walking[from]?.x ?? 0))
    expect(gone(0)).toBeLessThan(gone(middle - Math.floor(tenth / 2)))
    await ui.unmount()
  },
)

test(
  'a style an earlier version stored in /config is passed over: she is drawn in sextants',
  { options: { size: '8', style: 'braille' } },
  async ($, on) => {
    const reads: string[] = []
    on('fs.read', (_, e) => {
      reads.push(e.path)

      return { value: spriteFile(e.path) }
    })
    const props = { text: TEXT, isFirstOfReply: true }
    const ui = await $.ui.mount({
      plugin: 'kami-dance',
      surface: 'terminal',
      component: 'AssistantMessage',
      requestId: 'msg-old-style',
      viewport: VIEW,
      props,
    })
    await ui.redraw({ ...props, onScreen: { first: 0, last: LAID_OUT - 1, of: LAID_OUT } })
    expect(reads).toEqual([expect.stringMatching(/\/assets\/sprites\/sextant-8\.json$/)])
    await ui.unmount()
  },
)

// Two gaps with a wall of code between them: rows 1-5 and 14-18 have room,
// rows 7-12 are full width. Row 0 is the blank row above the message.
const TWO_GAPS = [
  '- a',
  '- b',
  '- c',
  '- d',
  '- e',
  '',
  '```',
  ...Array.from({ length: 6 }, () => 'x'.repeat(90)),
  '```',
  '',
  '- f',
  '- g',
  '- h',
  '- i',
  '- j',
].join('\n')

test('a long message keeps a spot in each gap, and she moves to the one in view', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const props = { text: TWO_GAPS, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-5',
    viewport: VIEW,
    props,
  })
  // Only the lower gap on screen: she stands in it.
  await ui.redraw({ ...props, onScreen: { first: 12, last: 18, of: 19 } })
  expect(await topOf(ui, 19)).toBe(13)

  // Scrolled up until the lower gap is gone: she moves to the upper one, on
  // her stand resting on the wall of code (row 7), a row higher than she
  // would stand on the code itself.
  await ui.redraw({ ...props, onScreen: { first: 0, last: 8, of: 19 } })
  expect(await topOf(ui, 19)).toBe(2)
  expect(JSON.stringify(await ui.drawn())).toContain('▔')

  // Only the wall of code on screen: no spot in view, so nobody.
  await ui.redraw({ ...props, onScreen: { first: 8, last: 11, of: 19 } })
  expect(await topOf(ui, 19)).toBeUndefined()
  await ui.unmount()
})

// A table draws as a box with a rule under every row: 3 rows take 7, each
// column its widest cell and a space either side. Rows 3-9 are the table.
const TABLE = [
  'Results:',
  '',
  '| setup | cpu |',
  '| --- | --- |',
  '| one | 1% |',
  '| two | 54% |',
  '',
  '- a',
  '- b',
  '- c',
  '- d',
  '- e',
].join('\n')
const TABLE_ROWS = 16

test('a message with a table that fits still hosts her', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const props = { text: TABLE, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-table',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: TABLE_ROWS - 1, of: TABLE_ROWS } })
  expect(JSON.stringify(await ui.drawn())).toContain('Client')
  await ui.unmount()
})

test('a table too wide for the screen, which the terminal wraps, hosts nobody', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const wide = TABLE.replace('| one |', `| ${'word '.repeat(24)}|`)
  const props = { text: wide, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-wide-table',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: TABLE_ROWS - 1, of: TABLE_ROWS } })
  expect(JSON.stringify(await ui.drawn())).not.toContain('Client')
  await ui.unmount()
})

// An edit of eight lines, three lines of context either side: its summary
// line and 22 rows, the eight removed in red, the eight added in green.
const PATCH = [
  {
    oldStart: 7,
    oldLines: 14,
    newStart: 7,
    newLines: 14,
    lines: [
      ' const value7 = 7',
      ' const value8 = 8',
      ' const value9 = 9',
      ...Array.from({ length: 8 }, (_, i) => `-const value${10 + i} = ${10 + i} // a short line`),
      ...Array.from({ length: 8 }, (_, i) => `+const value${10 + i} = ${1000 + 100 * i} // a short line // scaled`),
      ' const a = 1',
      ' const b = 2',
      ' const c = 3',
    ],
  },
]
const DIFF_ROWS = 23

function diffProps() {
  return {
    tool_use_id: 'toolu_1',
    tool: 'Edit',
    output: { filePath: '/x.js', oldString: 'a', newString: 'b', structuredPatch: PATCH },
    isErrored: false,
  }
}

function configRow(key: string, value: string): ConfigRow {
  const row = { key, label: key, kind: 'choice' as const, value, isLocked: false }

  return { ...row, provider: { name: 'engine' } } as unknown as ConfigRow
}

function theme(name: string) {
  return { value: [configRow('theme', name)] }
}

// `/dance <args>` as typed at the prompt.
function dance(args: string) {
  return {
    command: 'dance',
    args,
    origin: { kind: 'composer' as const },
    presentation: { isFullscreen: true, columns: 100 },
  }
}

test('/dance 6 sets her height in the mod’s own /config row', async ($, on) => {
  const sets: { key: string; value: unknown }[] = []
  on('config.list', () => ({ value: [configRow('kami-dance.size', '4')] }))
  on('config.set', (_, e) => {
    sets.push({ key: e.key, value: e.value })

    return { value: e.value }
  })
  const { text } = await $.command.run(dance('6'))
  expect(sets).toEqual([{ key: 'kami-dance.size', value: '6' }])
  expect(text).toContain('6 rows tall')
})

// `octant`: a style no longer drawn, sextant being the one kept.
for (const args of ['9 giant', 'octant', '6 half']) {
  test(`/dance ${args}, a word it does not know, shows how to use it and changes nothing`, async ($, on) => {
    const sets: unknown[] = []
    on('config.set', (_, e) => {
      sets.push(e)

      return { value: e.value }
    })
    const { text } = await $.command.run(dance(args))
    expect(text).toContain('How to use /dance')
    expect(sets).toHaveLength(0)
  })
}

// The mod's own /config rows, each at the value given.
function modRows(values: Record<string, string>) {
  return { value: Object.entries(values).map(([field, value]) => configRow(`kami-dance.${field}`, value)) }
}

const ALL_ROWS = {
  show: 'on',
  size: '4',
  pictures: 'auto',
  places: 'all',
  walk: 'on',
  autoTheme: 'light',
}

test('/dance alone opens the settings menu with the keys, and closes it when open', async ($, on) => {
  const opened: unknown[] = []
  const closed: unknown[] = []
  let isOpen = false
  on('ui.panes', () => ({
    value: isOpen
      ? [{ id: 'kami-settings', title: 'kami-dance: settings', isShown: true, isFocused: true, isPlaced: true }]
      : [],
  }))
  on('ui.open', (_, e) => {
    opened.push(e)
    isOpen = true

    return { value: { isPlaced: true } }
  })
  on('ui.close', (_, e) => {
    closed.push(e)
    isOpen = false

    return { value: undefined }
  })
  const open = await $.command.run(dance(''))
  expect(open.text).toContain('Opened the dancer’s settings')
  // The person's line alone: the model never reads it.
  expect(open.isTextDisplayOnly).toBe(true)
  expect(opened).toHaveLength(1)
  expect(opened[0]).toMatchObject({ id: 'kami-settings', focus: true, closeOnEscape: true })
  // Closing says nothing, as Escape does.
  expect((await $.command.run(dance(''))).text).toBeUndefined()
  expect(closed).toHaveLength(1)
})

test('/dance off hides her at once and saves it; /dance on brings her back', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('config.list', () => modRows(ALL_ROWS))
  const sets: { key: string; value: unknown }[] = []
  on('config.set', (_, e) => {
    sets.push({ key: e.key, value: e.value })

    return { value: e.value }
  })
  const props = { text: TEXT, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-off',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: LAID_OUT - 1, of: LAID_OUT } })
  expect(JSON.stringify(await ui.drawn())).toContain('Client')

  expect((await $.command.run(dance('off'))).text).toContain('hidden')
  expect(sets).toEqual([{ key: 'kami-dance.show', value: 'off' }])
  await ui.redraw({ ...props, onScreen: { first: 0, last: LAID_OUT - 1, of: LAID_OUT } })
  expect(JSON.stringify(await ui.drawn())).not.toContain('Client')

  expect((await $.command.run(dance('on'))).text).toContain('shown')
  expect(sets[1]).toEqual({ key: 'kami-dance.show', value: 'on' })
  await ui.redraw({ ...props, onScreen: { first: 0, last: LAID_OUT - 1, of: LAID_OUT } })
  expect(JSON.stringify(await ui.drawn())).toContain('Client')
  await ui.unmount()
})

test('the dancer starts hidden where her /config row says off', { options: { show: 'off' } }, async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const props = { text: TEXT, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-hidden',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: LAID_OUT - 1, of: LAID_OUT } })
  expect(JSON.stringify(await ui.drawn())).not.toContain('Client')
  await ui.unmount()
})

const SETTINGS_PANE = {
  plugin: 'kami-dance',
  component: 'Pane',
  requestId: 'kami-settings',
  viewport: VIEW,
  props: {
    title: 'kami-dance: settings',
    isFocused: true,
    bodyColumns: 60,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 40 },
    view: {},
  },
} as const

// The text a Button draws: its children's.
async function buttonText(ui: { find(query: { key: string }): Promise<unknown> }, key: string): Promise<string> {
  return JSON.stringify(await ui.find({ key }))
}

test('the menu marks each setting as set, and a press saves the choice', { options: { size: '12' } }, async ($, on) => {
  const clock = mock.clock(on)
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('config.list', () => modRows({ ...ALL_ROWS, size: '12' }))
  const sets: { key: string; value: unknown }[] = []
  on('config.set', (_, e) => {
    sets.push({ key: e.key, value: e.value })

    return { value: e.value }
  })
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  // A button for each choice, the set one marked.
  for (const key of ['show-on', 'show-off', 'size-up', 'pictures-off', 'places-diffs', 'walk-off', 'autoTheme-dark']) {
    expect(await ui.find({ key })).toBeDefined()
  }
  // No choice of style: sextant is the one kept.
  expect(await ui.find({ key: 'style-sextant' })).toBeUndefined()
  expect(JSON.stringify(await ui.drawn())).not.toContain('Style')
  expect(await buttonText(ui, 'show-on')).toContain('● on')
  expect(await buttonText(ui, 'show-on')).toContain('"autoFocus":true')
  expect(await buttonText(ui, 'show-off')).toContain('○ off')
  expect(await buttonText(ui, 'places-all')).toContain('● all')
  expect(JSON.stringify(await ui.drawn())).toContain('12 rows')
  // A look at her as set: block characters here, the sextant sprite of her height.
  expect(await ui.find({ key: 'preview-sextant-12' })).toBeDefined()

  await ui.press({ key: 'places-diffs' })
  // Drawn at once, written when no press follows.
  expect(await buttonText(ui, 'places-diffs')).toContain('● diffs')
  expect(await buttonText(ui, 'places-all')).toContain('○ all')
  expect(sets).toHaveLength(0)
  await clock.advance(400)
  expect(sets).toEqual([{ key: 'kami-dance.places', value: 'diffs' }])

  // Once written, the reload is on its way: a press is written at once.
  await ui.press({ key: 'size-up' })
  expect(sets[1]).toEqual({ key: 'kami-dance.size', value: '13' })
  expect(JSON.stringify(await ui.drawn())).toContain('13 rows')
  expect(await ui.find({ key: 'preview-sextant-13' })).toBeDefined()
  // The choice already set writes nothing.
  await ui.press({ key: 'places-diffs' })
  expect(sets).toHaveLength(2)
  await ui.unmount()
})

test('a setting the engine refuses stays as it was, and says why', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('config.list', () => modRows(ALL_ROWS))
  on('config.set', () => ({ deny: 'locked by policy' }))
  const toasts: string[] = []
  on('ui.toast', (_, e) => {
    toasts.push(e.text)

    return { value: undefined }
  })
  const clock = mock.clock(on)
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  await ui.press({ key: 'walk-off' })
  await clock.advance(400)
  expect(toasts.join('\n')).toContain('locked by policy')
  expect(await buttonText(ui, 'walk-on')).toContain('● on')
  // Said under the rows too, in place of the keys, until the next press.
  let drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toContain("Couldn't save “Walking”: locked by policy")
  expect(drawn).not.toContain('↑↓ move')
  await ui.press({ key: 'places-diffs' })
  drawn = JSON.stringify(await ui.drawn())
  expect(drawn).not.toContain('locked by policy')
  expect(drawn).toContain('↑↓ move')
  await ui.unmount()
})

test('a setting fixed by claude --settings says where to change it', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('config.list', () => modRows(ALL_ROWS))
  on('config.set', () => ({ deny: 'Set by --settings for this session (pluginConfigs)' }))
  const clock = mock.clock(on)
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  await ui.press({ key: 'walk-off' })
  await clock.advance(400)
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toContain('“Walking” is fixed for this session by claude --settings')
  expect(drawn).not.toContain('pluginConfigs')
  await ui.unmount()
})

test('a run of presses is written once, after the last', async ($, on) => {
  const clock = mock.clock(on)
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('config.list', () => modRows(ALL_ROWS))
  const sets: { key: string; value: unknown }[] = []
  on('config.set', (_, e) => {
    sets.push({ key: e.key, value: e.value })

    return { value: e.value }
  })
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  for (let i = 0; i < 3; i++) {
    await ui.press({ key: 'size-up' })
    await clock.advance(150)
  }
  // Each press drawn at once, the height never going back.
  expect(JSON.stringify(await ui.drawn())).toContain('7 rows')
  expect(sets).toHaveLength(0)
  await clock.advance(400)
  expect(sets).toEqual([{ key: 'kami-dance.size', value: '7' }])
  await ui.unmount()
})

test('leaving Claude with a press still waiting writes it', async ($, on) => {
  mock.clock(on)
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('config.list', () => modRows(ALL_ROWS))
  const sets: { key: string; value: unknown }[] = []
  on('config.set', (_, e) => {
    sets.push({ key: e.key, value: e.value })

    return { value: e.value }
  })
  // Core's answer beneath the mod's hook.
  on('session.end', (_, e) => ({ sessionId: e.sessionId }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  await ui.press({ key: 'walk-off' })
  expect(sets).toHaveLength(0)
  await $.session.end({ reason: 'prompt_input_exit', sessionId: 's', resume: { id: 's' } })
  expect(sets).toEqual([{ key: 'kami-dance.walk', value: 'off' }])
  await ui.unmount()
})

test('the menu draws on every surface, its look at her in the terminal alone', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...SETTINGS_PANE, surface })
    expect(await ui.find({ key: 'walk-off' })).toBeDefined()
    // The terminal's pane closes by its ✕, Escape and /dance: no button of its own.
    expect(Boolean(await ui.find({ key: 'close' }))).toBe(surface !== 'terminal')
    expect(Boolean(await ui.find({ type: 'Client' }))).toBe(surface === 'terminal')
    await ui.unmount()
  }
})

test('in kitty the menu says she is a real picture and shows her first frame', async ($, on) => {
  on('env.get', (_, e) => ({ value: e.name === 'KITTY_WINDOW_ID' ? '1' : undefined }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  expect(JSON.stringify(await ui.drawn())).toContain('draws pictures, so she is a real picture')
  expect(JSON.stringify(await ui.find({ key: 'preview' }))).toContain('assets/png/f0000.png')
  await ui.unmount()
})

// The language the mod speaks: Claude's `language` setting first, then the
// locale; English where neither names Vietnamese.
function localeEnv(values: Record<string, string>) {
  return (_: unknown, e: { name: string }) => ({ value: values[e.name] })
}

test('under a Vietnamese locale the menu and /dance speak Vietnamese', async ($, on) => {
  on('env.get', localeEnv({ LANG: 'vi_VN.UTF-8' }))
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  expect(await buttonText(ui, 'show-on')).toContain('● hiện')
  expect(await buttonText(ui, 'places-all')).toContain('● mọi nơi')
  expect(JSON.stringify(await ui.drawn())).toContain('Esc đóng')
  await ui.unmount()
  expect((await $.command.run(dance('9 giant'))).text).toContain('Cách dùng /dance')
})

test('Claude’s language setting outranks the locale, either way', async ($, on) => {
  on('env.get', localeEnv({ LANG: 'vi_VN.UTF-8' }))
  on('settings.read', () => ({ value: { language: 'english' } }))
  expect((await $.command.run(dance('9 giant'))).text).toContain('How to use /dance')
})

for (const language of ['vietnamese', 'Tiếng Việt']) {
  test(`a language setting of ${language} speaks Vietnamese`, async ($, on) => {
    on('env.get', localeEnv({ LANG: 'en_US.UTF-8' }))
    on('settings.read', () => ({ value: { language } }))
    expect((await $.command.run(dance('9 giant'))).text).toContain('Cách dùng /dance')
  })
}

test('with no language set and a C or English locale, English', async ($, on) => {
  on('env.get', localeEnv({ LC_ALL: 'C.UTF-8', LANG: 'en_US.UTF-8' }))
  expect((await $.command.run(dance('9 giant'))).text).toContain('How to use /dance')
})

// Inside tmux, TERM_PROGRAM and TERM are tmux's own: the engine knows whether
// tmux passes pictures through, and says how to turn it on when it does not.
function tmuxEnv(_: unknown, e: { name: string }) {
  return { value: e.name === 'TERM_PROGRAM' ? 'tmux' : e.name === 'TERM' ? 'tmux-256color' : undefined }
}

test('inside tmux she asks the engine, and stays a picture where it draws one', async ($, on) => {
  const clock = mock.clock(on)
  on('env.get', tmuxEnv)
  on('ui.blit', () => ({ value: {} }))
  const props = { text: TEXT, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-tmux',
    viewport: VIEW,
    props,
  })
  const onScreen = { first: 0, last: LAID_OUT - 1, of: LAID_OUT }
  await ui.redraw({ ...props, onScreen })
  await clock.advance(1000)
  await ui.redraw({ ...props, onScreen })
  expect(await ui.find({ type: 'Image' })).toBeDefined()
  await ui.unmount()
})

test('inside tmux without passthrough she turns to sextants and says Claude Code’s steps', async ($, on) => {
  const clock = mock.clock(on)
  on('env.get', tmuxEnv)
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('ui.blit', () => ({ value: { deny: 'tmux holds images back', fix: 'tmux-passthrough' } }))
  const lines: string[] = []
  on('ui.log', (_, e) => {
    lines.push(e.text)

    return { value: undefined }
  })
  const props = { text: TEXT, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-tmux-off',
    viewport: VIEW,
    props,
  })
  const onScreen = { first: 0, last: LAID_OUT - 1, of: LAID_OUT }
  await ui.redraw({ ...props, onScreen })
  await clock.advance(1000)
  await ui.redraw({ ...props, onScreen })
  expect(await ui.find({ type: 'Image' })).toBeUndefined()
  expect(lines).toHaveLength(1)
  // Claude heads the line with the mod's name: the line does not say it again.
  expect(lines[0]).toStartWith('Claude doesn\'t draw pictures here')
  // On one row (Claude draws a newline in a chat line as a mark), the commands quoted.
  expect(lines[0]).not.toContain('\n')
  expect(lines[0]).toContain('"tmux set -g allow-passthrough on" and "tmux set -g focus-events on"')
  expect(lines[0]).toContain('detach and attach')
  await ui.unmount()
})

// Claude Code 2.1.346 says tmux in words, with no fix code; a probe answered by
// a multiplexer names it. Each gets the mod's own steps, not Claude's run-on.
for (const [name, deny, says] of [
  [
    'in words',
    'the Image draws its alt here: tmux does not know which terminal is outside it, so Claude Code draws no ' +
      'images here: attach tmux from kitty 0.28 or later, Ghostty, or iTerm2 3.5 or later, run `tmux set -g ' +
      'allow-passthrough on` and `tmux set -g focus-events on`, detach and attach again, then restart Claude Code',
    '"tmux set -g allow-passthrough on"',
  ],
  [
    'by its probe',
    'the Image draws its alt here: the terminal draws neither kitty placeholder images (probe: no reply to the ' +
      'graphics query) nor iTerm2 inline images (probe: XTVERSION tmux 3.4)',
    '"tmux set -g allow-passthrough on"',
  ],
  [
    'as zellij by its probe',
    'the Image draws its alt here: the terminal draws neither kitty placeholder images (probe: no reply to the ' +
      'graphics query) nor iTerm2 inline images (probe: XTVERSION zellij 0.41)',
    'Claude is running inside zellij',
  ],
] as const) {
  test(`a multiplexer named ${name} gets its steps one command a line`, async ($, on) => {
    const clock = mock.clock(on)
    on('env.get', kitty)
    on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
    on('ui.blit', () => ({ value: { deny } }))
    const lines: string[] = []
    on('ui.log', (_, e) => {
      lines.push(e.text)

      return { value: undefined }
    })
    const props = { text: TEXT, isFirstOfReply: true }
    const ui = await $.ui.mount({
      plugin: 'kami-dance',
      surface: 'terminal',
      component: 'AssistantMessage',
      requestId: `msg-${name}`,
      viewport: VIEW,
      props,
    })
    const onScreen = { first: 0, last: LAID_OUT - 1, of: LAID_OUT }
    await ui.redraw({ ...props, onScreen })
    await clock.advance(1000)
    await ui.redraw({ ...props, onScreen })
    expect(lines).toHaveLength(1)
    expect(lines[0]).toContain(says)
    expect(lines[0]).not.toContain('`')
    expect(lines[0]).not.toContain('probe:')
    await ui.unmount()
  })
}

// The engine's answer to a swap under herdr when Claude was not told to draw
// pictures there (2.1.33x).
test('the menu in a narrow pane puts each label above its choices', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const ui = await $.ui.mount({
    ...SETTINGS_PANE,
    surface: 'terminal',
    props: { ...SETTINGS_PANE.props, bodyColumns: 28 },
  })
  expect(await ui.find({ key: 'walk-off' })).toBeDefined()
  expect(JSON.stringify(await ui.drawn())).toContain('"paddingLeft":2')
  await ui.unmount()
})

// Beside the chat she stands at the right of the rows, on her stand, where
// she fits (the rows are 41 cells: 12 for labels, 29 for [ − ] 15 rows [ + ]
// (3 to 15)); else under them at the right. The rows never move.
test('beside the chat she stands at the right of the rows, on her stand', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  const drawn = JSON.stringify(await ui.drawn())
  expect(await ui.find({ key: 'her' })).toBeDefined()
  expect(drawn).toContain('▔▔▔▔')
  expect(drawn).not.toContain('"justifyContent":"flex-end"')
  // Her look comes before the keys and the notes.
  expect(drawn.indexOf('preview-sextant-4')).toBeLessThan(drawn.indexOf('↑↓ move'))
  expect(drawn.indexOf('↑↓ move')).toBeLessThan(drawn.indexOf('Saved for every later session'))
  await ui.unmount()
})

test('in a dock too narrow for her beside the rows she stands under them', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const ui = await $.ui.mount({
    ...SETTINGS_PANE,
    surface: 'terminal',
    props: { ...SETTINGS_PANE.props, bodyColumns: 48 },
  })
  expect(await ui.find({ key: 'her' })).toBeDefined()
  expect(JSON.stringify(await ui.drawn())).toContain('"justifyContent":"flex-end"')
  await ui.unmount()
})

test('a tall real picture stands under the rows in a 60-cell dock', { options: { size: '12' } }, async ($, on) => {
  on('env.get', kitty)
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  expect(JSON.stringify(await ui.find({ key: 'preview' }))).toContain('"columns":21')
  expect(JSON.stringify(await ui.drawn())).toContain('"justifyContent":"flex-end"')
  await ui.unmount()
})

// Above the prompt the pane has a few rows (6 in an 80 x 26 terminal): the
// rows, her and a short line with the keys side by side, the notes left out.
const INLINE = { ...SETTINGS_PANE.props, placement: 'inline' as const, bodyColumns: 78, scroll: { offset: 0, bodyRows: 6 } }

test('above the prompt the rows, her and a short line sit side by side', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal', props: INLINE })
  const drawn = JSON.stringify(await ui.drawn())
  expect(await ui.find({ key: 'her' })).toBeDefined()
  expect(drawn).toContain('Block characters: this terminal')
  // 26 cells beside her: the keys as far as they fit (the chat line above has them all).
  expect(drawn).toContain('↑↓ move · ←→ change')
  expect(drawn).toContain('"height":6')
  expect(drawn).not.toContain('Saved for every later session')
  expect(drawn).not.toContain('Ghostty, kitty')
  await ui.unmount()
})

test('above the prompt she is left out where she is taller than its rows', { options: { size: '12' } }, async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal', props: INLINE })
  expect(await ui.find({ key: 'her' })).toBeUndefined()
  expect(JSON.stringify(await ui.drawn())).toContain('12 rows tall: see her in the chat.')
  await ui.unmount()
})

test('above the prompt a refusal points to the fix in the chat, at full strength', async ($, on) => {
  const clock = mock.clock(on)
  on('env.get', tmuxEnv)
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('ui.blit', () => ({ value: { deny: 'tmux holds images back', fix: 'tmux-passthrough' } }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal', props: INLINE })
  await clock.advance(1000)
  await ui.redraw(INLINE)
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toContain('the fix is in the chat above')
  expect(drawn).not.toContain('tmux set -g allow-passthrough on')
  await ui.unmount()
})

test('beside the chat a tmux refusal gives the commands one a line', async ($, on) => {
  const clock = mock.clock(on)
  on('env.get', tmuxEnv)
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('ui.blit', () => ({ value: { deny: 'tmux holds images back', fix: 'tmux-passthrough' } }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  await clock.advance(1000)
  await ui.redraw(SETTINGS_PANE.props)
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toContain('\\n  tmux set -g allow-passthrough on\\n  tmux set -g focus-events on\\n')
  await ui.unmount()
})

// 80 x 20 gives the pane above the prompt 4 rows: the notes name the rows out
// of view, and keep to the window as it scrolls.
test('above the prompt in 4 rows the notes name the settings out of view', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('config.list', () => theme('auto'))
  const short = { ...INLINE, scroll: { offset: 0, bodyRows: 4 } }
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal', props: short })
  let drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toContain('↓ Walking, Terminal')
  expect(drawn).not.toContain('↑ Dancer')
  expect(await ui.find({ key: 'her' })).toBeUndefined()
  await ui.redraw({ ...short, scroll: { offset: 2, bodyRows: 4 } })
  drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toContain('↑ Dancer, Height')
  expect(drawn).not.toContain('↓ Walking')
  await ui.unmount()
})

test('under a theme that is not auto, the Terminal row says it is idle, with nothing to press', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('config.list', () => theme('dark'))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toContain('used only with the auto theme')
  expect(await ui.find({ key: 'autoTheme-light' })).toBeUndefined()
  expect(await ui.find({ key: 'autoTheme-dark' })).toBeUndefined()
  expect(drawn).not.toContain('Terminal: under the auto theme')
  await ui.unmount()
})

// Her colour: the pale pink on a dark ground, the same hue deeper on a light
// one (1.74:1 against 5.75:1 on the menu's #f5f5f5).
for (const [name, accent, other] of [
  ['light', '#a8336b', '#f2a6c8'],
  ['light-daltonized', '#a8336b', '#f2a6c8'],
  ['dark', '#f2a6c8', '#a8336b'],
] as const) {
  test(`under the ${name} theme the menu marks what is set in ${accent}`, async ($, on) => {
    on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
    on('config.list', () => theme(name))
    const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
    expect(await buttonText(ui, 'show-on')).toContain(accent)
    expect(JSON.stringify(await ui.drawn())).not.toContain(other)
    await ui.unmount()
  })
}

// Under the auto theme Claude does not say whether the terminal is light or
// dark: what is set takes the terminal's own colour, bold beside its ●.
test('under the auto theme the menu marks what is set without her colour', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('config.list', () => theme('auto'))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  const set = await buttonText(ui, 'show-on')
  expect(set).toContain('● on')
  expect(set).toContain('"bold":true')
  expect(set).not.toContain('#a8336b')
  expect(set).not.toContain('#f2a6c8')
  // Her stand keeps the pale pink it always had there.
  expect(JSON.stringify(await ui.find({ key: 'her' }))).toContain('#f2a6c8')
  await ui.unmount()
})

for (const args of ['help', '?']) {
  test(`/dance ${args} shows how to use it, and no error`, async $ => {
    const { text } = await $.command.run(dance(args))
    expect(text).toStartWith('How to use /dance:')
  })
}

test('the menu says when Claude is not in fullscreen mode, at full strength', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const ui = await $.ui.mount({
    ...SETTINGS_PANE,
    surface: 'terminal',
    viewport: { ...VIEW, isFullscreen: false },
  })
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toContain('type /tui fullscreen')
  expect(drawn).not.toContain('Smoothness')
  await ui.unmount()
})

test('with Reduce motion on, the menu says she holds still instead of a Smoothness to come', async ($, on) => {
  on('env.get', kitty)
  on('settings.read', () => ({ value: { prefersReducedMotion: true } }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toContain('Reduce motion is on')
  expect(drawn).not.toContain('Smoothness')
  await ui.unmount()
})

// Beside a row's choices, what she is where it is not what is set.
test('the Pictures row says what she is here: blocks in a terminal without pictures', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toContain('· blocks')
  expect(drawn).not.toContain('· real picture')
  await ui.unmount()
})

test('the Pictures row says she is a real picture in kitty', async ($, on) => {
  on('env.get', kitty)
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  expect(JSON.stringify(await ui.drawn())).toContain('· real picture')
  await ui.unmount()
})

test('with Reduce motion on, Walking on says it is paused', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('settings.read', () => ({ value: { prefersReducedMotion: true } }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  expect(JSON.stringify(await ui.drawn())).toContain('· paused')
  await ui.unmount()
})

test('with her hidden the menu shows no look at her and says how to bring her back', { options: { show: 'off' } }, async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toContain('She is hidden: Dancer ● on brings her back.')
  expect(await ui.find({ key: 'her' })).toBeUndefined()
  expect(drawn).not.toContain('· blocks')
  await ui.unmount()
})

test('each button is named for its row and says which choice is set', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'desktop' })
  expect(await buttonText(ui, 'show-on')).toContain('Dancer: on, set')
  expect(await buttonText(ui, 'show-off')).toContain('Dancer: off')
  expect(await buttonText(ui, 'show-off')).not.toContain('off, set')
  expect(await buttonText(ui, 'size-up')).toContain('Height 4 rows: one row taller')
  await ui.unmount()
})

test('with pictures forced on in a terminal it does not know, the menu says they are forced', async ($, on) => {
  on('env.get', (_, e) => ({ value: e.name === 'CLAUDE_CODE_FORCE_TERMINAL_IMAGES' ? '1' : undefined }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  expect(JSON.stringify(await ui.drawn())).toContain('Pictures are forced on')
  await ui.unmount()
})

test('in Windows Terminal the menu names it and says which font draws her', async ($, on) => {
  on('env.get', (_, e) => ({ value: e.name === 'WT_SESSION' ? 'abc' : undefined }))
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toContain('This terminal (Windows Terminal)')
  expect(drawn).toContain('Cascadia Mono')
  await ui.unmount()
})

for (const [args, says] of [
  ['20', '“20” isn\'t a height: 3 to 15.'],
  ['giant', '/dance doesn\'t know “giant”.'],
  ['on off', 'Use at most one height and one of on, off: /dance on 6.'],
]) {
  test(`/dance ${args} says what was wrong before how to use it`, async $ => {
    const { text } = await $.command.run(dance(args ?? ''))
    expect(text).toStartWith(says ?? '')
    expect(text).toContain('How to use /dance')
  })
}

test('the smallest height pressed smaller says so', { options: { size: '3' } }, async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const toasts: string[] = []
  on('ui.toast', (_, e) => {
    toasts.push(e.text)

    return { value: undefined }
  })
  const ui = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  await ui.press({ key: 'size-down' })
  expect(toasts).toEqual(['3 rows is the smallest.'])
  await ui.unmount()
})

const HERDR_REFUSAL =
  'the Image draws its alt here: the terminal draws neither kitty placeholder images (env: terminal=herdr, ' +
  'not asked yet) nor iTerm2 inline images (yes only on an XTVERSION reply naming iTerm2 3.5 or later)'

function herdrEnv(_: unknown, e: { name: string }) {
  return { value: e.name === 'TERM_PROGRAM' ? 'herdr' : e.name === 'TERM' ? 'xterm-256color' : undefined }
}

test('under herdr, where Claude draws her picture’s alt, she turns to sextants and says the fix once', async ($, on) => {
  const clock = mock.clock(on)
  on('env.get', herdrEnv)
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('ui.blit', () => ({ value: { deny: HERDR_REFUSAL } }))
  const lines: string[] = []
  on('ui.log', (_, e) => {
    lines.push(e.text)

    return { value: undefined }
  })
  const props = { text: TEXT, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-herdr',
    viewport: VIEW,
    props,
  })
  const onScreen = { first: 0, last: LAID_OUT - 1, of: LAID_OUT }
  await ui.redraw({ ...props, onScreen })
  expect(await ui.find({ type: 'Image' })).toBeDefined()

  await clock.advance(1000)
  await ui.redraw({ ...props, onScreen })
  expect(await ui.find({ type: 'Image' })).toBeUndefined()
  expect(JSON.stringify(await ui.drawn({ in: 'dancer' }))).toContain('▀')
  expect(lines).toHaveLength(1)
  expect(lines[0]).toStartWith('Claude doesn\'t draw pictures here')
  expect(lines[0]).toContain('export CLAUDE_CODE_FORCE_TERMINAL_IMAGES=1')
  expect(lines[0]).toContain('~/.zshrc')

  // The menu says so, and shows her in sextants.
  const menu = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  expect(JSON.stringify(await menu.drawn())).toContain('CLAUDE_CODE_FORCE_TERMINAL_IMAGES')
  expect(await menu.find({ type: 'Image' })).toBeUndefined()
  await menu.unmount()
  await ui.unmount()
})

test('under herdr with pictures forced on, she stays a picture', async ($, on) => {
  const clock = mock.clock(on)
  on('env.get', (_, e) => (e.name === 'CLAUDE_CODE_FORCE_TERMINAL_IMAGES' ? { value: '1' } : herdrEnv(_, e)))
  on('ui.blit', () => ({ value: {} }))
  const props = { text: TEXT, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-herdr-forced',
    viewport: VIEW,
    props,
  })
  const onScreen = { first: 0, last: LAID_OUT - 1, of: LAID_OUT }
  await ui.redraw({ ...props, onScreen })
  await clock.advance(1000)
  await ui.redraw({ ...props, onScreen })
  expect(await ui.find({ type: 'Image' })).toBeDefined()
  await ui.unmount()
})

test('the menu under herdr asks the engine, and on a refusal says the fix', async ($, on) => {
  const clock = mock.clock(on)
  on('env.get', herdrEnv)
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('ui.blit', () => ({ value: { deny: HERDR_REFUSAL } }))
  on('ui.log', () => ({ value: undefined }))
  const menu = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  expect(await menu.find({ key: 'preview' })).toBeDefined()
  await clock.advance(500)
  await menu.redraw(SETTINGS_PANE.props)
  expect(JSON.stringify(await menu.drawn())).toContain('CLAUDE_CODE_FORCE_TERMINAL_IMAGES')
  expect(await menu.find({ type: 'Image' })).toBeUndefined()
  await menu.unmount()
})

// A background session (claude --bg), viewed with claude attach: the viewer
// may join a picture halfway and print its base64 as text (2.1.334).
function backgroundEnv(_: unknown, e: { name: string }) {
  const values: Record<string, string> = {
    KITTY_WINDOW_ID: '1',
    CLAUDE_CODE_FORCE_TERMINAL_IMAGES: '1',
    CLAUDE_CODE_SESSION_KIND: 'bg',
  }

  return { value: values[e.name] }
}

test('in a background session she is drawn in block characters, even with pictures forced', async ($, on) => {
  on('env.get', backgroundEnv)
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const blits: unknown[] = []
  on('ui.blit', (_, e) => {
    blits.push(e)

    return { value: {} }
  })
  const props = { text: TEXT, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-bg',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: LAID_OUT - 1, of: LAID_OUT } })
  expect(await ui.find({ type: 'Image' })).toBeUndefined()
  expect(JSON.stringify(await ui.drawn({ in: 'dancer' }))).toContain('▀')
  expect(blits).toHaveLength(0)
  await ui.unmount()
})

test('the menu in a background session says why she is in block characters', async ($, on) => {
  on('env.get', backgroundEnv)
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const menu = await $.ui.mount({ ...SETTINGS_PANE, surface: 'terminal' })
  expect(JSON.stringify(await menu.drawn())).toContain('claude --bg')
  expect(await menu.find({ type: 'Image' })).toBeUndefined()
  await menu.unmount()
})

test('with pictures off, kitty draws her in block characters', { options: { pictures: 'off' } }, async ($, on) => {
  on('env.get', (_, e) => ({ value: e.name === 'KITTY_WINDOW_ID' ? '1' : undefined }))
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const props = { text: TEXT, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-blocks',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: LAID_OUT - 1, of: LAID_OUT } })
  expect(await ui.find({ type: 'Image' })).toBeUndefined()
  expect(JSON.stringify(await ui.drawn({ in: 'dancer' }))).toContain('▀')
  await ui.unmount()
})

test('dancing in diffs only, a message hosts nobody', { options: { places: 'diffs' } }, async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const props = { text: TEXT, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-places',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: LAID_OUT - 1, of: LAID_OUT } })
  expect(JSON.stringify(await ui.drawn())).not.toContain('Client')
  await ui.unmount()
})

test(
  'with walking off, at height 7 in kitty she dances at the right end and stays',
  { options: { size: '7', walk: 'off' }, timeoutMs: 60000 },
  async ($, on) => {
    const clock = mock.clock(on)
    on('env.get', kitty)
    withPictures(on)
    const xs: number[] = []
    on('ui.blit', (_, e) => {
      xs.push(herX(readPng(sourceOf(e), 1)))

      return { value: {} }
    })
    const props = { text: SHORT, isFirstOfReply: true }
    const ui = await $.ui.mount({
      plugin: 'kami-dance',
      surface: 'terminal',
      component: 'AssistantMessage',
      requestId: 'msg-still',
      viewport: VIEW,
      props,
    })
    await ui.redraw({ ...props, onScreen: { first: 0, last: SHORT_ROWS - 1, of: SHORT_ROWS } })
    const right = readPng(((await ui.find({ key: 'dancer' })) as unknown as ImageNode).props.source.png).width - 170
    for (let s = 0; s < 12; s++) {
      await clock.advance(1000)
    }
    expect(new Set(xs)).toEqual(new Set([right]))
    // Sixty drawings a second, a frame each.
    expect(xs.length).toBeGreaterThan(680)
    expect(xs.length).toBeLessThan(740)
    await ui.unmount()
  },
)

// Where the viewer asked for less motion (the terminal's reduce-motion
// setting) she stops where she is and holds one drawing.
test(
  'asked for less motion, in kitty she stops walking and holds one drawing',
  { options: { size: '7' }, timeoutMs: 60000 },
  async ($, on) => {
    const clock = mock.clock(on)
    on('env.get', kitty)
    withPictures(on)
    const sent: { x: number; png: string }[] = []
    on('ui.blit', (_, e) => {
      sent.push({ x: herX(readPng(sourceOf(e), 1)), png: sourceOf(e) })

      return { value: {} }
    })
    const props = { text: TEXT, isFirstOfReply: true }
    const ui = await $.ui.mount({
      plugin: 'kami-dance',
      surface: 'terminal',
      component: 'AssistantMessage',
      requestId: 'msg-reduced',
      viewport: VIEW,
      props,
    })
    const onScreen = { first: 0, last: LAID_OUT - 1, of: LAID_OUT }
    await ui.redraw({ ...props, onScreen })
    await clock.advance(1000)
    expect(sent.length).toBeGreaterThan(30)

    // The pulse beside her hears it on its next frame, and says so.
    await ui.setMotionReduced(true)
    await ui.advance(16)
    await clock.advance(500)
    await ui.redraw({ ...props, onScreen })
    const held = sent.length
    for (let s = 0; s < 10; s++) {
      await clock.advance(1000)
    }
    // Ten seconds on, nothing new: no walk, no other drawing.
    expect(sent.length - held).toBeLessThanOrEqual(1)

    // Asked no more, she dances on.
    await ui.setMotionReduced(false)
    await ui.advance(16)
    await clock.advance(1000)
    expect(sent.length - held).toBeGreaterThan(30)
    await ui.unmount()
  },
)

test('asked for less motion, in block characters she holds one frame', async ($, on) => {
  const clock = mock.clock(on)
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const props = { text: TEXT, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-reduced-blocks',
    viewport: VIEW,
    props,
  })
  const onScreen = { first: 0, last: LAID_OUT - 1, of: LAID_OUT }
  await ui.redraw({ ...props, onScreen })
  await ui.setMotionReduced(true)
  await ui.advance(100)
  await clock.advance(500)
  await ui.redraw({ ...props, onScreen })
  const first = JSON.stringify(await ui.drawn())
  const frame = JSON.stringify(await ui.drawn({ in: 'dancer' }))
  for (let s = 0; s < 6; s++) {
    await clock.advance(1000)
    await ui.redraw({ ...props, onScreen })
    await ui.advance(1000)
    expect(JSON.stringify(await ui.drawn())).toBe(first)
    expect(JSON.stringify(await ui.drawn({ in: 'dancer' }))).toBe(frame)
  }
  await ui.unmount()
})

// In a tab of herdr nobody looks at, or behind another window, she costs
// nothing: she holds one drawing until the window has the focus again.
test(
  'in a window without the focus, in kitty she holds one drawing, and dances on once it is back',
  { options: { size: '7' }, timeoutMs: 60000 },
  async ($, on) => {
    const clock = mock.clock(on)
    on('env.get', kitty)
    withPictures(on)
    const sent: { x: number; png: string }[] = []
    on('ui.blit', (_, e) => {
      sent.push({ x: herX(readPng(sourceOf(e), 1)), png: sourceOf(e) })

      return { value: {} }
    })
    const props = { text: TEXT, isFirstOfReply: true }
    const ui = await $.ui.mount({
      plugin: 'kami-dance',
      surface: 'terminal',
      component: 'AssistantMessage',
      requestId: 'msg-away',
      viewport: VIEW,
      props,
    })
    const onScreen = { first: 0, last: LAID_OUT - 1, of: LAID_OUT }
    await ui.redraw({ ...props, onScreen })
    await clock.advance(1000)
    expect(sent.length).toBeGreaterThan(30)

    // The pulse beside her hears it on its next frame, and says so.
    await ui.setWindowFocused(false)
    await ui.advance(16)
    await clock.advance(500)
    await ui.redraw({ ...props, onScreen })
    const held = sent.length
    for (let s = 0; s < 10; s++) {
      await clock.advance(1000)
    }
    // Ten seconds on, nothing new: no walk, no other drawing.
    expect(sent.length - held).toBeLessThanOrEqual(1)

    // Looked at again, she dances on.
    await ui.setWindowFocused(true)
    await ui.advance(16)
    await clock.advance(1000)
    expect(sent.length - held).toBeGreaterThan(30)
    await ui.unmount()
  },
)

test('in a window without the focus, in block characters she holds one frame', async ($, on) => {
  const clock = mock.clock(on)
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const props = { text: TEXT, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-away-blocks',
    viewport: VIEW,
    props,
  })
  const onScreen = { first: 0, last: LAID_OUT - 1, of: LAID_OUT }
  await ui.redraw({ ...props, onScreen })
  await ui.setWindowFocused(false)
  await ui.advance(100)
  await clock.advance(500)
  await ui.redraw({ ...props, onScreen })
  const first = JSON.stringify(await ui.drawn())
  const frame = JSON.stringify(await ui.drawn({ in: 'dancer' }))
  for (let s = 0; s < 6; s++) {
    await clock.advance(1000)
    await ui.redraw({ ...props, onScreen })
    await ui.advance(1000)
    expect(JSON.stringify(await ui.drawn())).toBe(first)
    expect(JSON.stringify(await ui.drawn({ in: 'dancer' }))).toBe(frame)
  }
  await ui.unmount()
})

// The red rows' colour under each theme she knows: `auto` taken as light.
for (const [name, red] of [
  ['auto', '#ffdcdc'],
  ['light', '#ffdcdc'],
  ['dark', '#3d0100'],
]) {
  test(`under the ${name} theme a diff hosts her in its coloured rows, her empty cells in their colour`, async ($, on) => {
    on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
    on('config.list', () => theme(name ?? ''))
    const props = diffProps()
    const ui = await $.ui.mount({
      plugin: 'kami-dance',
      surface: 'terminal',
      component: 'ToolResult',
      requestId: 'toolu_1',
      viewport: VIEW,
      props,
    })
    await ui.redraw({ ...props, onScreen: { first: 0, last: DIFF_ROWS - 1, of: DIFF_ROWS } })
    // Her four rows (7-10) are red ones, and her stand is on the last red row.
    const grounds = JSON.stringify(Array.from({ length: 4 }, () => red))
    expect(JSON.stringify(await ui.find({ key: 'dancer' }))).toContain(`"grounds":${grounds}`)
    await ui.unmount()
  })
}

test('under the auto theme, set to a dark ground, a diff paints her empty cells dark red', { options: { autoTheme: 'dark' } }, async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('config.list', () => theme('auto'))
  const props = diffProps()
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'ToolResult',
    requestId: 'toolu_1',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: DIFF_ROWS - 1, of: DIFF_ROWS } })
  expect(JSON.stringify(await ui.find({ key: 'dancer' }))).toContain('"grounds":["#3d0100"')
  await ui.unmount()
})

test('a diff hosts her where her stand rests on its longest line', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('config.list', () => theme('auto'))
  const props = diffProps()
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'ToolResult',
    requestId: 'toolu_1',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: DIFF_ROWS - 1, of: DIFF_ROWS } })
  // Her stand rests on the first green line, the longest (56 columns): she
  // starts at its right end. Floating, she would stop 2 columns short of
  // where the coloured rows end, 7 short of the edge: at 84.
  expect(await leftOf(ui)).toBe(49)
  expect(await topOf(ui, DIFF_ROWS)).toBe(7)
  expect(JSON.stringify(await ui.drawn())).toContain('▔')
  await ui.unmount()
})

test('under a theme whose diff colours she does not know, she keeps to the uncoloured rows', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('config.list', () => theme('light-ansi'))
  const props = diffProps()
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'ToolResult',
    requestId: 'toolu_1',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: DIFF_ROWS - 1, of: DIFF_ROWS } })
  // The summary and the three lines of context above the red rows, standing
  // on the first red one.
  expect(await topOf(ui, DIFF_ROWS)).toBe(0)
  expect(JSON.stringify(await ui.drawn())).not.toContain('grounds')
  await ui.unmount()
})

// Two long lines of context around two removed lines and three added, all
// short: the one room for her is rows 2-5, two red rows then two green, her
// stand on the last green row, resting on the long line under it.
const CROSSING = [
  {
    oldStart: 1,
    oldLines: 4,
    newStart: 1,
    newLines: 5,
    lines: [` ${'x'.repeat(80)}`, '-a', '-b', '+c', '+d', '+e', ` ${'y'.repeat(80)}`],
  },
]
const CROSSING_ROWS = 8

function crossingProps(patch = CROSSING) {
  return {
    tool_use_id: 'toolu_3',
    tool: 'Edit',
    output: { filePath: '/x.js', oldString: 'a', newString: 'b', structuredPatch: patch },
    isErrored: false,
  }
}

test('in kitty, over red and green rows, her picture is a strip a colour, each swapped', async ($, on) => {
  const clock = mock.clock(on)
  on('env.get', kitty)
  withPictures(on)
  on('config.list', () => theme('light'))
  const swapped = new Map<string, string>()
  on('ui.blit', (_, e) => {
    swapped.set(e.key, sourceOf(e))

    return { value: {} }
  })
  const props = crossingProps()
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'ToolResult',
    requestId: 'toolu_3',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: CROSSING_ROWS - 1, of: CROSSING_ROWS } })
  expect(await topOf(ui, CROSSING_ROWS)).toBe(2)
  // A strip for the two red rows and one for the two green and her stand's,
  // each a box of its rows' colour holding the picture's rows for it.
  const red = (await ui.find({ key: 'ground-dancer' })) as unknown as { props: { backgroundColor?: string; height: number } }
  const green = (await ui.find({ key: 'ground-dancer-1' })) as unknown as { props: { backgroundColor?: string; height: number } }
  expect([red.props.backgroundColor, red.props.height]).toEqual(['#ffdcdc', 2])
  expect([green.props.backgroundColor, green.props.height]).toEqual(['#dcffdc', 3])
  const top = readPng(((await ui.find({ key: 'dancer' })) as unknown as ImageNode).props.source.png)
  const bottom = readPng(((await ui.find({ key: 'dancer-1' })) as unknown as ImageNode).props.source.png)
  // Height 4: 48 pixels a row; the bottom strip ends with her stand's row.
  expect([top.height, bottom.height]).toEqual([96, 144])
  const x = herX(top)
  expect(herX(bottom)).toBe(x)
  expect(bottom.pixel(x + 1, 143)).toEqual([0, 255, 0, 255])
  expect(await ui.findAll({ type: 'Image' })).toHaveLength(2)
  await clock.advance(200)
  expect([...swapped.keys()].sort()).toEqual(['dancer', 'dancer-1'])
  expect(readPng(swapped.get('dancer-1') ?? '').height).toBe(144)
  await ui.unmount()
})

// How far in from its box's sides the terminal draws a picture Claude places
// by Unicode placeholders (kitty's U=1): fitted keeping its shape, centred
// (Ghostty 1.4.0, src/terminal/kitty/graphics_unicode.zig). Where it is more
// than none, the box's ground shows above and below a strip, a line across
// her where a diff's rows change colour.
function insetOf(picture: { width: number; height: number }, node: ImageNode, cell: { width: number; height: number }) {
  const boxW = node.props.columns * cell.width
  const boxH = node.props.rows * cell.height
  if (picture.width * boxH > picture.height * boxW) {
    return { x: 0, y: (boxH - (picture.height * boxW) / picture.width) / 2 }
  }

  return { x: (boxW - (picture.width * boxH) / picture.height) / 2, y: 0 }
}

// Ghostty cells taller and wider than the 1:2 she is drawn for.
for (const cell of [
  { width: 10, height: 22 },
  { width: 11, height: 20 },
]) {
  test(`in cells ${cell.width} x ${cell.height}, each strip is its box's shape, so no ground shows across her`, async ($, on) => {
    on('env.get', kitty)
    withPictures(on)
    on('config.list', () => theme('light'))
    on('state.get', (_, e) => {
      const ref: { plugin: string; key: string } = e
      return {
        value: ref.plugin === 'engine' && ref.key === 'cellPixels' ? { value: cell, version: 1 } : { value: undefined, version: 0 },
      }
    })
    const props = crossingProps()
    const ui = await $.ui.mount({
      plugin: 'kami-dance',
      surface: 'terminal',
      component: 'ToolResult',
      requestId: 'toolu_3',
      viewport: VIEW,
      props,
    })
    await ui.redraw({ ...props, onScreen: { first: 0, last: CROSSING_ROWS - 1, of: CROSSING_ROWS } })
    const nodes = (await ui.findAll({ type: 'Image' })) as unknown as ImageNode[]
    expect(nodes).toHaveLength(2)
    for (const node of nodes) {
      const inset = insetOf(readPng(node.props.source.png, 1), node, cell)
      expect(inset.x).toBeLessThan(0.5)
      expect(inset.y).toBeLessThan(0.5)
    }
    // She stands on her stand, all of her in the strips.
    const [top, bottom] = nodes.map(node => readPng(node.props.source.png))
    if (top === undefined || bottom === undefined) {
      throw new Error('two strips')
    }
    // Her pixel: the left edge of her drawing in any row, room above her
    // head where the cells are taller than she is drawn for.
    const leftOf = (picture: Picture) => {
      for (let y = 0; y < picture.height; y++) {
        const x = herX({ ...picture, pixel: (px: number) => picture.pixel(px, y) } as Picture)
        if (x >= 0) {
          return x
        }
      }

      return -1
    }
    const x = leftOf(bottom)
    expect(x).toBeGreaterThanOrEqual(0)
    expect(leftOf(top)).toBe(x)
    const standRow = Array.from({ length: bottom.height }, (_, y) => y).find(y => bottom.pixel(x + 1, y)[1] === 255)
    expect(standRow).toBeDefined()
    await ui.unmount()
  })
}

test('where the terminal says no cell size, the strips are drawn for 1:2 cells, as before', async ($, on) => {
  on('env.get', kitty)
  withPictures(on)
  on('config.list', () => theme('light'))
  const props = crossingProps()
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'ToolResult',
    requestId: 'toolu_3',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: CROSSING_ROWS - 1, of: CROSSING_ROWS } })
  const nodes = (await ui.findAll({ type: 'Image' })) as unknown as ImageNode[]
  // In 10 x 22 cells these leave the ground showing, a line pixels thick.
  const insets = nodes.map(node => insetOf(readPng(node.props.source.png, 1), node, { width: 10, height: 22 }).y)
  expect(Math.min(...insets)).toBeGreaterThan(1)
  await ui.unmount()
})

test('in kitty, rows that change colour more often than she has strips for host nobody', async ($, on) => {
  on('env.get', (_, e) => ({ value: e.name === 'KITTY_WINDOW_ID' ? '1' : undefined }))
  on('config.list', () => theme('light'))
  // Red, green, red, green under her four rows: four strips, one too many.
  const patch = [{ ...CROSSING[0], lines: [` ${'x'.repeat(80)}`, '-a', '+c', '-b', '+d', ` ${'y'.repeat(80)}`] }]
  const props = crossingProps(patch as typeof CROSSING)
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'ToolResult',
    requestId: 'toolu_3',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: CROSSING_ROWS - 2, of: CROSSING_ROWS - 1 } })
  expect(await ui.find({ type: 'Image' })).toBeUndefined()
  await ui.unmount()
})

test('a long message whose guess misses by a row still hosts her, on her stand, clear of shifted words', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const props = { text: SHORT, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-loose',
    viewport: VIEW,
    props,
  })
  // One row more than the guess: somewhere a line wrapped that it kept whole.
  await ui.redraw({ ...props, onScreen: { first: 0, last: SHORT_ROWS, of: SHORT_ROWS + 1 } })
  expect(JSON.stringify(await ui.drawn())).toContain('Client')
  expect(JSON.stringify(await ui.drawn())).toContain('▔')
  // Her four rows and her stand stay above the rows the guess does not reach.
  const top = (await topOf(ui, SHORT_ROWS + 1)) ?? 99
  expect(top + 5).toBeLessThanOrEqual(SHORT_ROWS - 1)
  await ui.unmount()
})

// Five headings, each with its line straight under it: the terminal draws a
// blank row under every heading all the same, five rows the text does not
// have, more than a guess may miss by.
const HEADED = ['A', 'B', 'C', 'D', 'E'].map(name => `## Part ${name}\nA short line.`).join('\n\n')
const HEADED_ROWS = 20

test('a blank row under each heading is counted, so a message of headings hosts her', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  const props = { text: HEADED, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-headed',
    viewport: VIEW,
    props,
  })
  await ui.redraw({ ...props, onScreen: { first: 0, last: HEADED_ROWS - 1, of: HEADED_ROWS } })
  expect(JSON.stringify(await ui.drawn())).toContain('Client')
  await ui.unmount()
})

test('a diff whose rows do not match its patch hosts nobody', async ($, on) => {
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('config.list', () => theme('dark'))
  const props = diffProps()
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'ToolResult',
    requestId: 'toolu_2',
    viewport: VIEW,
    props: { ...props, tool_use_id: 'toolu_2' },
  })
  await ui.redraw({ ...props, tool_use_id: 'toolu_2', onScreen: { first: 0, last: 29, of: 30 } })
  expect(JSON.stringify(await ui.drawn())).not.toContain('Client')
  await ui.unmount()
})

test('in an iTerm2 Claude does not draw in, she says to update it, in Claude’s words without its lead', async ($, on) => {
  const clock = mock.clock(on)
  on('env.get', (_, e) => ({ value: e.name === 'TERM_PROGRAM' ? 'iTerm.app' : undefined }))
  on('fs.read', (_, e) => ({ value: spriteFile(e.path) }))
  on('ui.blit', () => ({ value: { deny: HERDR_REFUSAL } }))
  const lines: string[] = []
  on('ui.log', (_, e) => {
    lines.push(e.text)

    return { value: undefined }
  })
  const props = { text: TEXT, isFirstOfReply: true }
  const ui = await $.ui.mount({
    plugin: 'kami-dance',
    surface: 'terminal',
    component: 'AssistantMessage',
    requestId: 'msg-iterm',
    viewport: VIEW,
    props,
  })
  const onScreen = { first: 0, last: LAID_OUT - 1, of: LAID_OUT }
  await ui.redraw({ ...props, onScreen })
  await clock.advance(1000)
  await ui.redraw({ ...props, onScreen })
  expect(lines).toHaveLength(1)
  expect(lines[0]).toContain('update iTerm2')
  expect(lines[0]).not.toContain('draws its alt')
  await ui.unmount()
})
