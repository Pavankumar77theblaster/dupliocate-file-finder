# Duplicate File Finder Pro v3.0

A fast, full-featured desktop application to detect and manage duplicate files on your PC. Built with Python and Tkinter, featuring a modern dark UI, full PC scanning, 3-phase detection, smart selection strategies, file preview, and export capabilities.

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![Platform](https://img.shields.io/badge/Platform-Windows-green)
![License](https://img.shields.io/badge/License-MIT-yellow)

---

## Features

### Scanning
- **Full PC Scanning** - Auto-detects all drives (Local, USB, Network) and scans them in one click
- **3-Phase Detection** - Size grouping → Partial hash (8KB) → Full hash for maximum speed and accuracy
- **7 Scan Profiles** - Quick Scan, Standard, Deep Scan, Images Only, Videos Only, Documents, Music
- **Multi-threaded** - Background scanning keeps the UI responsive
- **Pause / Resume / Stop** - Full control over running scans
- **Hash Algorithm Selection** - MD5 (fast), SHA-1, SHA-256 (secure)
- **Smart Filtering** - Min/max file size, include/exclude extensions, skip system directories

### Modern UI
- **Dark Theme** - GitHub-inspired dark interface with card-based layout
- **4 Views** - Dashboard, Scan PC, Results, Statistics
- **Sidebar Navigation** - Quick access to all views and scan profiles
- **Drive Cards** - Visual disk usage overview with color-coded bars
- **Rounded Buttons** - Custom canvas-drawn buttons with hover effects
- **Tooltips** - Helpful hints on all interactive elements

### Results Management
- **Hierarchical Tree View** - Duplicate groups with expandable file lists
- **Sortable Columns** - Click headers to sort by filename, size, date, directory
- **Live Search** - Filter results instantly by typing
- **File Categories** - Auto-categorized as Images, Videos, Music, Documents, Archives, Code/Text
- **Checkbox Marking** - Click to mark files for deletion
- **Color-coded Groups** - Alternating group colors for easy reading

### Smart Selection Strategies
- **Keep Newest** - Mark all except the most recently modified file in each group
- **Keep Oldest** - Mark all except the oldest file
- **Keep Shortest Path** - Mark all except the file closest to root
- **Keep In Folder** - Choose a folder whose files should be kept
- **Select All / Deselect All / Invert** - Bulk selection tools

### File Actions
- **Delete to Recycle Bin** - Safe deletion using Windows Shell API
- **Delete Permanently** - With confirmation dialog
- **Move to Folder** - Relocate duplicates to a chosen directory
- **Open File** - Launch with default application
- **Open Containing Folder** - Open in Windows Explorer with file selected
- **Copy Path** - Copy full file path to clipboard
- **Properties** - View detailed file information and hash

### Preview Panel
- **Image Preview** - Thumbnails for JPG, PNG, GIF, BMP, WebP (requires Pillow)
- **Text Preview** - First 80 lines for code and text files
- **File Info** - Size, dates, type displayed below preview

### Export Reports
- **CSV** - Import into Excel or Google Sheets
- **HTML** - Styled dark-theme report, viewable in any browser
- **JSON** - Machine-readable structured data
- **Plain Text** - Simple text summary

### Statistics Dashboard
- **Summary Cards** - Files scanned, groups, duplicates, wasted space, scan time
- **Category Bar Chart** - Visual breakdown of duplicates by file type
- **Data Scanned** - Total bytes processed

### Other
- **Sound Notification** - Beep when scan completes
- **Settings Persistence** - Remembers window size, hash algorithm, recent directories
- **Keyboard Shortcuts** - Full keyboard control
- **Right-click Context Menu** - All actions available via context menu
- **System Directory Protection** - Skips Windows, Program Files, Recycle Bin by default

---

## Installation

### Prerequisites
- **Python 3.8+** (tested on Python 3.14)
- **Windows** (uses Windows Shell API for Recycle Bin support)

### Optional
- **Pillow** (for image preview thumbnails):
  ```bash
  pip install Pillow
  ```

### Steps

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Pavankumar77theblaster/dupliocate-file-finder.git
   cd dupliocate-file-finder
   ```

2. **Run the application:**
   ```bash
   python duplicate_finder.py
   ```

That's it! No other dependencies are required. Tkinter comes bundled with Python.

---

## User Manual

### Getting Started

When you launch the app, you'll see the **Dashboard** view:

```
+--------------------------------------------------+
|  Duplicate File Finder Pro v3.0                   |
+--------+-----------------------------------------+
|        |                                         |
| Sidebar|   Dashboard                             |
|        |   - Drive cards (C:, D:, E:, etc.)      |
|  Nav:  |   - Quick start actions                 |
|  Home  |   - Last scan results                   |
|  Scan  |                                         |
|  Results|                                        |
|  Stats |                                         |
|        |                                         |
+--------+-----------------------------------------+
|  Status bar                          [Progress]  |
+--------------------------------------------------+
```

### Step 1: Choose What to Scan

**Option A: Scan Entire PC**
- Click the **"Scan Entire PC"** button on the Dashboard or Sidebar
- This automatically selects all drives and starts scanning

**Option B: Select Specific Drives**
1. Click **"Scan PC"** in the sidebar
2. Check the drives you want to scan (C:, D:, etc.)
3. Click **"Start Scan"**

**Option C: Scan Specific Folders**
1. Click **"Scan PC"** in the sidebar
2. Under "Additional Folders", click **"+ Add Folder"**
3. Browse and select folders
4. Click **"Start Scan"**

### Step 2: Choose a Scan Profile

Select a profile from the sidebar before scanning:

| Profile | Description |
|---------|-------------|
| **Quick Scan** | Files under 50MB only, skips system dirs. Fastest option. |
| **Standard** | All files, skips system directories. Recommended for most users. |
| **Deep Scan** | Everything including system directories. Most thorough. |
| **Images Only** | Only scans image files (JPG, PNG, GIF, BMP, etc.) |
| **Videos Only** | Only scans video files (MP4, AVI, MKV, MOV, etc.) |
| **Documents** | Only scans document files (PDF, DOCX, XLSX, etc.) |
| **Music** | Only scans audio files (MP3, WAV, FLAC, etc.) |

### Step 3: Configure Filters (Optional)

In the Scan PC view, you can set:
- **Min Size / Max Size** - Only scan files within a size range
- **Include Extensions** - e.g., `.jpg .png` to only scan these types
- **Exclude Extensions** - e.g., `.tmp .log` to skip these types

### Step 4: Monitor the Scan

The scan runs in 3 phases:
1. **Phase 1** - Walks all directories and groups files by size
2. **Phase 2** - Partial hash (first 8KB) of candidate files
3. **Phase 3** - Full hash of remaining candidates

You'll see real-time progress:
- Current file being processed
- Files scanned count
- Scanning speed (files/sec)
- Progress bar

Controls during scan:
- **Pause** - Temporarily stop scanning
- **Resume** - Continue from where you paused
- **Stop** - Cancel the scan entirely

### Step 5: Review Results

After scanning, the **Results** view opens automatically:

**Top Bar:**
- Stat pills showing Groups, Duplicates, Wasted Space, Selected count
- Action buttons: Recycle, Move, Export

**Search Bar:**
- Type to instantly filter results by filename or path

**Quick Select Buttons:**
- Keep Newest / Keep Oldest / Keep Shortest / Select All / Deselect / Invert

**Results Tree:**
- Groups are shown as expandable rows (bold headers)
- Individual files are listed under each group
- Click the checkbox column to mark/unmark files
- Click any file to see its preview on the right

**Preview Panel (right side):**
- Shows image thumbnails or text previews
- Displays file info (name, size, modified date, type)

### Step 6: Select Files to Remove

Use one of these strategies:

1. **Manual** - Click the checkbox column on individual files
2. **Keep Newest** - Automatically marks all except the newest file in each group
3. **Keep Oldest** - Marks all except the oldest
4. **Keep Shortest Path** - Marks all except files closest to disk root
5. **Select All** - Marks all duplicates (keeps first file in each group)

### Step 7: Delete or Move

- **Recycle Bin** - Safely moves files to Recycle Bin (recoverable)
- **Delete Permanently** - Irreversible deletion (confirmation required)
- **Move** - Moves selected files to a folder of your choice

### Step 8: Export a Report

Click **Export** and choose a format:
- **CSV** - Open in Excel or Google Sheets
- **HTML** - Beautiful styled report for sharing
- **JSON** - For programmatic use
- **Text** - Simple readable format

### Step 9: View Statistics

Click **"Statistics"** in the sidebar to see:
- Summary cards with key metrics
- Bar chart of duplicates by file category
- Total data processed

---

## Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl+O` | Add folder to scan list |
| `Ctrl+S` | Start scan |
| `Ctrl+E` | Export report |
| `Ctrl+A` | Select all duplicates |
| `Delete` | Delete selected to Recycle Bin |
| `F5` | Refresh results view |
| `Escape` | Stop current scan |
| `Double-click` | Open file with default app |
| `Right-click` | Show context menu |

---

## Right-Click Context Menu

When you right-click a file in the results:

- Open File
- Open Containing Folder
- Copy Path
- Mark for Deletion / Unmark
- Mark Group / Unmark Group
- Delete (Recycle Bin)
- Delete (Permanent)
- Properties

---

## How Detection Works

The app uses a **3-phase approach** for both speed and accuracy:

```
Phase 1: Size Grouping
    Files with unique sizes cannot be duplicates.
    Only files sharing a size proceed to Phase 2.

Phase 2: Partial Hash (8KB)
    Read only the first 8KB of each candidate file.
    Files with different partial hashes are eliminated.

Phase 3: Full Hash
    Complete SHA-256 (or MD5/SHA-1) hash of remaining files.
    Only files with identical full hashes are true duplicates.
```

This means if you have 100,000 files but only 5,000 share sizes, only those 5,000 get partially hashed. If 500 survive partial hashing, only those 500 get fully hashed. This makes scanning very fast even on large drives.

---

## File Categories

The app automatically categorizes files:

| Category | Extensions |
|----------|-----------|
| Images | jpg, jpeg, png, gif, bmp, webp, ico, tiff, svg |
| Videos | mp4, avi, mkv, mov, wmv, flv, webm, m4v, mpg |
| Music | mp3, wav, flac, aac, ogg, wma, m4a, opus |
| Documents | pdf, doc, docx, xls, xlsx, ppt, pptx, odt, rtf |
| Archives | zip, rar, 7z, tar, gz, bz2, xz, cab, iso |
| Code/Text | txt, py, js, java, c, cpp, html, css, json, etc. |
| Other | Everything else |

---

## Settings

Settings are automatically saved to `~/.dupfinder_settings.json` and include:
- Window size and position
- Selected hash algorithm
- Recent directories
- Scan profile preference

---

## Troubleshooting

**App doesn't launch:**
- Make sure Python 3.8+ is installed: `python --version`
- Make sure tkinter is available: `python -c "import tkinter"`

**No image previews:**
- Install Pillow: `pip install Pillow`

**Permission errors during scan:**
- Run as Administrator for full access
- Or use "Standard" profile which skips system directories

**Scan is slow:**
- Use "Quick Scan" profile for faster results
- Use MD5 instead of SHA-256 (select in top-right dropdown)
- Exclude large file extensions you don't care about

---

## Project Structure

```
dupliocate-file-finder/
├── duplicate_finder.py    # Main application (single file, ~1900 lines)
├── README.md              # This file
├── LICENSE                # MIT License
└── .gitignore             # Git ignore rules
```

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## Author

**Pavan Kumar**

- GitHub: [@Pavankumar77theblaster](https://github.com/Pavankumar77theblaster)
