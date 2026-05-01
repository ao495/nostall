# Example: Broken venv Recovery

## Scenario

The virtual environment is present, but package tooling is incomplete or broken.

Typical symptoms:

```text
No module named pip
No module named pytest
```

## Strategy

NoStall can escalate from fast repair to environment repair:

```text
direct_install_strategy
  -> python -m pip install pytest

requirements_install_strategy
  -> python -m pip install --upgrade pip
  -> python -m pip install -r requirements.txt

env_rebuild_strategy
  -> python -m ensurepip --upgrade
  -> python -m pip install -r requirements.txt
```

## Verification

The repair is only accepted when:

```text
python -m pytest --version
```

passes and the score reaches the success threshold.

