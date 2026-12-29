# Contributing

Thank you for contributing to the Shark Local Home Assistant Integration. This guide covers the local setup and
checks used by the project.

## Development setup

Shark Local requires Python 3.14 or newer.

1. Clone the repository and enter it:

   ```bash
   git clone https://github.com/sharkiqlibs/ha-sharklocal.git
   cd ha-sharklocal
   ```

2. Create and activate a virtual environment:

   ```bash
   python3.14 -m venv .venv
   source .venv/bin/activate
   ```

   On Windows, activate the environment with:

   ```powershell
   .venv\Scripts\Activate.ps1
   ```

3. Install the project with its development dependencies:

   ```bash
   python -m pip install --upgrade pip
   python -m pip install ".[dev]"
   ```

4. Install the repository hooks:

   ```bash
   prek install
   ```

## Development environment

The integration is in `custom_components/shark_local/`. Tests use
`pytest-homeassistant-custom-component` and are located in `tests/`.

To try changes in Home Assistant, copy or symlink
`custom_components/shark_local` into your Home Assistant configuration directory
under `custom_components/`, then restart Home Assistant. Use a test machine or
instance when possible because this integration communicates with local
devices and fixture-based tests do not exercise physical hardware.

Do not commit real vacuum hosts, MAC addresses, credentials, MQTT credentials,
or other device-specific information.

## Style guide

- Follow the existing Home Assistant custom integration structure.
- Use type hints for public functions and methods.
- Keep functions focused and avoid unnecessary abstraction.
- Use `async` APIs for I/O and keep blocking work out of the event loop.
- Use `ruff` for formatting and linting. Ruff configuration is in `pyproject.toml`.
- Follow the Google docstring convention configured for Ruff.
- Use double quotes for Python strings and four spaces for indentation.
- Run formatters and lint checks before committing.

The repository configuration bans some APIs and enforces import sorting and
other Home Assistant conventions. If a lint rule conflicts with established
integration patterns, preserve existing behavior and explain the exception in
the pull request rather than suppressing rules broadly.

## Testing

Run the complete test suite:

```bash
pytest
```

`pytest` prints full per-file coverage directly in the terminal (including
missing lines) via the default pytest-cov configuration.

Run a single test module or test:

```bash
pytest tests/test_config_flow.py
pytest tests/test_config_flow.py::test_user_flow_success
```

Use the existing fixtures and mocks in `tests/conftest.py` when adding tests.
Mock network, REST, MQTT, and Home Assistant boundaries; do not require a
physical vacuum for automated tests. Tests for config entries, entities,
coordinators, and flows should cover success and failure behavior.

The project coverage goal is 95% for both line and branch coverage, with a
hard minimum of 90%. Coverage reports below 95% will display warnings, while
coverage below 90% fails CI and Codecov checks.

## Linting and formatting

Check lint errors:

```bash
ruff check .
```

Apply Ruff fixes and formatting:

```bash
ruff check --fix .
ruff format .
```

Verify formatting without changing files:

```bash
ruff format --check .
```

Run all configured pre-commit hooks:

```bash
prek run --all-files
```

The hooks check Ruff fixes and formatting, JSON and YAML syntax, trailing
whitespace, and end-of-file newline consistency.

## Pull requests

Before opening a pull request:

1. Create a focused branch and keep the change limited to one issue or feature.
2. Add or update tests for behavior changes.
3. Run `ruff check .`, `ruff format --check .`, `pytest`, and `prek run --all-files`.
4. Summarize the behavior change and testing performed in the pull request.

GitHub Actions runs Ruff, pytest, and Home Assistant Hassfest validation on
pushes and pull requests.
