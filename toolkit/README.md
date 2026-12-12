# Audio investigation toolkit

## Install in WSL

From the repository root, activate the existing environment and install the
toolkit in editable mode.

```bash
source ~/.venvs/audio-investigation/bin/activate
python -m pip install -e ./toolkit
python -m pip check
```

In a new shell, activate the same environment again. From any directory,
check which checkout Python imports.

```bash
python -c 'import audio_investigation as audio; print(audio.__file__)'
```

The path should end in `toolkit/src/audio_investigation/__init__.py`.
Edits to Python source take effect in new Python processes. Repeat the
editable install after changing dependencies or entry points.
