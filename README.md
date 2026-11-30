# kami-dance

Cô bé nhảy múa của "Shukusei!! Loli Kami Requiem" đứng trong khung chat của Claude Code: ở chỗ trống bên phải
tin nhắn, và trên nền xanh đỏ của phần diff khi Claude sửa file. Cô đứng trên một cái bệ nhỏ, đi qua đi lại, cuộn
theo chữ.

- Ghostty và kitty: cô là ảnh thật.
- herdr: cô là ảnh thật sau một dòng cài đặt (xem khung dưới đây).
- Terminal khác (Windows Terminal, ...): cô được vẽ bằng ký tự khối.

> [!IMPORTANT]
> **Dùng herdr?** Claude Code chưa nhận ra herdr vẽ được ảnh, nên không vẽ ảnh trong herdr nếu không được bật.
> Bật một lần, cho mọi phiên, trong `~/.claude/settings.json`:
>
> ```json
> { "env": { "CLAUDE_CODE_FORCE_TERMINAL_IMAGES": "1" } }
> ```
>
> (File đã có mục `"env"` thì thêm dòng `"CLAUDE_CODE_FORCE_TERMINAL_IMAGES": "1"` vào đó.) Rồi mở lại Claude.
> Chưa bật thì cô vẫn nhảy, vẽ bằng ký tự khối, và mod viết trong chat đúng dòng cần thêm. Đã báo lỗi cho Claude Code:
> [anthropics/claude-code#112311](https://github.com/anthropics/claude-code/issues/112311).
>
> For agents: under herdr (`TERM_PROGRAM=herdr`), real pictures need `env.CLAUDE_CODE_FORCE_TERMINAL_IMAGES = "1"`
> in `~/.claude/settings.json`; an alias or a mod setting the variable at runtime does not work.

## Cần có

- Claude Code CLI, bản mới nhất.
- Chế độ toàn màn hình của Claude Code (bước 2 dưới đây bật nó).

## Cài trên Linux (Ghostty + herdr)

**1. Cài mod.** Dán vào terminal:

```sh
claude update
claude plugin install kami-dance --marketplace loilon504/kami-dance --scope user --config size=12
```

Nếu được hỏi `Add marketplace?` thì gõ `y`.

**2. Bật toàn màn hình.** Mở `claude`, gõ (chỉ cần một lần):

```
/tui fullscreen
```

**3. Bật ảnh thật khi chạy trong herdr.** herdr vẽ được ảnh, nhưng Claude chưa nhận ra nên phải bật một lần. Dán
vào terminal (thêm `CLAUDE_CODE_FORCE_TERMINAL_IMAGES` vào mục `env` của `~/.claude/settings.json`, giữ nguyên
phần còn lại):

```sh
python3 -c 'import json,os;p=os.path.expanduser("~/.claude/settings.json");s=json.load(open(p,encoding="utf8")) if os.path.exists(p) else {};s.setdefault("env",{})["CLAUDE_CODE_FORCE_TERMINAL_IMAGES"]="1";json.dump(s,open(p,"w",encoding="utf8"),indent=2,ensure_ascii=False)'
```

Rồi mở lại Claude, gõ `claude` như thường, trong herdr hay thẳng trong Ghostty. Đã có alias `claude-kami` từ bản
cũ thì xoá nó đi được.

Ảnh động cần card đồ họa. Ghostty chạy không có card đồ họa (ví dụ trong WSL) sẽ tốn nhiều CPU: khi đó gõ
`/dance` và chọn "Ảnh thật: tắt" (cô vẽ bằng ký tự khối), hoặc ẩn cô bằng `/dance off`.

## Cài trên Windows (Claude Code CLI)

**1. Cài mod.** Dán vào PowerShell hoặc Windows Terminal:

```powershell
claude update
claude plugin install kami-dance --marketplace loilon504/kami-dance --scope user --config size=12
```

Nếu được hỏi `Add marketplace?` thì gõ `y`.

**2. Bật toàn màn hình.** Mở `claude`, gõ (chỉ cần một lần):

```
/tui fullscreen
```

Windows Terminal vẽ cô bằng ký tự khối sextant (mỗi ô chữ chia sáu chấm). Nếu thấy ô vuông hay dấu hỏi thay cho
hình, font của bạn thiếu các ký tự đó: đổi sang font có chúng, hoặc ẩn cô bằng `/dance off`.

## Dùng

Gõ `/dance` để mở bảng cài đặt. Tab hoặc phím mũi tên để đi giữa các nút, Enter để chọn, Esc (hoặc gõ `/dance`
lần nữa) để đóng. Trong bảng:

| Dòng | Chọn |
|---|---|
| Cô bé | hiện, ẩn |
| Cao | `−` `+`, từ 3 đến 15 dòng |
| Ảnh thật | khi terminal vẽ được (kitty, Ghostty, herdr), hoặc tắt: luôn vẽ bằng ký tự khối sextant, nhẹ máy hơn |
| Nhảy ở | tin nhắn và diff, chỉ tin nhắn, chỉ diff |
| Đi lại | có, hoặc đứng yên nhảy tại chỗ |
| Theme auto | nền sáng, nền tối (xem "Theme sáng và tối" dưới đây) |

Dưới bảng có hình cô theo cỡ đang chọn.

Gõ nhanh, không cần mở bảng:

| Gõ | Tác dụng |
|---|---|
| `/dance on`, `/dance off` | hiện, ẩn cô bé |
| `/dance 12` | cao 12 dòng (từ 3 đến 15) |
| `/dance on 12` | cả hai |

Mọi cài đặt được lưu, dùng cho mọi phiên sau (chúng cũng có trong `/config`). Mỗi lần đổi, mod nạp lại.

## Cô bé hiện ở đâu

- Bên phải tin nhắn, ở chỗ trống đủ cao: cao 12 dòng thì cần 13 dòng trống (thêm một dòng cho bệ). Cỡ nhỏ hơn thì
  cô hiện thường xuyên hơn.
- Trong diff khi Claude sửa file, đứng trên nền xanh hoặc hồng của các dòng được thêm, bớt.
- Có dòng chữ dài ngay dưới thì bệ đặt lên dòng chữ đó.
- Chỗ của cô cuộn ra khỏi màn hình thì cô sang chỗ khác đang hiện.

## Theme sáng và tối

Màu nền sau lưng cô trong diff được làm cho theme sáng và theme tối. Với theme `auto`, mod không biết nền terminal
sáng hay tối nên coi là sáng. Terminal nền tối thì gõ `/dance` và chọn "Theme auto: nền tối" (hoặc đổi theme của
Claude sang Dark: gõ `/config`, mục Theme).

## Cập nhật và gỡ

```sh
claude plugin update kami-dance@kami-dance
```

Cập nhật xong thì mở lại Claude. Gỡ:

```sh
claude plugin uninstall kami-dance@kami-dance
```

## Khi cô không hiện

Gõ `/dance`: dưới bảng cài đặt có dòng **Kiểm tra** (Claude có nhận ảnh của cô ở terminal này không, và nếu không
thì cần sửa gì) và dòng **Độ mượt** (sau khi cô đi một lượt: bao nhiêu khung một giây gửi cho Claude, khung chậm nhất
1% cách nhau bao lâu, dựng một khung mất bao lâu). Khung chậm nhất 1% từ 16 ms trở xuống là mượt: khung hình nào
Claude vẽ cũng có ảnh mới.

Terminal vẽ được ảnh mà cô lại là ký tự khối: xem dòng mod viết trong chat (bắt đầu bằng `kami-dance`), nó nói cần
sửa gì. Trong herdr là dòng `env` ở khung đầu trang; trong tmux là `set -g allow-passthrough on` và
`set -g focus-events on` trong `~/.tmux.conf`.

Mở Claude kèm nhật ký của mod, rồi xem file đó:

```sh
# Linux, macOS
KAMI_DANCE_LOG=/tmp/kami-dance.log claude
```

```powershell
# Windows PowerShell
$env:KAMI_DANCE_LOG = "$env:TEMP\kami-dance.log"; claude
```

Nhật ký ghi cỡ hình đã nạp, từng tin nhắn và diff có chỗ đứng hay không, cô đang đứng ở đâu, mỗi lượt đi
(`walk ...`) và độ mượt của nó (`pace ...`).

## Cho người sửa mod

- `hooks/register.tsx`: tìm chỗ đứng, đi lại, bảng cài đặt `/dance` (mỗi dòng là một mục `userConfig` trong
  `.claude-plugin/plugin.json`).
- `hooks/dancer.tsx`: vẽ cô bằng ký tự khối. `hooks/pulse.tsx`: không vẽ gì, chỉ báo cho mod mỗi khung hình của
  Claude để mod gửi ảnh tiếp theo đúng nhịp đó (đồng hồ của mod chạy chậm trên macOS: mỗi nhịp đi qua luồng chính
  của Claude).
- `hooks/canvas.ts`: làm ảnh PNG mỗi khung (60 khung một giây khi cô đi) từ các dòng ảnh đã nén sẵn, không cần nén lúc
  chạy. `hooks/walk.ts`: bước đi nhanh dần rồi chậm dần, mỗi khung không quá một điểm ảnh.
- `assets/png`: 418 khung hình gốc (MV vẽ 12 hình một giây, cô nhảy đúng nhịp đó). `assets/rows`: từng dòng của mỗi
  khung và bệ đứng mỗi cỡ, đã nén, dựng bằng `tools/rows.py` (`python -I tools/rows.py .`, cần `numpy` và `pillow`).
  `assets/sprites`: hình ký tự khối sextant từng cỡ, dựng bằng `tools/blocks.py`
  (`python -I tools/blocks.py build . sextant <cỡ>`).
- Đo độ mượt: `python3 -I tools/smoke.py --size 7` mở một phiên Claude có sẵn câu trả lời trong một terminal giả
  (`tools/ptyrun.py`, ghi lại mọi byte), rồi `tools/meter.py` đếm số ảnh một giây và khoảng cách giữa chúng trong
  các lượt cô đi. Đạt khi từ 58 khung một giây trở lên và khung chậm nhất 1% dưới 25 ms. `--fresh-home` dùng một
  thư mục nhà mới (như CI, cần `ANTHROPIC_API_KEY` bất kỳ), `--terminal herdr` thử herdr chỉ với `env` trong
  settings, `--terminal herdr-bare` thử herdr không cài gì (cô phải về ký tự khối). CI (`.github/workflows/ci.yml`)
  chạy những thứ này trên Ubuntu và macOS 15.
- Giới hạn còn lại là của Claude: mỗi giây Claude dọn bộ nhớ một lần (8 đến 30 ms trên máy đo), lúc đó không khung
  nào được gửi. Gửi ảnh 1x1 thay cho ảnh của cô cũng trễ y như vậy, nên làm ảnh nhỏ đi không giúp gì.
- Thử trên máy Mac thật (Ghostty, kitty, iTerm2): [docs/mac-checklist.md](docs/mac-checklist.md).
- Chạy thử: `claude plugin test .` và `claude plugin validate .`
