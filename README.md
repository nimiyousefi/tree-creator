# treecreate

Turn ASCII/Unicode tree diagrams into real folders and files — and turn real folders back into tree diagrams.


## Why

Ever gotten a project structure as a tree diagram — from a README, a spec doc, a ChatGPT/Claude answer — and had to build it by hand with a chain of `mkdir -p` and `touch`? Copy the diagram, run `treecreate`, done.

```
my-project/
├── src/
│   ├── main.py
│   └── utils.py
├── tests/
├── requirements.txt
└── README.md
```

↓

```bash
$ python treecreate.py
📋 Read from clipboard (6 items)

📁  my-project
📁  my-project/src
📄  my-project/src/main.py
📄  my-project/src/utils.py
📁  my-project/tests
📄  my-project/requirements.txt
📄  my-project/README.md

Done ✅  3 folders and 4 files created
```

## Features

- **Paste-free** — copy a tree diagram anywhere, then just run `treecreate`. It reads straight from your clipboard, no pasting required.
- **Two-way** — `create` builds folders/files from a tree diagram; `export` does the reverse, turning an existing folder into one.
- **Any extension** — files are created exactly as named: `.py`, `.json`, `.yaml`, `Dockerfile`, `.gitignore`, no extension at all — anything that isn't a folder.
- **Safe by default** — existing files are never overwritten unless you pass `--force`, so re-running a diagram after adding to it won't destroy your work.
- **Flexible parsing** — understands the standard Unix `tree` style (`├──`, `└──`, `│`), Windows' `tree` output, and plain ASCII (`|--`, `` `-- ``).

## Installation

```bash
git clone https://github.com/<your-username>/treecreate.git
cd treecreate
pip install -r requirements.txt
```

`pyperclip` is the only dependency, and it's only needed for clipboard support — everything else runs on the standard library alone, and the tool still works fine without it (it just falls back to manual paste). On Linux, pyperclip also needs a system clipboard tool: `sudo apt install xclip` (or `xsel`, or `wl-clipboard` under Wayland).

## Usage

### `create` — build a structure from a tree diagram

```bash
# Copy any tree diagram to your clipboard, then just run:
python treecreate.py

# ...or read it from a file:
python treecreate.py create structure.txt

# ...into a specific destination folder:
python treecreate.py create structure.txt -o ./my_project

# ...piped from stdin:
cat structure.txt | python treecreate.py

# ...overwriting files that already exist:
python treecreate.py create structure.txt -f
```

Anything ending in `/` becomes a folder; everything else is created as an empty file with that exact name and extension. Trailing comments (`app/  # main app code`) are ignored.

### `export` — turn a folder back into a tree diagram

```bash
python treecreate.py export ./my_project
```

This prints the tree and copies it to your clipboard automatically. Add `-o` to also save it to a file:

```bash
python treecreate.py export ./my_project -o structure.txt
```

Hidden files/folders (anything starting with `.`, like `.git` or `.env`) are skipped by default — add `-a` / `--all` to include them.

## Options reference

**`create`**

| Flag | Description |
|---|---|
| `input_file` | Text file with the tree diagram (optional — defaults to clipboard, then manual paste) |
| `-o, --output` | Destination folder (default: current folder) |
| `-f, --force` | Overwrite files that already exist |
| `--no-clipboard` | Skip the automatic clipboard read |

**`export`**

| Flag | Description |
|---|---|
| `path` | Folder to scan (optional — defaults to current folder) |
| `-o, --output` | Also save the result to a text file |
| `-a, --all` | Include hidden files/folders |
| `--no-clipboard` | Don't copy the result to the clipboard |

## How it works

`create` reads each line's indentation and connector characters (`├──`, `└──`, `│`) to work out nesting depth, then rebuilds the hierarchy with a small depth-indexed stack — each directory remembers its own path so later, deeper lines know exactly where to attach.

`export` walks the filesystem recursively and re-emits that same connector style. This is why the two commands round-trip: exporting a folder you just created reproduces (almost) the same diagram you started with. The only difference is ordering — `export` always lists folders first, then files, alphabetically within each group, since a filesystem doesn't remember the order things were originally typed in.

