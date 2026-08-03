import os
import sys
import argparse

from config import PowerTestConfig
from logger import PowerTestLogger
from report_generator import ReportGenerator
from power_manager import PowerStateManager
import utils

def prompt_user_for_inputs(capabilities: dict) -> tuple:
    """
    Displays an interactive CLI menu to gather power state, cycle count, and delays.
    """
    print("\n" + "=" * 60)
    print("   POWER STATE AUTOMATION FRAMEWORK - CONFIGURATION")
    print("=" * 60)
    
    # 1. Power State Menu
    states = ["sleep", "hibernate", "shutdown", "reboot", "modern_standby"]
    print("\nSelect the target power state:")
    for idx, s in enumerate(states, 1):
        supported_suffix = ""
        if s == "hibernate":
            supported_suffix = " (Supported)" if capabilities["hibernate"] else " (NOT Supported/Enabled)"
        elif s == "modern_standby":
            supported_suffix = " (Supported)" if capabilities["modern_standby"] else " (NOT Supported)"
        else:
            supported_suffix = " (Supported)"
            
        print(f"  {idx}. {s.upper()}{supported_suffix}")
        
    while True:
        try:
            choice = input("\nEnter choice (1-5): ").strip()
            if not choice:
                continue
            choice_idx = int(choice) - 1
            if 0 <= choice_idx < len(states):
                selected_state = states[choice_idx]
                
                # Check capability constraints
                if selected_state == "hibernate" and not capabilities["hibernate"]:
                    print("Error: Hibernate is not supported or enabled on this system. Pick another state.")
                    continue
                if selected_state == "modern_standby" and not capabilities["modern_standby"]:
                    print("Error: Connected Standby (Modern Standby) is not supported. Pick another state.")
                    continue
                    
                break
            else:
                print("Invalid option. Please choose a number between 1 and 5.")
        except ValueError:
            print("Invalid input. Please enter a valid number.")
            
    # 2. Cycles Input
    while True:
        try:
            cycles_str = input("\nEnter number of test cycles (default: 1): ").strip()
            if not cycles_str:
                cycles = 1
                break
            cycles = int(cycles_str)
            if cycles > 0:
                break
            else:
                print("Number of cycles must be greater than 0.")
        except ValueError:
            print("Invalid input. Please enter an integer.")
            
    # 3. Wait Before Input
    while True:
        try:
            wait_b_str = input("Enter wait time before transition in seconds (default: 10): ").strip()
            if not wait_b_str:
                wait_before = 10
                break
            wait_before = int(wait_b_str)
            if wait_before >= 0:
                break
            else:
                print("Wait time must be non-negative.")
        except ValueError:
            print("Invalid input. Please enter an integer.")
            
    # 4. Wait After Input
    while True:
        try:
            wait_a_str = input("Enter wait time after transition in seconds (default: 10): ").strip()
            if not wait_a_str:
                wait_after = 10
                break
            wait_after = int(wait_a_str)
            if wait_after >= 0:
                break
            else:
                print("Wait time must be non-negative.")
        except ValueError:
            print("Invalid input. Please enter an integer.")
            
    print("=" * 60 + "\n")
    return selected_state, cycles, wait_before, wait_after

def main():
    parser = argparse.ArgumentParser(
        description="Windows Power State Automation Framework",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    parser.add_argument("-s", "--state", type=str, 
                        choices=["sleep", "hibernate", "shutdown", "reboot", "modern_standby"],
                        help="Target power state for testing")
    parser.add_argument("-c", "--cycles", type=int, help="Number of test cycles")
    parser.add_argument("-b", "--wait-before", type=int, help="Wait time before transition (seconds)")
    parser.add_argument("-a", "--wait-after", type=int, help="Wait time after transition (seconds)")
    parser.add_argument("-r", "--resume", action="store_true", help="Resume an interrupted power state test cycle")
    parser.add_argument("-cfg", "--config-path", type=str, default="config.json", help="Path to config JSON file")
    parser.add_argument("-i", "--interactive", action="store_true", help="Force interactive mode")
    
    args = parser.parse_args()
    
    # Load configuration file (generates config.json with defaults if missing)
    config = PowerTestConfig(args.config_path)
    
    # Initialize classes
    logger = PowerTestLogger(log_dir=config.log_dir, log_file=config.log_file)
    report_gen = ReportGenerator(reports_dir=config.reports_dir)
    power_mgr = PowerStateManager(config, logger, report_gen)
    
    # Resume flow
    if args.resume:
        if not os.path.exists(power_mgr.state_file):
            logger.error("Error: No saved state found. Cannot resume.")
            sys.exit(1)
        try:
            power_mgr.resume_test()
        except Exception as e:
            logger.error(f"Error during test resumption: {e}")
            sys.exit(1)
        sys.exit(0)
        
    # Check if a state file already exists (implies previous test was interrupted and not resumed)
    if os.path.exists(power_mgr.state_file):
        print("WARNING: An interrupted power test state was detected.")
        choice = input("Do you want to RESUME the previous test? (y/n, default: y): ").strip().lower()
        if not choice or choice == 'y':
            try:
                power_mgr.resume_test()
            except Exception as e:
                logger.error(f"Error during test resumption: {e}")
                sys.exit(1)
            sys.exit(0)
        else:
            logger.info("Discarding old test state.")
            power_mgr.cleanup()
            
    # Resolve parameters
    state = args.state
    cycles = args.cycles
    wait_before = args.wait_before
    wait_after = args.wait_after
    
    # Determine if we need interactive input
    # Interactive mode is triggered if forced, OR if state and cycles are not specified via CLI
    is_interactive = args.interactive or (not state and not cycles)
    
    if is_interactive:
        state, cycles, wait_before, wait_after = prompt_user_for_inputs(power_mgr.capabilities)
    else:
        # Override with config settings if command line options are omitted
        if not state:
            state = config.default_state
        if not cycles:
            cycles = config.cycles
        if wait_before is None:
            wait_before = config.wait_before_seconds
        if wait_after is None:
            wait_after = config.wait_after_seconds
            
        # Validate CLI parameters
        state = state.lower()
        if state not in ["sleep", "hibernate", "shutdown", "reboot", "modern_standby"]:
            logger.error(f"Invalid state: {state}")
            sys.exit(1)
        if cycles <= 0:
            logger.error("Cycles must be positive.")
            sys.exit(1)
        if wait_before < 0 or wait_after < 0:
            logger.error("Wait times must be non-negative.")
            sys.exit(1)
            
    # Execute the test
    try:
        power_mgr.start_test(
            state=state,
            total_cycles=cycles,
            wait_before=wait_before,
            wait_after=wait_after
        )
    except Exception as e:
        logger.error(f"Test run failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
