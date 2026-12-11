# README after the Impeccable critique

Branch `readme-critique` (from `product-context`, which adds PRODUCT.md to `main` 70467f7). Task: fix all 43 findings
of the critique of README.md (`.impeccable/critique/2026-12-11T04-26-41Z__readme-md.md`, 25/40), then critique again.

## Facts checked for the new text
- MV credits: the YouTube description of https://www.youtube.com/watch?v=Ci_zad39Uhw (oEmbed: channel しぐれうい,
  https://www.youtube.com/@ui_shig; title 【オリジナル楽曲】粛聖!! ロリ神レクイエム☆ / しぐれうい（9さい）
  【IOSYS（まろん&D.watt）】): Vocal しぐれうい（9さい）; Words まろん（IOSYS）, twitter.com/maron47; Music & Arrange &
  MIX D.watt（IOSYS）, twitter.com/wattchan; Illust & Animation ががめ, twitter.com/utsugame; Illust しぐれうい; Movie
  鬼灯わらべ; Narration 犬山たまき; 2022.5.25 release, 1st album まだ雨はやまない. Romanised names as in English
  Wikipedia (Gagame, Warabe Hōzuki, Tamaki Inuyama). MV published 2023-09-10 (Wikipedia).
- Sextants in Windows Terminal's font: Cascadia Mono and Cascadia Code v2407.24 (latest release, 2024-11-27) map all
  60 of U+1FB00-1FB3B (fontTools cmap). The release notes say Cascadia ships with Windows Terminal.
- `--scope user` is `claude plugin install`'s default (2.1.345 `--help`), so the install line drops it.
- CI pins Claude Code 2.1.332 (`.github/workflows/ci.yml`); the demo was filmed on 2.1.337.
- GitHub keeps `<picture><source media="(prefers-reduced-motion: reduce)" srcset="relative/path">` and rewrites the
  srcset to `/owner/repo/raw/main/...` (seen on github.com/847850277/postman-gpui and amalshaji/portr).
- The herdr settings step was run on throwaway home folders: existing file (other keys kept), no file, empty file
  (both create it), invalid JSON (exits with a message, file unchanged, backup made).

## Pictures (`make_media.sh`)
`demo_run.py` takes `KAMI_FILM_PICTURES=off` (Real pictures off); `encode.py` takes `--crop W:H:X:Y`.
| file | from | size |
|---|---|---|
| docs/demo-still.webp | the 0.12.0 demo film at 9.5 s, 1080 x 648 | 53 KB |
| docs/demo-phone.webp | the same film, 3.5 to 7.5 s, her corner 430 x 336 | 1.3 MB |
| docs/blocks.webp | a new film: Ghostty 1.4.0, Claude Code 2.1.345, height 12, Real pictures off, 2.0 to 10.5 s | 276 KB |
