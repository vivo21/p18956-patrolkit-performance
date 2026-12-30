# Offline wheelhouse

This directory contains unmodified upstream wheels for the task's pinned runtime:

- CPython **3.13**, Windows **x86_64** (`win_amd64`) and Linux **x86_64**
  (`manylinux2014_x86_64` / `manylinux_2_17_x86_64`).
- Direct requirements from `requirements.txt`:
  Django 5.1.15, psycopg[binary] 3.3.11, pytest 8.4.2, pytest-django 4.11.1.
- Transitive wheels: asgiref 3.14.0, colorama 0.4.6, exceptiongroup 1.3.2,
  iniconfig 2.3.1, packaging 26.4, pluggy 1.7.0, pygments 2.21.1,
  sqlparse 0.6.1, tomli 2.5.0 (cp313 win/manylinux), typing_extensions 4.16.0,
  tzdata 2026.6.

`requirements-optional.txt` (django-debug-toolbar) is optional and is **not** in this
wheelhouse; the verifier does not install or require it.

## Offline install

```bash
python -m pip install --disable-pip-version-check --no-index --find-links wheelhouse -r requirements.txt
```

`run.sh` and `run.ps1` automatically use `--no-index --find-links wheelhouse`.
No network index is consulted at runtime.

## Verify

```bash
sha256sum -c wheelhouse/SHA256SUMS.txt          # POSIX
# Windows PowerShell:
Get-Content wheelhouse/SHA256SUMS.txt | ForEach-Object { $h,$f = $_ -split '  ',2; if ((Get-FileHash "wheelhouse/$f" -Algorithm SHA256).Hash.ToLower() -ne $h) { throw "bad $f" } }
```

## Rebuild for another platform

```bash
python scripts/build_wheelhouse.py --platform win_amd64 --platform manylinux2014_x86_64
```

The build script downloads the same pinned requirement set with
`pip download --only-binary=:all: --python-version 3.13 --implementation cp --abi cp313`
and rewrites `wheelhouse/SHA256SUMS.txt`. The wheels are third-party dependencies
under the licenses listed in `SOURCES.md`; they are not project code.
