# FieldBridge Language Pack

A lightweight companion QGIS plugin that adds **15-language runtime UI translation** (including **US, UK, and Australian English** variants) to the **FieldBridge Kobo and ODK Central** plugin—without modifying a single file of the original plugin.

## Authors
- **Özgür Yedek**

## Supported Languages (15 Locales Across 4 Regions)
- **Europe:** Français (Original), English (United Kingdom), Türkçe (Türkiye), Deutsch, Español, Русский
- **Americas:** English (United States), Español (América Latina / España), Português (Brasil / Portugal)
- **Asia-Pacific:** English (Australia), 简体中文, 日本語, हिन्दी
- **Africa & Middle East:** العربية, Kiswahili, Hausa

## Features
- **Zero-Modification Runtime Patch:** Hooks cleanly into the installed `FieldBridge` plugin at runtime so upstream updates never overwrite your translations.
- **In-Dialog Language Switcher:** Adds a **Language / Dil** dropdown directly at the top of the `FieldBridge` dialog and under **Plugins > FieldBridge Kobo and ODK Central**.
- **Full UI Coverage:** Translates tabs (`Collecte`, `Aperçu`, `PostGIS`, `WebSIG`), form labels, tooltips, buttons, and status messages while preserving PostGIS connection auto-reload and manual mode behavior.
- **Easy Community Contributions:** Add new languages or dialects by adding an entry to `languages.json`.

## Installation
1. Install the original **FieldBridge Kobo and ODK Central** plugin from the QGIS Official Plugin Repository.
2. Install **FieldBridge Language Pack** from the QGIS Plugin Manager (or via **Install from ZIP**).
3. Open **FieldBridge** and select your preferred language from the dropdown menu at the top right.

## Building the QGIS Plugin ZIP
The QGIS Official Plugin Repository requires a single top-level folder (`FieldBridge_LangPack/`) inside the ZIP archive without `.git` or cache files:

## Screenshots

<img width="822" height="672" alt="original_plugin_view" src="https://github.com/user-attachments/assets/fdf68b35-c9f6-49a3-b5d6-52bf540a2d4e" />
<img width="822" height="672" alt="plugin_with_langpack" src="https://github.com/user-attachments/assets/4df71b28-f830-4456-8ba9-98a6910dbc72" />


## License
Licensed under the **GNU General Public License v2.0 or later (GPL-2.0-or-later)**, matching QGIS plugin repository requirements.
