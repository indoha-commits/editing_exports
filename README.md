# Dataflow Media Pipeline v0.1
Local starter for Episode 00. Python 3.10+, FFmpeg on PATH, internet access. No credentials in source. No live calls were tested in the authoring environment.

## Install
```sh
python -m venv .venv
source .venv/bin/activate # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
cp .env.example .env # Windows: Copy-Item .env.example .env
```
Add an existing Pexels key to `.env` locally. New key issuance may be paused. Never commit `.env`.

## Run
```sh
python pipeline.py plan
python pipeline.py stock --count 3
python pipeline.py record
```
`stock` downloads candidate assets, not editorially approved selections. `record` captures public pages only; review cookie banners, loading frames and site errors. Scroll offsets in sites.json are provisional. No login, form submissions or writes. For authenticated product demos, record manually with synthetic data. Never show secrets or customer information.

## Optional transcription
```sh
pip install faster-whisper
python pipeline.py transcribe /path/to/clip0.mp4 /path/to/clip1.mp4 /path/to/clip2.mp4 /path/to/clip3.mp4
```
First run downloads the model. Clips are joined in argument order, normalized to a vertical canvas. Review transcript for names and technical terms. `output/transcript.srt` and JSON include timing. The draft storyboard is NOT automatically aligned; adjust its timestamps to the transcript, then rerun `plan`. You may instead export SRT from CapCut. Raw videos are not bundled.

## Outputs
- `output/stock/`, stock_manifest.json, stock_errors.json, credits.txt
- `output/products/`, product_manifest.json
- `output/edit_timeline.csv` (draft; not a native NLE timeline)
- optional narration.mp4, transcript.srt and transcript.json

Manual stock search URLs are included in storyboard.json and CSV. Review licensing and attribution, use actual product footage rather than stock lookalikes. Pexels docs: https://www.pexels.com/api/documentation/ . Include Pexels and creator credits where possible. No Remotion renderer is implemented in this version.
