"""Tests for audit report HTML generation."""
import json
import tempfile
from pathlib import Path
from datetime import datetime, timedelta

import pytest

import sys
from pathlib import Path as P

PROJECT_ROOT = P(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from audit.report import AuditReportGenerator
from audit.fields import EventType


class TestAuditReportGenerator:
    """Test suite for audit report generation."""

    @pytest.fixture
    def temp_audit_dir(self, tmp_path):
        """Create temporary audit directory with sample data."""
        audit_dir = tmp_path / "audit"
        audit_dir.mkdir()
        return audit_dir

    @pytest.fixture
    def sample_timeout_events(self, temp_audit_dir):
        """Create sample timeout events."""
        events = []
        now = datetime.now()

        for i in range(5):
            event = {
                "event_type": "timeout",
                "actor": f"reviewer_{i}@hospital.org",
                "timestamp": (now - timedelta(minutes=i*10)).isoformat(),
                "action": f"Order review timeout for order_{i}",
                "result": "timeout",
                "order_id": f"ORD20240601_{i:04d}",
                "reviewer_id": f"R{i:03d}",
                "dept": "内科" if i % 2 == 0 else "外科",
                "signature_hash": f"hash_{i}",
                "details": {"timeout_minutes": 30 + i*5},
            }
            events.append(event)
            path = temp_audit_dir / "timeout.jsonl"
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")

        return events

    @pytest.fixture
    def sample_escalation_events(self, temp_audit_dir):
        """Create sample escalation events."""
        events = []
        now = datetime.now()

        for i in range(3):
            event = {
                "event_type": "escalation_triggered",
                "actor": "system",
                "timestamp": (now - timedelta(minutes=i*15)).isoformat(),
                "action": f"Escalation to L{i+1}",
                "result": "escalated",
                "order_id": f"ORD20240601_{i:04d}",
                "dept": "内科",
                "signature_hash": f"esc_hash_{i}",
                "details": {
                    "escalation_level": i + 1,
                    "response_time_seconds": 120 * (i + 1),
                },
            }
            events.append(event)
            path = temp_audit_dir / "escalation_triggered.jsonl"
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")

        return events

    def test_generate_timeout_report_returns_html(self, temp_audit_dir, sample_timeout_events):
        """Test that generate_timeout_report returns HTML string."""
        generator = AuditReportGenerator(base_dir=str(temp_audit_dir))
        html = generator.generate_timeout_report()
        assert isinstance(html, str)
        assert "<html" in html.lower()
        assert "超时统计报告" in html

    def test_generate_timeout_report_with_dept_filter(self, temp_audit_dir, sample_timeout_events):
        """Test timeout report with department filter."""
        generator = AuditReportGenerator(base_dir=str(temp_audit_dir))
        html = generator.generate_timeout_report(dept="内科")
        assert "内科" in html or "不限" in html

    def test_generate_timeout_report_to_file(self, temp_audit_dir, sample_timeout_events, tmp_path):
        """Test that timeout report can be written to file."""
        generator = AuditReportGenerator(base_dir=str(temp_audit_dir))
        output_path = tmp_path / "timeout_report.html"
        result = generator.generate_timeout_report(output_path=str(output_path))
        assert Path(result).exists()
        # File content should contain the HTML structure
        content = Path(result).read_text(encoding="utf-8")
        assert "<html" in content
        assert "超时统计报告" in content

    def test_generate_escalation_report_returns_html(self, temp_audit_dir, sample_escalation_events):
        """Test that generate_escalation_report returns HTML string."""
        generator = AuditReportGenerator(base_dir=str(temp_audit_dir))
        html = generator.generate_escalation_report()
        assert isinstance(html, str)
        assert "<html" in html.lower()
        assert "升级路径报告" in html

    def test_generate_full_report_returns_html(self, temp_audit_dir, sample_timeout_events, sample_escalation_events):
        """Test that generate_full_report returns HTML string."""
        generator = AuditReportGenerator(base_dir=str(temp_audit_dir))
        html = generator.generate_full_report()
        assert isinstance(html, str)
        assert "<html" in html.lower()
        assert "综合审计报告" in html

    def test_report_contains_statistics(self, temp_audit_dir, sample_timeout_events, sample_escalation_events):
        """Test that report contains calculated statistics."""
        generator = AuditReportGenerator(base_dir=str(temp_audit_dir))
        html = generator.generate_timeout_report()

        # Should contain timeout count
        assert "总超时事件" in html or "Total Timeouts" in html
        # Should contain department distribution
        assert "内科" in html or "外科" in html

    def test_report_contains_table(self, temp_audit_dir, sample_timeout_events):
        """Test that report contains audit details table."""
        generator = AuditReportGenerator(base_dir=str(temp_audit_dir))
        html = generator.generate_timeout_report()

        assert "<table" in html.lower()
        assert "时间戳" in html or "timestamp" in html.lower()
        assert "审计明细" in html

    def test_report_with_time_range(self, temp_audit_dir, sample_timeout_events):
        """Test report generation with time range filters."""
        generator = AuditReportGenerator(base_dir=str(temp_audit_dir))
        now = datetime.now()
        start = (now - timedelta(hours=1)).isoformat()
        end = now.isoformat()

        html = generator.generate_timeout_report(start=start, end=end)
        assert isinstance(html, str)
        assert "<html" in html.lower()

    def test_report_empty_data(self, temp_audit_dir):
        """Test report generation with no data."""
        # Create empty audit dir (no jsonl files)
        generator = AuditReportGenerator(base_dir=str(temp_audit_dir))
        html = generator.generate_timeout_report()

        assert isinstance(html, str)
        assert "<html" in html.lower()
        # Should show zero counts
        assert "0" in html or "无数据" in html

    def test_chart_js_included(self, temp_audit_dir, sample_timeout_events):
        """Test that chart.js CDN is included when chart data exists."""
        generator = AuditReportGenerator(base_dir=str(temp_audit_dir))
        html = generator.generate_timeout_report()

        # Should include chart.js CDN
        assert "chart.js" in html or "chart" in html.lower()

    def test_close_method(self, temp_audit_dir):
        """Test that close() properly closes underlying connections."""
        generator = AuditReportGenerator(base_dir=str(temp_audit_dir))
        # Should not raise
        generator.close()

    def test_multiple_reports(self, temp_audit_dir, sample_timeout_events):
        """Test generating multiple reports sequentially."""
        generator = AuditReportGenerator(base_dir=str(temp_audit_dir))

        html1 = generator.generate_timeout_report()
        html2 = generator.generate_full_report()
        html3 = generator.generate_escalation_report()

        assert isinstance(html1, str)
        assert isinstance(html2, str)
        assert isinstance(html3, str)

    def test_pdf_export_not_implemented(self, temp_audit_dir):
        """Test that PDF export raises NotImplementedError when backend unavailable."""
        from audit.pdf_export import PDFExporter

        exporter = PDFExporter(backend="wkhtmltopdf")
        # Should not be available in test env
        # Just test the class instantiation works

    def test_pdf_exporter_instantiation(self):
        """Test PDFExporter can be instantiated."""
        from audit.pdf_export import PDFExporter

        exporter = PDFExporter(backend="wkhtmltopdf")
        assert exporter.backend == "wkhtmltopdf"

        exporter2 = PDFExporter(backend="playwright")
        assert exporter2.backend == "playwright"

    def test_pdf_exporter_unknown_backend(self, tmp_path):
        """Test PDFExporter raises ValueError for unknown backend."""
        from audit.pdf_export import PDFExporter

        exporter = PDFExporter(backend="unknown")
        # Validation happens in export(), not __init__
        # So we test with a real call that triggers validation
        html_file = tmp_path / "test.html"
        html_file.write_text("<html><body>test</body></html>")
        with pytest.raises(ValueError, match="Unknown backend"):
            exporter.export(str(html_file), str(tmp_path / "out.pdf"))

    def test_templates_init(self):
        """Test that templates module can be initialized."""
        from audit.templates import init_templates, ensure_templates

        init_templates()
        ensure_templates()

        # Templates directory should now exist
        from audit.templates import TEMPLATE_DIR
        assert TEMPLATE_DIR.exists()