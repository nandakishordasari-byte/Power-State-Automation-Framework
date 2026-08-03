# Power State Automation Framework

A production-ready Python automation framework designed to execute configurable power-state test cycles (Sleep, Hibernate, Shutdown, Reboot, and Connected Standby) on Windows systems.

---

## Features

- **Multi-State Support**: Fully automates Sleep, Hibernate, Shutdown, Warm Restart (Reboot), and Connected/Modern Standby.
- **Reboot & Shutdown Resilience**: Uses Windows registry-based custom startup entries (`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`) and session state serialization (`state.json`) to seamlessly resume execution after a reboot or shutdown.
- **System Capabilities Auto-Detection**: Queries `powercfg /a` to identify whether Hibernate or Connected Standby are supported and enabled before initiating test cycles.
- **Dual Execution Modes**: 
  - **CLI Mode**: Set parameters via arguments for scripting and automation.
  - **Interactive Mode**: Prompts user with a self-validating terminal menu if no parameters are specified.
- **Configurability**: Wait times before and after transitions, cycle counts, and logging directories are fully configurable via `config.json`.
- **Comprehensive Logging**: Outputs timestamps, transition stages (Entering/Exiting), success/failure details, and cycle counts to both console and `logs/power_test.log`.
- **Rich Reports**: Generates JSON and CSV summary reports in the `reports/` folder at the end of each test run containing cycle metrics and duration averages.
- **Developer-Friendly Extensibility**: Allows adding custom power state handlers by registering them in the `PowerStateManager`.

---

## Folder Structure

```
PowerStateAutomation/
├── main.py                # Main orchestrator & CLI parser
├── config.py              # Configuration manager (JSON-based)
├── power_manager.py       # PowerStateManager class (handles transitions & cycle loops)
├── logger.py              # PowerTestLogger (unified console and file logger)
├── report_generator.py    # ReportGenerator (CSV and JSON exporter)
├── utils.py               # Low-level Windows OS integrations (ctypes / powercfg / winreg)
├── logs/                  # Log files directory (auto-created)
├── reports/               # Test summary reports directory (auto-created)
├── tests/                 # Unit test suite
│   └── test_framework.py  # Mock-based unit tests for all components
├── config.json            # Configuration file (auto-created on first run)
└── README.md              # Framework documentation
```

---

## Setup & Requirements

- **Operating System**: Windows 10 / Windows 11
- **Python Version**: Python 3 (Python 3.10+ recommended)
- **Dependencies**: Uses built-in Python standard libraries (`ctypes`, `subprocess`, `winreg`, `json`, `csv`, `unittest`). No external package installations are required!

---

## Usage

### Running the Script

To start the interactive configuration menu, run:
```bash
py main.py
```

### CLI Command Options

You can automate execution using command-line arguments:
```bash
py main.py --state <state> --cycles <cycles> --wait-before <seconds> --wait-after <seconds>
```

#### Available Arguments:
- `-s`, `--state`: Power state to test (`sleep`, `hibernate`, `shutdown`, `reboot`, `modern_standby`).
- `-c`, `--cycles`: Number of cycles to execute (positive integer).
- `-b`, `--wait-before`: Buffer delay in seconds before triggering the power state (default: `10`).
- `-a`, `--wait-after`: Buffer delay in seconds after resuming/waking before continuing to the next cycle (default: `10`).
- `-cfg`, `--config-path`: Custom path for configuration file (default: `config.json`).
- `-i`, `--interactive`: Force the interactive menu even if other arguments are supplied.
- `-r`, `--resume`: Resume an interrupted cycle (normally handled automatically).

#### Example CLI Command:
Run 3 cycles of Sleep with a 15-second wait before sleeping and 20-second wait after waking:
```bash
py main.py --state sleep --cycles 3 --wait-before 15 --wait-after 20
```

---

## Reboot & Shutdown Resumption Design

For **Reboot** and **Shutdown** states, the execution spans across system restarts. The framework recovers automatically using this design:
1. Before starting a reboot/shutdown transition, the framework registers a launch command (`py <path_to_main.py> --resume`) in the Windows Current User Run key (`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`).
2. The current progress, history, and configuration details are serialized into `state.json`.
3. The system restarts or shuts down.
4. When the user logs back in (autologin is recommended for unattended testing), Windows automatically launches the script with the `--resume` flag.
5. The script loads `state.json`, detects that the system was in transition, logs the success and duration, waits for the post-transition delay, and resumes the remaining cycles.
6. Once all cycles are completed, the script automatically deletes `state.json` and removes the registry run key to clean up.

---

## Configuration (`config.json`)

The first time you run `main.py`, a default `config.json` is generated:
```json
{
    "default_state": "sleep",
    "cycles": 1,
    "wait_before_seconds": 10,
    "wait_after_seconds": 10,
    "log_dir": "logs",
    "log_file": "power_test.log",
    "reports_dir": "reports"
}
```
You can edit this file to change defaults.

---

## Adding Custom Power States (Extensibility)

The `PowerStateManager` is designed with extensibility in mind. You can add new custom power states without changing the core cycle loop.

1. Implement a new method in your code that handles the power state transition:
   ```python
   def custom_transition_handler(self):
       # Put your custom transition logic here (e.g. calling subprocess or ctypes)
       pass
   ```
2. Register the handler in `PowerStateManager`:
   ```python
   manager.register_handler("my_custom_state", custom_transition_handler)
   ```

---

## Running Unit Tests

Run the test suite using Python's standard `unittest` framework:
```bash
py -m unittest tests/test_framework.py
```
These tests verify core logic (configuration, state files, command formatting, capability parsing) using mock objects, meaning it is safe to run them without triggering actual system restarts.
