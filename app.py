import os
import json
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
import urllib.error
import zipfile
from pathlib import Path
import webview

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_VERSION = "0.1.0"
UPDATE_ROOT = os.path.join(BASE_DIR, "updates")

THEMES_DIR = os.path.join(BASE_DIR, "themes")

THEMES_JSON = os.path.join(THEMES_DIR, "themes.json")

def load_themes():
    os.makedirs(THEMES_DIR, exist_ok=True)

    if os.path.exists(THEMES_JSON):
        with open(THEMES_JSON, "r", encoding="utf-8") as f:
            try:
                themes = json.load(f)
            except:
                themes = []
    else:
        themes = []

    existing = {t["file"] for t in themes}

    changed = False

    for css in sorted(os.listdir(THEMES_DIR)):
        if not css.lower().endswith(".css"):
            continue

        if css not in existing:

            pretty = (
                os.path.splitext(css)[0]
                .replace("_", " ")
                .replace("-", " ")
                .title()
            )

            themes.append({
                "name": pretty,
                "file": css,
                "author": "Unknown",
                "description": "Imported theme",
                "custom": css != "style.css"
            })

            changed = True

    if changed:
        with open(THEMES_JSON, "w", encoding="utf-8") as f:
            json.dump(themes, f, indent=4)

    return themes

def get_theme(theme_name):

    themes = load_themes()

    for theme in themes:

        if theme["name"] == theme_name:
            return theme

    return themes[0]

def load_config():
    """Loads and parses the configuration file."""
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading config: {e}")
    return {}

def save_config_to_file(data):
    """Saves the provided configuration data to config.json."""
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def to_file_url(path):
    return Path(path).resolve().as_uri()


def parse_version(value):
    text = str(value or "").strip().lstrip("vV")
    parts = []
    for chunk in text.split("."):
        match = re.match(r"(\d+)", chunk)
        parts.append(int(match.group(1)) if match else 0)
    return tuple(parts)


def is_newer_version(current, candidate):
    current_parts = parse_version(current)
    candidate_parts = parse_version(candidate)
    max_len = max(len(current_parts), len(candidate_parts))
    current_parts += (0,) * (max_len - len(current_parts))
    candidate_parts += (0,) * (max_len - len(candidate_parts))
    return candidate_parts > current_parts


def get_update_settings(cfg):
    updates = cfg.get("updates", {}) if isinstance(cfg.get("updates"), dict) else {}
    enabled = bool(updates.get("enabled", False))
    repo = updates.get("repo") or os.environ.get("ARC_ASSISTANT_REPO") or ""
    asset_name = updates.get("asset") or "app.zip"
    return {
        "enabled": enabled,
        "repo": repo,
        "asset": asset_name,
    }


def fetch_latest_release(repo):
    if not repo:
        return None

    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    request = urllib.request.Request(
        api_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Arc-Assistant-Updater",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.load(response)
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"Update check failed: {exc}")
        return None


def select_update_asset(release, asset_name):
    assets = release.get("assets", []) or []
    if asset_name:
        for asset in assets:
            if asset.get("name", "").lower() == asset_name.lower():
                return asset

    for asset in assets:
        name = asset.get("name", "").lower()
        if name.endswith(".zip") or name.endswith(".tar.gz") or name.endswith(".tgz"):
            return asset

    return None


def download_file(url, target_path):
    with urllib.request.urlopen(url, timeout=120) as response, open(target_path, "wb") as handle:
        shutil.copyfileobj(response, handle)


def extract_update_archive(archive_path, destination_dir):
    os.makedirs(destination_dir, exist_ok=True)
    with zipfile.ZipFile(archive_path, "r") as archive:
        archive.extractall(destination_dir)

    entries = [entry for entry in os.listdir(destination_dir) if entry not in {".", ".."}]
    if len(entries) == 1 and os.path.isdir(os.path.join(destination_dir, entries[0])):
        nested_dir = os.path.join(destination_dir, entries[0])
        for child in os.listdir(nested_dir):
            shutil.move(os.path.join(nested_dir, child), os.path.join(destination_dir, child))
        os.rmdir(nested_dir)


def copy_runtime_files(source_dir):
    for name in ["config.json", "app logo.jpg", "app logo.ico", "themes"]:
        src_path = os.path.join(BASE_DIR, name)
        if not os.path.exists(src_path):
            continue

        dst_path = os.path.join(source_dir, name)
        if os.path.isdir(src_path):
            shutil.copytree(src_path, dst_path, dirs_exist_ok=True)
        else:
            shutil.copy2(src_path, dst_path)


def try_auto_update():
    cfg = load_config()
    update_settings = get_update_settings(cfg)

    if not update_settings["enabled"] or not update_settings["repo"]:
        return False

    release = fetch_latest_release(update_settings["repo"])
    if not release:
        return False

    tag_name = release.get("tag_name") or ""
    if not tag_name or not is_newer_version(APP_VERSION, tag_name):
        return False

    asset = select_update_asset(release, update_settings["asset"])
    if not asset:
        print("No compatible update asset found.")
        return False

    asset_url = asset.get("browser_download_url") or asset.get("url")
    if not asset_url:
        print("Update asset has no download URL.")
        return False

    version_dir_name = tag_name.strip().lstrip("vV")
    version_dir = os.path.join(UPDATE_ROOT, version_dir_name)
    archive_path = os.path.join(UPDATE_ROOT, f"{version_dir_name}.zip")

    os.makedirs(UPDATE_ROOT, exist_ok=True)
    if os.path.exists(version_dir):
        shutil.rmtree(version_dir)

    try:
        download_file(asset_url, archive_path)
        extract_update_archive(archive_path, version_dir)
        copy_runtime_files(version_dir)
    except Exception as exc:
        print(f"Failed to install update: {exc}")
        return False

    app_path = os.path.join(version_dir, "app.py")
    if not os.path.exists(app_path):
        print("Downloaded update does not contain app.py")
        return False

    launch_kwargs = {"cwd": version_dir}
    if os.name == "nt":
        launch_kwargs["creationflags"] = subprocess.CREATE_NEW_CONSOLE

    subprocess.Popen([sys.executable, app_path], **launch_kwargs)
    return True


class Api:
    def get_config(self):
        """Returns the full config JSON object to JavaScript."""
        return load_config()

    def save_config(self, cfg):
        """Saves updated settings/modes from JavaScript to config.json."""
        try:
            save_config_to_file(cfg)
            return True
        except Exception as e:
            print(f"Error saving config: {e}")
            return False

    def get_themes(self):
        return load_themes()

    def launch(self, key):
        """
        Launches all applications, folders, or URLs configured under a mode key 
        (e.g., 'work', 'study', 'entertainment', 'gaming', 'free').
        """
        cfg = load_config()
        apps = cfg.get(key, [])
        
        # If key is not a list (e.g., 'settings'), do nothing
        if not isinstance(apps, list):
            return False

        def run_apps():
            for app in apps:
                path = app.get("path", "")
                app_type = app.get("type", "exe")
                args = app.get("args", [])
                
                if not path:
                    continue

                try:
                    if app_type == "folder" and os.path.exists(path):
                        os.startfile(path)
                    elif app_type == "exe" and os.path.exists(path):
                        subprocess.Popen([path] + args)
                    elif app_type == "url":
                        os.system(f'start "" "{path}"')
                except Exception as e:
                    print(f"Failed to launch {app.get('name', 'app')}: {e}")

        threading.Thread(target=run_apps, daemon=True).start()
        return True

    def browse_css(self):
        """Dialog to select a custom CSS file."""
        if window:
            res = window.create_file_dialog(webview.OPEN_DIALOG, file_types=('CSS Files (*.css)', 'All files (*.*)'))
            return res[0] if res else None
        return None

    def browse_file(self):
        """Dialog to select an executable file."""
        if window:
            res = window.create_file_dialog(webview.OPEN_DIALOG, file_types=('Executable Files (*.exe)', 'All files (*.*)'))
            return res[0] if res else None
        return None

    def browse_folder(self):
        """Dialog to select a folder."""
        if window:
            res = window.create_file_dialog(webview.FOLDER_DIALOG)
            return res[0] if res else None
        return None

    def close(self):
        """Destroys the pywebview application window."""
        if window:
            window.destroy()

window = None

def main():
    global window

    # Automatically detect and register themes
    load_themes()

    if try_auto_update():
        sys.exit(0)

    splash_path = os.path.join(BASE_DIR, "splash.html")

    api = Api()

    ICON = os.path.join(BASE_DIR, "app logo.ico")
    JPG_ICON = os.path.join(BASE_DIR, "app logo.jpg")

    window_kwargs = {
        "title": "Arc Assistant",
        "url": to_file_url(splash_path),
        "js_api": api,
        "fullscreen": True,
        "frameless": True,
        "easy_drag": False,
    }

    icon_path = ICON if os.path.exists(ICON) else JPG_ICON if os.path.exists(JPG_ICON) else None

    if icon_path:
        try:
            window = webview.create_window(**window_kwargs, icon=icon_path)
        except TypeError:
            window = webview.create_window(**window_kwargs)
    else:
        window = webview.create_window(**window_kwargs)

    webview.start()

if __name__ == "__main__":
    main()