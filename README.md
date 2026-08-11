# Arc Assistant

Arc Assistant is a desktop launcher app built with Python and pywebview. It provides a polished splash screen, themed launcher cards, and a settings UI for launching apps, folders, and URLs.

## Features
- Beautiful splash screen on startup
- Customizable launcher modes (work, study, entertainment, gaming, free)
- Theme support via CSS files in the `themes/` directory
- Optional GitHub-based auto-updater

## Requirements
Install the Python dependencies:

```bash
pip install pywebview
```

## Run locally

```bash
python app.py
```

## Make it a real desktop application
You can build a Windows executable with PyInstaller.

### Install build tool

```bash
pip install pyinstaller
```

### Build the app

```bash
python build_app.py
```

This creates a standalone executable at:

```text
dist/ArcAssistant.exe
```

You can also launch it with:

```text
launch_arc_assistant.bat
```

## GitHub auto-updater
The app can check a GitHub Releases page and download a release asset named `app.zip`.

To enable it, update `config.json`:

```json
"updates": {
  "enabled": true,
  "repo": "YOUR_GITHUB_USERNAME/YOUR_REPO",
  "asset": "app.zip"
}
```

## Publishing to GitHub
1. Create a new GitHub repository.
2. Push this folder to the repository.
3. Create a release tagged like `v0.1.0`.
4. Upload a zip file named `app.zip` containing the app files at the root.
5. The updater will automatically download and install the new version on the next launch.
