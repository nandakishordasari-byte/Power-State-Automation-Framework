import os
import csv
import json
import datetime
from typing import List, Dict, Any

class ReportGenerator:
    """
    Generates structured test reports in CSV and JSON formats detailing the 
    power state transition cycles.
    """
    def __init__(self, reports_dir: str = "reports"):
        self.reports_dir = reports_dir
        if not os.path.exists(self.reports_dir):
            os.makedirs(self.reports_dir, exist_ok=True)

    def generate_reports(self, history: List[Dict[str, Any]], summary: Dict[str, Any]) -> tuple:
        """
        Generates both JSON and CSV reports inside the reports directory.
        Returns a tuple of absolute file paths: (json_report_path, csv_report_path)
        """
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        json_filename = f"power_report_{timestamp}.json"
        csv_filename = f"power_report_{timestamp}.csv"
        
        json_path = os.path.abspath(os.path.join(self.reports_dir, json_filename))
        csv_path = os.path.abspath(os.path.join(self.reports_dir, csv_filename))
        
        # Format the cycle logs with computed durations
        detailed_history = []
        for entry in history:
            try:
                start = datetime.datetime.strptime(entry["start_time"], "%Y-%m-%d %H:%M:%S")
                end = datetime.datetime.strptime(entry["end_time"], "%Y-%m-%d %H:%M:%S")
                duration = (end - start).total_seconds()
            except Exception:
                duration = 0.0
                
            detailed_history.append({
                "cycle": entry["cycle"],
                "state": entry["state"],
                "start_time": entry["start_time"],
                "end_time": entry["end_time"],
                "duration_seconds": duration,
                "status": entry["status"],
                "error": entry["error"] or ""
            })
            
        report_data = {
            "summary": {
                "state": summary.get("state", "unknown"),
                "total_cycles": summary.get("total_cycles", 0),
                "successful_cycles": summary.get("successful_cycles", 0),
                "failed_cycles": summary.get("failed_cycles", 0),
                "total_duration_seconds": summary.get("total_duration_seconds", 0.0),
                "report_generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            },
            "cycles": detailed_history
        }
        
        # 1. JSON Report
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(report_data, f, indent=4)
        except Exception as e:
            # Let fallback handling or calling routine handle exceptions, but print for user console
            print(f"Error: Failed to write JSON report to {json_path}: {e}")
            
        # 2. CSV Report
        try:
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                
                # Write Metadata/Summary Section
                writer.writerow(["=== POWER STATE TEST SUMMARY ==="])
                writer.writerow(["Power State Tested", report_data["summary"]["state"].upper()])
                writer.writerow(["Total Cycles", report_data["summary"]["total_cycles"]])
                writer.writerow(["Successful Cycles", report_data["summary"]["successful_cycles"]])
                writer.writerow(["Failed Cycles", report_data["summary"]["failed_cycles"]])
                writer.writerow(["Total Duration (seconds)", f"{report_data['summary']['total_duration_seconds']:.2f}"])
                writer.writerow(["Report Generated At", report_data["summary"]["report_generated_at"]])
                writer.writerow([])  # Empty spacer line
                
                # Write Detailed Results Table
                writer.writerow(["=== DETAILED CYCLE LOGS ==="])
                writer.writerow(["Cycle", "State", "Start Time", "End Time", "Duration (s)", "Status", "Error Message"])
                for cycle in report_data["cycles"]:
                    writer.writerow([
                        cycle["cycle"],
                        cycle["state"].upper(),
                        cycle["start_time"],
                        cycle["end_time"],
                        f"{cycle['duration_seconds']:.2f}",
                        cycle["status"],
                        cycle["error"]
                    ])
        except Exception as e:
            print(f"Error: Failed to write CSV report to {csv_path}: {e}")
            
        return json_path, csv_path
