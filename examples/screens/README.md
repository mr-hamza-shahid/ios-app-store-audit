# Screen review samples

- `paywall_mock.png` and `article_mock.png` are mock screenshots. `from-images.json` is what the agent wrote down after looking at them, and `from-images.report.md` is the checker's output.
- The other `.json` files are hand-written observations for common good and bad screens, each with its `.report.md`.

Re-create any report with:

```bash
python3 ../../skills/app-store-audit/scanner/screen_check.py from-images.json
```
