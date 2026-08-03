import os
import sys
import time
import json
import datetime
import subprocess
import ctypes
from typing import Dict, List, Any, Optional

import utils

class PowerStateManager:
    """
    Manages the execution of power state transitions (sleep, hibernate, shutdown,
    reboot, modern standby) for configurable cycles on Windows.
    Saves running state to allow resumption after reboots/shutdowns.
    """
    def __init__(self, config, logger, report_generator, state_file: str = "state.json"):
        self.config = config
        self.logger = logger
        self.report_generator = report_generator
        self.state_file = state_file
        
        # Current run parameters (loaded from config or arguments)
        self.state = ""
        self.total_cycles = 0
        self.current_cycle = 1
        self.wait_before = 10
        self.wait_after = 10
        
        # Running status
        self.in_transition = False
        self.last_transition_start = ""
        self.history: List[Dict[str, Any]] = []
        
        # System capabilities
        self.capabilities = utils.check_power_states_support()
        
        # Register extensible handlers for each state
        self.handlers = {
            "sleep": self._transition_sleep,
            "hibernate": self._transition_hibernate,
            "shutdown": self._transition_shutdown,
            "reboot": self._transition_reboot,
            "modern_standby": self._transition_modern_standby
        }

    def register_handler(self, state_name: str, handler_func):
        """
        Extensibility feature: Register a custom power state transition handler.
        """
        self.handlers[state_name.lower()] = handler_func

    def save_state(self):
        """
        Persists current test state to disk.
        """
        state_data = {
            "state": self.state,
            "total_cycles": self.total_cycles,
            "current_cycle": self.current_cycle,
            "wait_before": self.wait_before,
            "wait_after": self.wait_after,
            "in_transition": self.in_transition,
            "last_transition_start": self.last_transition_start,
            "history": self.history
        }
        try:
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(state_data, f, indent=4)
        except Exception as e:
            self.logger.error(f"Failed to save state to {self.state_file}: {e}")

    def load_state(self) -> bool:
        """
        Loads test state from disk. Returns True if successful.
        """
        if not os.path.exists(self.state_file):
            return False
        try:
            with open(self.state_file, "r", encoding="utf-8") as f:
                state_data = json.load(f)
                self.state = state_data.get("state", "")
                self.total_cycles = state_data.get("total_cycles", 0)
                self.current_cycle = state_data.get("current_cycle", 1)
                self.wait_before = state_data.get("wait_before", 10)
                self.wait_after = state_data.get("wait_after", 10)
                self.in_transition = state_data.get("in_transition", False)
                self.last_transition_start = state_data.get("last_transition_start", "")
                self.history = state_data.get("history", [])
            return True
        except Exception as e:
            self.logger.error(f"Failed to load state from {self.state_file}: {e}")
            return False

    def cleanup(self):
        """
        Cleans up the saved state file and registry autostart entry.
        """
        if os.path.exists(self.state_file):
            try:
                os.remove(self.state_file)
            except Exception as e:
                self.logger.error(f"Failed to delete state file {self.state_file}: {e}")
                
        # Clean registry autostart
        if utils.is_autostart_enabled():
            self.logger.info("Cleaning up startup registry entry...")
            utils.disable_autostart()

    def start_test(self, state: str, total_cycles: int, wait_before: int, wait_after: int):
        """
        Starts a fresh power-state test execution.
        """
        self.state = state.lower()
        self.total_cycles = total_cycles
        self.wait_before = wait_before
        self.wait_after = wait_after
        self.current_cycle = 1
        self.in_transition = False
        self.last_transition_start = ""
        self.history = []
        
        # Validate that the power state is registered
        if self.state not in self.handlers:
            raise ValueError(f"Unsupported power state: '{state}'. Supported states: {list(self.handlers.keys())}")
            
        # Verify system capability
        if self.state == "hibernate" and not self.capabilities["hibernate"]:
            raise RuntimeError("Hibernate is not supported or enabled on this system.")
            
        if self.state == "modern_standby" and not self.capabilities["modern_standby"]:
            raise RuntimeError("Modern Standby (S0 Low Power Idle) is not supported on this system.")
            
        # Register autostart for reboot/shutdown cycles
        if self.state in ("reboot", "shutdown"):
            self.logger.info("Registering autostart registry entry for resumption...")
            if not utils.enable_autostart():
                self.logger.warning("Could not register registry autostart. Test might not auto-resume.")
                
        self.logger.info(f"Starting test: state={self.state.upper()}, cycles={self.total_cycles}, "
                         f"wait_before={self.wait_before}s, wait_after={self.wait_after}s")
                         
        self.save_state()
        self.run_test_loop()

    def resume_test(self) -> bool:
        """
        Resumes an interrupted test execution (reboot/shutdown).
        """
        if not self.load_state():
            self.logger.error("No valid state found to resume.")
            return False
            
        self.logger.info(f"Resuming power state test cycle {self.current_cycle} of {self.total_cycles}...")
        
        # If we were in transition, complete it
        if self.in_transition:
            end_time = datetime.datetime.now()
            
            # Detect crash if state was meant to suspend/hibernate in-place but resumed via startup
            if self.state in ("sleep", "hibernate", "modern_standby"):
                error_msg = f"Unexpected process exit/crash during {self.state.upper()}."
                self.logger.log_transition(
                    cycle_num=self.current_cycle,
                    state=self.state,
                    stage="Exiting",
                    status="FAILED",
                    details=error_msg
                )
                self.history.append({
                    "cycle": self.current_cycle,
                    "state": self.state,
                    "start_time": self.last_transition_start,
                    "end_time": end_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "status": "FAILED",
                    "error": error_msg
                })
            else:
                # Reboot/Shutdown successfully completed transition
                start_time = datetime.datetime.strptime(self.last_transition_start, "%Y-%m-%d %H:%M:%S")
                duration = (end_time - start_time).total_seconds()
                
                self.logger.log_transition(
                    cycle_num=self.current_cycle,
                    state=self.state,
                    stage="Exiting",
                    status="SUCCESS",
                    details=f"System resumed successfully. Duration: {duration:.2f}s"
                )
                self.history.append({
                    "cycle": self.current_cycle,
                    "state": self.state,
                    "start_time": self.last_transition_start,
                    "end_time": end_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "status": "SUCCESS",
                    "error": None
                })
                
            self.in_transition = False
            self.save_state()
            
            # Post-transition delay after successful wake/reboot
            if self.history[-1]["status"] == "SUCCESS":
                self.logger.info(f"Waiting {self.wait_after} seconds post-transition...")
                time.sleep(self.wait_after)
                
            self.current_cycle += 1
            self.save_state()
            
        self.run_test_loop()
        return True

    def run_test_loop(self):
        """
        Iterates and triggers transitions until all cycles are completed.
        """
        while self.current_cycle <= self.total_cycles:
            self.logger.info(f"\n--- Starting Cycle {self.current_cycle} of {self.total_cycles} ---")
            
            # Pre-transition delay
            self.logger.info(f"Waiting {self.wait_before} seconds pre-transition...")
            time.sleep(self.wait_before)
            
            start_time = datetime.datetime.now()
            self.last_transition_start = start_time.strftime("%Y-%m-%d %H:%M:%S")
            self.in_transition = True
            self.save_state()
            
            self.logger.log_transition(
                cycle_num=self.current_cycle,
                state=self.state,
                stage="Entering",
                status="IN_PROGRESS"
            )
            
            error_msg = None
            try:
                # Trigger transition (this will suspend/reboot/shutdown)
                self.execute_transition(self.state)
                
                # Below code runs immediately only for sleep, hibernate (if suspend-in-place works),
                # and modern standby since they resume in-process.
                # For reboot/shutdown, the process terminates here.
                
                end_time = datetime.datetime.now()
                self.logger.log_transition(
                    cycle_num=self.current_cycle,
                    state=self.state,
                    stage="Exiting",
                    status="SUCCESS",
                    details=f"Duration: {(end_time - start_time).total_seconds():.2f}s"
                )
                status = "SUCCESS"
                
            except Exception as e:
                end_time = datetime.datetime.now()
                error_msg = str(e)
                self.logger.log_transition(
                    cycle_num=self.current_cycle,
                    state=self.state,
                    stage="Exiting",
                    status="FAILED",
                    details=f"Error: {error_msg}"
                )
                status = "FAILED"
                
            # If still alive, record cycle results
            self.history.append({
                "cycle": self.current_cycle,
                "state": self.state,
                "start_time": self.last_transition_start,
                "end_time": end_time.strftime("%Y-%m-%d %H:%M:%S"),
                "status": status,
                "error": error_msg
            })
            
            self.in_transition = False
            self.save_state()
            
            # Post-transition delay
            if status == "SUCCESS":
                self.logger.info(f"Waiting {self.wait_after} seconds post-transition...")
                time.sleep(self.wait_after)
                
            self.current_cycle += 1
            self.save_state()
            
        # Completion
        self.finish_test()

    def execute_transition(self, state: str):
        """
        Executes the registered handler for the target power state.
        """
        handler = self.handlers.get(state)
        if not handler:
            raise NotImplementedError(f"No transition handler implemented for state '{state}'")
        handler()

    # --- Power State Handlers ---

    def _transition_sleep(self):
        """
        Suspends the system (sleep state).
        SetSuspendState(0, 0, 0)
        """
        # ctypes: Suspend=0 (sleep), Force=0, DisableWake=0
        res = ctypes.windll.powrprof.SetSuspendState(0, 0, 0)
        if res == 0:
            raise RuntimeError("ctypes SetSuspendState(0,0,0) call returned 0 (Failure)")

    def _transition_hibernate(self):
        """
        Suspends the system to disk (hibernate state).
        SetSuspendState(1, 0, 0)
        """
        # ctypes: Suspend=1 (hibernate), Force=0, DisableWake=0
        res = ctypes.windll.powrprof.SetSuspendState(1, 0, 0)
        if res == 0:
            # Fallback to command line
            res_cmd = subprocess.run(["shutdown", "/h"], capture_output=True, text=True)
            if res_cmd.returncode != 0:
                raise RuntimeError(f"Shutdown /h failed: {res_cmd.stderr.strip()}")

    def _transition_shutdown(self):
        """
        Powers down the system.
        """
        res = subprocess.run(
            ["shutdown", "/s", "/t", "0", "/f", "/d", "u:4:1", "/c", "Power State Automation: Test Shutdown"],
            capture_output=True,
            text=True
        )
        if res.returncode != 0:
            raise RuntimeError(f"shutdown /s command failed: {res.stderr.strip()}")
            
        # Give system time to execute command before process terminates
        time.sleep(10)

    def _transition_reboot(self):
        """
        Warm restarts the system.
        """
        res = subprocess.run(
            ["shutdown", "/r", "/t", "0", "/f", "/d", "u:4:2", "/c", "Power State Automation: Test Reboot"],
            capture_output=True,
            text=True
        )
        if res.returncode != 0:
            raise RuntimeError(f"shutdown /r command failed: {res.stderr.strip()}")
            
        # Give system time to execute command before process terminates
        time.sleep(10)

    def _transition_modern_standby(self):
        """
        Triggers Connected Standby (S0 low-power idle) by turning off the display,
        simulating wait in-process, and then waking up the display.
        """
        # Connected standby entry: screen off
        utils.turn_off_display()
        
        # Wait a short duration in-process to simulate standby
        # Use wait_before as the suspend duration here to let the display stay off
        suspend_duration = max(5, self.wait_before)
        time.sleep(suspend_duration)
        
        # Connected standby exit: screen on
        utils.wake_display()

    def finish_test(self):
        """
        Performs final operations after completing all test cycles.
        Generates the final report and cleans up resources.
        """
        self.logger.info("\n=== All Test Cycles Completed ===")
        
        total_cycles = len(self.history)
        successful_cycles = sum(1 for c in self.history if c["status"] == "SUCCESS")
        failed_cycles = total_cycles - successful_cycles
        
        # Calculate total execution time from first start to last end
        total_duration = 0.0
        if self.history:
            try:
                first_start = datetime.datetime.strptime(self.history[0]["start_time"], "%Y-%m-%d %H:%M:%S")
                last_end = datetime.datetime.strptime(self.history[-1]["end_time"], "%Y-%m-%d %H:%M:%S")
                total_duration = (last_end - first_start).total_seconds()
            except Exception:
                pass
                
        self.logger.info(f"Total Cycles Run: {total_cycles}")
        self.logger.info(f"Successful Cycles: {successful_cycles}")
        self.logger.info(f"Failed Cycles: {failed_cycles}")
        self.logger.info(f"Total Execution Duration: {total_duration:.2f} seconds")
        
        # Generate reports
        if self.report_generator:
            try:
                json_path, csv_path = self.report_generator.generate_reports(
                    history=self.history,
                    summary={
                        "state": self.state,
                        "total_cycles": total_cycles,
                        "successful_cycles": successful_cycles,
                        "failed_cycles": failed_cycles,
                        "total_duration_seconds": total_duration
                    }
                )
                self.logger.info(f"JSON Report written to: {json_path}")
                self.logger.info(f"CSV Report written to: {csv_path}")
            except Exception as e:
                self.logger.error(f"Failed to generate final report: {e}")
            
        # Cleanup state and registry
        self.cleanup()
