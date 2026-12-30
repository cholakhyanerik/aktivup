---
description: "Python conventions of the project"
trigger: glob
globs: "src/**/*.py, worker/*.py, scripts/*.py, tests/*.py"
---
# Python

- Python 3.15 features are welcome: `match`, `:=`, `X | None`, `dict | dict`. No compatibility code for older versions.
- One exception: code of the site must also run on 3.14, Python Workers have nothing newer. No syntax or modules that only 3.15 has: ruff checks the syntax of `src/` and `worker/` as 3.14.
- Standard library first. A new package needs a reason in `MEMORY.md`. Today: Flask, Pillow, waitress.
- Paths with `pathlib`, text files always with `encoding="utf-8"`: the owner works on Windows.
- Code must run on Windows, macOS and Linux: no shell scripts, no POSIX-only modules. The only JavaScript files of the server are `scrypt.mjs` and `send.mjs`.
- Line length 110, `ruff format` decides the style.
- Comments and docstrings explain why, not what. Existing ones are in Russian, keep the language of the file.
- No layers "for the future": no repositories, services or factories around one function.
