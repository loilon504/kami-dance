# Thử trên máy Mac thật: Ghostty, kitty, iTerm2

CI không chạy trên macOS (GitHub không cấp máy macos-15), nên chỉ có danh sách này kiểm tra cô trên Mac. Mắt người
mới biết terminal vẽ cô có đẹp và mượt không. Làm danh sách này một lần cho mỗi terminal, ghi kết quả vào bảng ở cuối.

## Chuẩn bị (một lần)

```sh
git clone -b image-smooth https://github.com/loilon504/kami-dance.git ~/kami-dance
claude --version   # ghi lại số phiên bản
sw_vers -productVersion; uname -m   # macOS và chip (arm64 = Apple Silicon)
```

Nếu đã cài kami-dance từ marketplace, tắt bản đó khi thử để không có hai cô cùng lúc (lệnh dưới đã làm việc này).

Lệnh mở Claude để thử, dùng chung cho cả ba terminal:

```sh
KAMI_DANCE_LOG=/tmp/kami-dance.log claude --plugin-dir ~/kami-dance \
  --settings '{"tui":"fullscreen","enabledPlugins":{"kami-dance@kami-dance":false}}'
```

## Với mỗi terminal

Terminal cần: Ghostty (bản mới), kitty (bản mới), iTerm2 3.5 trở lên (iTerm2 → About để xem).

1. Mở terminal, chạy lệnh trên. Hỏi Claude một câu có câu trả lời dài, ví dụ:
   `liệt kê 20 bước để pha một ấm trà, mỗi bước một dòng`.
2. **Ảnh thật**: bên phải câu trả lời, cô là ảnh thật (nét, không phải ký tự khối), đứng trên bệ hồng.
3. **Nhịp nhảy**: cô nhảy đều, đúng nhịp MV (12 hình một giây), không giật, không dừng.
4. **Đi lại**: đợi vài giây, cô đi sang trái hoặc phải: bắt đầu chậm, nhanh dần, chậm lại rồi dừng; không nhảy cóc,
   không nháy, không để lại vệt.
5. **Tự kiểm tra**: gõ `/dance`. Dưới bảng cài đặt:
   - dòng "Kiểm tra" phải là "Claude đã nhận ảnh của cô";
   - đợi cô đi một lượt (bảng tự cập nhật), dòng "Độ mượt" cho: số khung một giây gửi Claude (khoảng 90),
     khung chậm nhất 1% (mượt khi từ 16 ms trở xuống), thời gian dựng một khung. Ghi ba số này lại.
6. **Các cỡ**: trong `/dance` đổi cao 3, rồi 7, rồi 15 (mod nạp lại sau mỗi lần đổi). Ở mỗi cỡ, xem lại bước 2 đến 5.
   Cỡ 15 cần chỗ trống cao 16 dòng: kéo cửa sổ cao lên nếu cô không hiện.
7. **Trong diff**: nhờ Claude sửa một file, ví dụ `tạo file /tmp/thu.txt có 30 dòng, rồi đổi dòng 10 đến 25`.
   Cô đứng trên nền xanh, hồng của diff; nền sau lưng cô khớp màu; đi lại vẫn mượt.
8. **Cuộn**: cuộn chat lên xuống. Cô đi theo chữ, sang chỗ khác khi chỗ cũ ra khỏi màn hình, không để lại ảnh thừa.
9. Thoát Claude, giữ `/tmp/kami-dance.log` (đổi tên theo terminal, ví dụ `kami-ghostty.log`).

Riêng iTerm2: Claude hỏi iTerm2 phiên bản (XTVERSION) rồi mới gửi ảnh. Nếu cô là ký tự khối, xem dòng `kami-dance`
trong chat và dòng "Kiểm tra" trong `/dance`: chúng chép nguyên lời Claude.

## Đo bằng máy (tùy chọn)

Đo những gì Claude gửi ra, không cần mở terminal nào (giống CI):

```sh
cd ~/kami-dance && python3 -I tools/smoke.py --size 7 --seconds 45 --out /tmp/kami-smoke
```

Dòng cuối in `"pass": true` khi lúc cô đi có từ 58 khung một giây trở lên và khung chậm nhất 1% dưới 25 ms.

## Kết quả

| | Ghostty | kitty | iTerm2 |
|---|---|---|---|
| Phiên bản terminal | | | |
| Ảnh thật (bước 2) | | | |
| Nhịp nhảy (bước 3) | | | |
| Đi lại mượt (bước 4) | | | |
| "Kiểm tra" (bước 5) | | | |
| Độ mượt: khung/giây, chậm nhất 1%, dựng khung | | | |
| Cỡ 3 / 7 / 15 (bước 6) | | | |
| Trong diff (bước 7) | | | |
| Cuộn (bước 8) | | | |
| Ghi chú | | | |

Máy: macOS ___, chip ___, Claude Code ___.
