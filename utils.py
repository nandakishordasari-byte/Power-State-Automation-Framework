import os
import sys
import time
import subprocess
import ctypes
import winreg

REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
REG_NAME = "PowerStateAutomation"

def check_power_states_support() -> dict:
    """
    Queries powercfg /a to check if Hibernate and Connected Standby (S0 Low Power Idle)
    are supported and available on this system.
    Returns a dict with boolean flags: {"hibernate": bool, "modern_standby": bool}
    """
    try:
        res = subprocess.run(["powercfg", "/a"], capture_output=True, text=True, check=True)
        stdout = res.stdout
    except Exception as e:
        # Fallback if command fails
        return {"hibernate": False, "modern_standby": False}
    
    # Standard output parsing: split by the "not available" header
    parts = stdout.split("The following sleep states are not available on this system:")
    available_part = parts[0]
    
    if "The following sleep states are available on this system:" in available_part:
        available_part = available_part.split("The following sleep states are available on this system:")[1]
        
    hibernate = "hibernate" in available_part.lower()
    modern_standby = "s0 low power idle" in available_part.lower()
    
    return {
        "hibernate": hibernate,
        "modern_standby": modern_standby
    }

def enable_autostart() -> bool:
    """
    Registers the script in HKCU Run key to automatically run with --resume on startup.
    """
    script_path = os.path.abspath(sys.argv[0])
    cmd = f'"{sys.executable}" "{script_path}" --resume'
    
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_SET_VALUE)
        with key:
            winreg.SetValueEx(key, REG_NAME, 0, winreg.REG_SZ, cmd)
        return True
    except Exception:
        return False

def disable_autostart() -> bool:
    """
    Removes the script from HKCU Run key to clean up autostart behavior.
    """
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_SET_VALUE)
        with key:
            winreg.DeleteValue(key, REG_NAME)
        return True
    except FileNotFoundError:
        # Already deleted or never existed
        return True
    except Exception:
        return False

def is_autostart_enabled() -> bool:
    """
    Checks if the script is currently registered in HKCU Run registry key.
    """
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_READ)
        with key:
            winreg.QueryValueEx(key, REG_NAME)
            return True
    except FileNotFoundError:
        return False
    except Exception:
        return False

def turn_off_display():
    """
    Turns off the display to trigger Connected Standby (S0 Low Power Idle).
    HWND_BROADCAST = 0xFFFF
    WM_SYSCOMMAND = 0x0112
    SC_MONITORPOWER = 0xF170
    2 = Turn off
    """
    ctypes.windll.user32.SendMessageW(0xFFFF, 0x0112, 0xF170, 2)

def wake_display():
    """
    Wakes up the display by sending SC_MONITORPOWER command and simulating mouse activity.
    -1 = Turn on
    """
    # SC_MONITORPOWER = 0xF170, Turn on = -1
    ctypes.windll.user32.SendMessageW(0xFFFF, 0x0112, 0xF170, -1)
    
    # Simulate a small mouse move to trigger OS to refresh display state
    # MOUSEEVENTF_MOVE = 0x0001
    ctypes.windll.user32.mouse_event(0x0001, 1, 1, 0, 0)
    time.sleep(0.1)
    ctypes.windll.user32.mouse_event(0x0001, -1, -1, 0, 0)
