import unittest
from unittest.mock import patch, MagicMock, mock_open
import os
import json
import sys

# Add parent directory to path to allow importing local modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import utils
from config import PowerTestConfig
from logger import PowerTestLogger
from report_generator import ReportGenerator
from power_manager import PowerStateManager

class TestPowerStateAutomation(unittest.TestCase):
    
    @patch('subprocess.run')
    def test_check_power_states_support_both_supported(self, mock_run):
        mock_run.return_value.stdout = """
The following sleep states are available on this system:
    Standby (S0 Low Power Idle) Network Connected
    Hibernate
    Fast Startup

The following sleep states are not available on this system:
    Standby (S1)
        """
        mock_run.return_value.returncode = 0
        res = utils.check_power_states_support()
        self.assertTrue(res["hibernate"])
        self.assertTrue(res["modern_standby"])

    @patch('subprocess.run')
    def test_check_power_states_support_none_supported(self, mock_run):
        mock_run.return_value.stdout = """
The following sleep states are available on this system:
    Standby (S3)

The following sleep states are not available on this system:
    Standby (S0 Low Power Idle)
    Hibernate
        """
        mock_run.return_value.returncode = 0
        res = utils.check_power_states_support()
        self.assertFalse(res["hibernate"])
        self.assertFalse(res["modern_standby"])

    @patch('winreg.OpenKey')
    @patch('winreg.SetValueEx')
    def test_enable_autostart(self, mock_set_val, mock_open_key):
        mock_key = MagicMock()
        mock_open_key.return_value = mock_key
        
        res = utils.enable_autostart()
        self.assertTrue(res)
        mock_set_val.assert_called_once()
        args = mock_set_val.call_args[0]
        self.assertEqual(args[1], "PowerStateAutomation")
        self.assertIn("--resume", args[4])

    @patch('winreg.OpenKey')
    @patch('winreg.DeleteValue')
    def test_disable_autostart(self, mock_delete_val, mock_open_key):
        mock_key = MagicMock()
        mock_open_key.return_value = mock_key
        
        res = utils.disable_autostart()
        self.assertTrue(res)
        mock_delete_val.assert_called_once_with(mock_key, "PowerStateAutomation")

    @patch('builtins.open', new_callable=mock_open, read_data='{"default_state": "sleep", "cycles": 5}')
    @patch('os.path.exists', return_value=True)
    def test_config_load(self, mock_exists, mock_file):
        config = PowerTestConfig("dummy_path.json")
        self.assertEqual(config.cycles, 5)
        self.assertEqual(config.default_state, "sleep")

    @patch('builtins.open', new_callable=mock_open)
    @patch('os.path.exists', return_value=False)
    def test_config_load_default_when_missing(self, mock_exists, mock_file):
        config = PowerTestConfig("dummy_path.json")
        self.assertEqual(config.cycles, 1)
        self.assertEqual(config.default_state, "sleep")

    @patch('builtins.open', new_callable=mock_open)
    def test_report_generator(self, mock_file):
        history = [
            {
                "cycle": 1,
                "state": "sleep",
                "start_time": "2026-08-03 20:20:00",
                "end_time": "2026-08-03 20:20:15",
                "status": "SUCCESS",
                "error": None
            }
        ]
        summary = {
            "state": "sleep",
            "total_cycles": 1,
            "successful_cycles": 1,
            "failed_cycles": 0,
            "total_duration_seconds": 15.0
        }
        
        generator = ReportGenerator(reports_dir="dummy_reports")
        json_path, csv_path = generator.generate_reports(history, summary)
        
        self.assertIn("dummy_reports", json_path)
        self.assertIn("dummy_reports", csv_path)
        self.assertTrue(mock_file.called)

    @patch('utils.check_power_states_support', return_value={"hibernate": True, "modern_standby": True})
    @patch('ctypes.windll.powrprof.SetSuspendState', return_value=1)
    @patch('time.sleep')
    def test_power_manager_sleep_cycle(self, mock_sleep, mock_set_state, mock_support):
        mock_config = MagicMock()
        mock_logger = MagicMock()
        mock_report = MagicMock()
        
        manager = PowerStateManager(mock_config, mock_logger, mock_report, state_file="dummy_state.json")
        manager.save_state = MagicMock()
        manager.cleanup = MagicMock()
        
        manager.start_test(state="sleep", total_cycles=1, wait_before=0, wait_after=0)
        
        mock_set_state.assert_called_once_with(0, 0, 0)
        self.assertEqual(len(manager.history), 1)
        self.assertEqual(manager.history[0]["status"], "SUCCESS")
        mock_report.generate_reports.assert_called_once()

if __name__ == '__main__':
    unittest.main()
