# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2025-10-11

### Added
- **Core Framework**: Initial release of the `NoStallRouter` with stall detection, self-explanation, and context monitoring capabilities.
- **PDCA Cycle**: A self-tuning mechanism (`PDCAController`) that analyzes performance and adjusts thresholds automatically.
- **Configuration**: Centralized configuration management (`ConfigManager`) with support for YAML files and environment variables.
- **Reliability**: Automatic retry and log backup/recovery mechanism (`RecoveryHandler`) to safeguard against runtime errors.
- **API Server**: A basic FastAPI server (`no_stall/server.py`) to expose router functionality over HTTP.
- **Monitoring**: A terminal-based dashboard (`tools/no_stall_dashboard.py`) for real-time monitoring of key metrics.
- **CI/CD**: A GitHub Actions workflow (`.github/workflows/tests.yml`) to run tests automatically.
- **Documentation**: Comprehensive `README.md` and a `CHANGELOG.md`.

### Changed
- Project officially versioned at `1.0.0`.

### Fixed
- Corrected various bugs during the development of beta features, including unicode errors on Windows and state management issues in the example runner.

## [1.1.0] - 2026-02-24

### Changed
- **Drift coupling default:** `drift_coupling.mode` defaulted to `exp` and `drift_coupling.k` set to `1.05` based on long A/B evaluation (100 cycles) showing improved drift reduction and stable dynamics compared to previous linear default. See `artifacts/ab_long_exp_k1_05/` for analysis artifacts.

