import os
import sys
import logging

class PowerTestLogger:
    """
    A unified logger for the Power State Automation Framework.
    Logs messages to both a file and the console.
    """
    def __init__(self, log_dir="logs", log_file="power_test.log", console_level=logging.INFO, file_level=logging.DEBUG):
        self.log_dir = log_dir
        self.log_file = log_file
        
        # Ensure log directory exists
        if not os.path.exists(self.log_dir):
            os.makedirs(self.log_dir, exist_ok=True)
            
        self.log_path = os.path.join(self.log_dir, self.log_file)
        
        # Create standard logger
        self.logger = logging.getLogger("PowerStateAutomation")
        self.logger.setLevel(logging.DEBUG)
        
        # Clear existing handlers to prevent duplicate logs (important if re-initialized/resumed)
        if self.logger.hasHandlers():
            self.logger.handlers.clear()
            
        # Formatter: [Timestamp] [Level] [Message]
        file_formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        
        console_formatter = logging.Formatter(
            fmt="[%(asctime)s] %(message)s",
            datefmt="%H:%M:%S"
        )
        
        # File Handler
        try:
            file_handler = logging.FileHandler(self.log_path, mode="a", encoding="utf-8")
            file_handler.setLevel(file_level)
            file_handler.setFormatter(file_formatter)
            self.logger.addHandler(file_handler)
        except Exception as e:
            print(f"Warning: Failed to initialize file logging: {e}", file=sys.stderr)
            
        # Console Handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(console_level)
        console_handler.setFormatter(console_formatter)
        self.logger.addHandler(console_handler)

    def log_transition(self, cycle_num: int, state: str, stage: str, status: str, details: str = ""):
        """
        Log power state transition event with formatted message.
        e.g., "Cycle 1/5 | State: Sleep | Stage: Entering | Status: SUCCESS | Details: ..."
        """
        msg = f"Cycle {cycle_num} | State: {state.upper()} | Stage: {stage} | Status: {status}"
        if details:
            msg += f" | {details}"
            
        if status.upper() in ("FAIL", "ERROR", "FAILED"):
            self.logger.error(msg)
        else:
            self.logger.info(msg)

    def info(self, msg: str):
        self.logger.info(msg)

    def debug(self, msg: str):
        self.logger.debug(msg)

    def warning(self, msg: str):
        self.logger.warning(msg)

    def error(self, msg: str):
        self.logger.error(msg)

    def critical(self, msg: str):
        self.logger.critical(msg)
