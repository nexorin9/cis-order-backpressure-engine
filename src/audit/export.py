"""Audit log export to CSV/JSON for evidence purposes."""
import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from .query import AuditQuery


class AuditExporter:
    """Export audit logs to CSV/JSON formats."""

    def __init__(self, base_dir: str = "data/audit"):
        self.query = AuditQuery(base_dir=base_dir)

    def export_to_json(self, output_path: str,
                       order_id: Optional[str] = None,
                       actor: Optional[str] = None,
                       start: Optional[str] = None,
                       end: Optional[str] = None,
                       event_type: Optional[str] = None,
                       status: Optional[str] = None) -> int:
        """Export filtered audit logs to JSON file.

        Returns the number of records exported.
        """
        records = self.query.query_combined(
            order_id=order_id,
            actor=actor,
            start=start,
            end=end,
            event_type=event_type,
            status=status
        )

        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)

        with open(output, "w", encoding="utf-8") as f:
            json.dump({
                "export_time": datetime.now().isoformat(),
                "record_count": len(records),
                "filters": {
                    "order_id": order_id,
                    "actor": actor,
                    "start": start,
                    "end": end,
                    "event_type": event_type,
                    "status": status,
                },
                "records": records
            }, f, ensure_ascii=False, indent=2)

        return len(records)

    def export_to_csv(self, output_path: str,
                      order_id: Optional[str] = None,
                      actor: Optional[str] = None,
                      start: Optional[str] = None,
                      end: Optional[str] = None,
                      event_type: Optional[str] = None,
                      status: Optional[str] = None) -> int:
        """Export filtered audit logs to CSV file.

        Returns the number of records exported.
        """
        records = self.query.query_combined(
            order_id=order_id,
            actor=actor,
            start=start,
            end=end,
            event_type=event_type,
            status=status
        )

        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)

        if not records:
            with open(output, "w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "event_type", "actor", "timestamp", "action", "result",
                    "signature_hash", "order_id", "reviewer_id", "dept", "details"
                ])
            return 0

        with open(output, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "event_type", "actor", "timestamp", "action", "result",
                "signature_hash", "order_id", "reviewer_id", "dept", "details"
            ])
            for record in records:
                writer.writerow([
                    record.get("event_type", ""),
                    record.get("actor", ""),
                    record.get("timestamp", ""),
                    record.get("action", ""),
                    record.get("result", ""),
                    record.get("signature_hash", ""),
                    record.get("order_id", ""),
                    record.get("reviewer_id", ""),
                    record.get("dept", ""),
                    json.dumps(record.get("details")) if record.get("details") else ""
                ])

        return len(records)

    def export_order_audit_chain(self, order_id: str, output_dir: str) -> dict:
        """Export complete audit chain for a specific order.

        Returns dict with paths to JSON and CSV exports.
        """
        from datetime import datetime as dt

        timestamp = dt.now().strftime("%Y%m%d_%H%M%S")
        safe_order_id = order_id.replace("/", "_").replace("\\", "_")

        json_path = f"{output_dir}/audit_{safe_order_id}_{timestamp}.json"
        csv_path = f"{output_dir}/audit_{safe_order_id}_{timestamp}.csv"

        json_count = self.export_to_json(json_path, order_id=order_id)
        csv_count = self.export_to_csv(csv_path, order_id=order_id)

        return {
            "order_id": order_id,
            "json_path": json_path,
            "csv_path": csv_path,
            "json_record_count": json_count,
            "csv_record_count": csv_count
        }

    def close(self) -> None:
        """Close underlying query connection."""
        self.query.close()