<div align="center">
  <img src="docs/assets/logo.svg" alt="Simple Edge TTS logo" width="112" height="112" />

  <h1>Simple Edge TTS</h1>

  <p>A local full-stack Edge-TTS workspace for turning text or documents into final audio and a ZIP output package.</p>

  <p>
    <a href="LICENSE.txt"><img alt="License: LGPL-3.0" src="https://img.shields.io/badge/license-LGPL--3.0-blue.svg" /></a>
    <img alt="Version: 0.1.0" src="https://img.shields.io/badge/version-0.1.0-0f172a.svg" />
    <img alt="Build: npm build" src="https://img.shields.io/badge/build-npm%20run%20build-success.svg" />
    <img alt="Python: 3.14+" src="https://img.shields.io/badge/python-3.14%2B-3776ab.svg" />
    <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-%2Fapi%2Fv1-009688.svg" />
  </p>
</div>

![Simple Edge TTS demo](docs/assets/workbench-demo.svg)

## Highlights

- 🎙️ **Searchable Edge-TTS voice catalog**: choose by language, region or dialect, and exact voice, with Chinese and English labels in the UI.
- 🧩 **Segmented generation with one final audio result**: long text is split by backend rules, synthesized in segments, then packaged as final MP3, subtitles, and ZIP.
- 📄 **TXT / DOC / DOCX document input**: upload a document, extract text, and send it straight into the TTS workflow.
- 🗂️ **SQLite history with output cleanup**: jobs, progress, output paths, and file URLs are stored locally; deleting history also removes the output folder.
- 🧱 **Template-aligned FastAPI + React stack**: FastAPI exposes `/api/v1`, while React uses generated TypeScript client code and TanStack Query hooks.

## Quick Start

### Requirements

- Python 3.14+
- [uv](https://docs.astral.sh/uv/)
- Node.js 20.19+ or 22.12+
- npm
- Network access to the Edge-TTS online service

### Development

Windows PowerShell:

```powershell
uv sync
npm --prefix frontend install
.\dev.ps1
```

Linux / macOS:

```bash
uv sync
npm --prefix frontend install
bash dev.sh
```

Default local URLs:

- Frontend: `http://127.0.0.1:35173`
- Backend: `http://127.0.0.1:38000`
- API docs: `http://127.0.0.1:38000/docs`

### Local Production Preview

`start.ps1` and `start.sh` read `config/app.yml`, build the frontend with the configured API URL, start FastAPI, then serve the static build with Vite preview.

Windows PowerShell:

```powershell
uv sync
npm --prefix frontend install
.\start.ps1
```

Linux / macOS:

```bash
uv sync
npm --prefix frontend install
bash start.sh
```

## Configuration

Runtime startup configuration lives in [config/app.yml](config/app.yml):

```yaml
server:
  backend_host: "127.0.0.1"
  backend_port: 38000
  frontend_host: "127.0.0.1"
  frontend_port: 35173
  backend_ready_timeout_seconds: 60

storage:
  database_url: "sqlite:///data/tts_app.db"

frontend:
  rebuild_on_start: true
```

- `backend_*` controls the FastAPI listen address.
- `frontend_*` controls the local production preview address.
- `database_url` defaults to the local SQLite database at `data/tts_app.db`.
- `rebuild_on_start: true` rebuilds the frontend with `VITE_API_BASE_URL` before preview startup.

The start scripts intentionally support a small YAML subset: nested sections plus scalar string, number, and boolean values.

## API

Common endpoints:

- `GET /api/v1/health`: health check
- `GET /api/v1/voices`: voice catalog and default voice
- `POST /api/v1/files/extract-text`: extract text from TXT / DOC / DOCX uploads
- `POST /api/v1/tts/jobs`: create a TTS generation job
- `GET /api/v1/tts/jobs`: list historical jobs
- `GET /api/v1/tts/jobs/{job_id}`: read job progress and results
- `DELETE /api/v1/tts/jobs/{job_id}`: delete a job and its output directory
- `GET /api/v1/files/{job_id}/{filename}`: download a generated file

Regenerate the frontend API client after backend API changes:

```bash
uv run python backend/scripts/export_openapi.py
npm --prefix frontend run generate-client
```

Example request body:

```json
{
  "text": "Hello, this is a TTS test.",
  "voice_choice": "Natasha · Female · General · Friendly/Positive · en-AU-NatashaNeural · Australia",
  "speed_percent": 100
}
```

## Project Structure

```text
.
├── backend/
│   ├── app/              # FastAPI + SQLModel backend application
│   ├── scripts/          # Maintenance scripts such as OpenAPI export
│   └── tests/            # Pytest backend tests
├── config/app.yml        # Local production-style startup config
├── docs/assets/          # README logo and demo image
├── frontend/             # React / Vite / TanStack frontend
├── dev.ps1 / dev.sh      # Development startup scripts
├── start.ps1 / start.sh  # Local production preview scripts
└── README.md
```

## Contributing

1. Create a branch.
2. Run quality checks before submitting changes:

```bash
uv run python -m compileall backend
uv run pytest -q
npm --prefix frontend run build
```

3. If backend API contracts change, export OpenAPI and regenerate the frontend client.
4. Keep local AI/workspace/runtime files out of git: `.trellis/`, `.agents/`, `.codex/`, `AGENTS.md`, `outputs/`, and `data/`.

## License

This project is licensed under [LGPL-3.0](LICENSE.txt).

The project depends on `edge-tts`, whose local package metadata declares `GNU Lesser General Public License v3 (LGPLv3)`. This repository does not bundle Microsoft voices, voice models, or service-side content. Runtime synthesis requests the Edge-TTS online service, so users should verify that their usage complies with the relevant service terms.
