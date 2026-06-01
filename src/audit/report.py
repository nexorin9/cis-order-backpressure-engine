"""Audit report HTML generator for flight inspection and grade review."""
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from .query import AuditQuery
from .export import AuditExporter


class AuditReportGenerator:
    """Generate HTML audit reports for flight inspection and grade review."""

    def __init__(self, base_dir: str = "data/audit", template_dir: Optional[str] = None):
        self.query = AuditQuery(base_dir=base_dir)
        self.exporter = AuditExporter(base_dir=base_dir)
        if template_dir:
            self.template_dir = Path(template_dir)
        else:
            self.template_dir = Path(__file__).parent / "templates"
        self.template_dir.mkdir(parents=True, exist_ok=True)

    def generate_timeout_report(
        self,
        start: Optional[str] = None,
        end: Optional[str] = None,
        dept: Optional[str] = None,
        output_path: Optional[str] = None,
    ) -> str:
        """Generate timeout statistics report HTML."""
        # Query timeout events
        timeout_events = self.query.query_combined(
            event_type="timeout",
            start=start,
            end=end,
        )

        # Query grace confirmed events
        grace_events = self.query.query_combined(
            event_type="grace_confirmed",
            start=start,
            end=end,
        )

        # Query escalation triggered events
        escalation_events = self.query.query_combined(
            event_type="escalation_triggered",
            start=start,
            end=end,
        )

        # Filter by dept if specified
        if dept:
            timeout_events = [e for e in timeout_events if e.get("dept") == dept]
            grace_events = [e for e in grace_events if e.get("dept") == dept]
            escalation_events = [e for e in escalation_events if e.get("dept") == dept]

        # Calculate statistics
        total_timeouts = len(timeout_events)
        total_grace_confirmed = len(grace_events)
        total_escalations = len(escalation_events)

        # Department breakdown for timeouts
        dept_stats = {}
        for event in timeout_events:
            d = event.get("dept", "unknown")
            dept_stats[d] = dept_stats.get(d, 0) + 1

        # Build HTML
        html = self._build_report_html(
            title="超时统计报告 - Timeout Statistics Report",
            generated_at=datetime.now().isoformat(),
            start_filter=start,
            end_filter=end,
            dept_filter=dept,
            sections=[
                {
                    "title": "超时事件统计 - Timeout Event Statistics",
                    "stats": [
                        ("总超时事件 / Total Timeouts", total_timeouts),
                        ("豁免确认 / Grace Confirmed", total_grace_confirmed),
                        ("升级触发次数 / Escalations Triggered", total_escalations),
                    ],
                    "chart_data": {
                        "labels": list(dept_stats.keys()),
                        "values": list(dept_stats.values()),
                        "chart_title": "科室超时分布 / Dept Timeout Distribution",
                    },
                },
                {
                    "title": "升级路径统计 - Escalation Route Statistics",
                    "stats": self._calculate_escalation_stats(escalation_events),
                    "chart_data": None,
                },
                {
                    "title": "策略分布 - Strategy Distribution",
                    "stats": self._get_strategy_distribution(start, end, dept),
                    "chart_data": None,
                },
            ],
            table_data=timeout_events[:50] if timeout_events else [],
        )

        if output_path:
            output = Path(output_path)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(html, encoding="utf-8")
            return str(output)

        return html

    def generate_escalation_report(
        self,
        start: Optional[str] = None,
        end: Optional[str] = None,
        level: Optional[int] = None,
        output_path: Optional[str] = None,
    ) -> str:
        """Generate escalation path report HTML."""
        escalation_events = self.query.query_combined(
            event_type="escalation_triggered",
            start=start,
            end=end,
        )

        if level is not None:
            escalation_events = [
                e for e in escalation_events
                if e.get("details", {}).get("escalation_level") == level
            ]

        # Calculate stats per level
        level_stats = {1: 0, 2: 0, 3: 0}
        for event in escalation_events:
            lvl = event.get("details", {}).get("escalation_level", 1)
            if lvl in level_stats:
                level_stats[lvl] += 1

        # Response time analysis
        response_times = []
        for event in escalation_events:
            details = event.get("details", {})
            if "response_time_seconds" in details:
                response_times.append(details["response_time_seconds"])

        avg_response = sum(response_times) / len(response_times) if response_times else 0

        html = self._build_report_html(
            title="升级路径报告 - Escalation Path Report",
            generated_at=datetime.now().isoformat(),
            start_filter=start,
            end_filter=end,
            dept_filter=None,
            sections=[
                {
                    "title": "升级统计 - Escalation Statistics",
                    "stats": [
                        ("L1 升级次数 / L1 Escalations", level_stats.get(1, 0)),
                        ("L2 升级次数 / L2 Escalations", level_stats.get(2, 0)),
                        ("L3 升级次数 / L3 Escalations", level_stats.get(3, 0)),
                        ("平均响应时间(秒) / Avg Response Time(s)", f"{avg_response:.1f}"),
                    ],
                    "chart_data": {
                        "labels": ["L1", "L2", "L3"],
                        "values": [level_stats.get(1, 0), level_stats.get(2, 0), level_stats.get(3, 0)],
                        "chart_title": "升级级别分布 / Escalation Level Distribution",
                    },
                },
            ],
            table_data=escalation_events[:50] if escalation_events else [],
        )

        if output_path:
            output = Path(output_path)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(html, encoding="utf-8")
            return str(output)

        return html

    def generate_full_report(
        self,
        start: Optional[str] = None,
        end: Optional[str] = None,
        dept: Optional[str] = None,
        output_path: Optional[str] = None,
    ) -> str:
        """Generate comprehensive audit report combining all statistics."""
        # Gather all event types
        all_events = self.query.query_combined(start=start, end=end)

        # Filter by dept if needed
        if dept:
            all_events = [e for e in all_events if e.get("dept") == dept]

        # Event type breakdown
        event_type_counts = {}
        for event in all_events:
            et = event.get("event_type", "unknown")
            event_type_counts[et] = event_type_counts.get(et, 0) + 1

        # Strategy execution stats
        strategy_stats = self._get_strategy_distribution(start, end, dept)

        # Timeout trend (last 7 days or filtered range)
        timeout_events = [e for e in all_events if e.get("event_type") == "timeout"]

        html = self._build_report_html(
            title="综合审计报告 - Comprehensive Audit Report",
            generated_at=datetime.now().isoformat(),
            start_filter=start,
            end_filter=end,
            dept_filter=dept,
            sections=[
                {
                    "title": "事件概览 - Event Overview",
                    "stats": [
                        ("总事件数 / Total Events", len(all_events)),
                        ("超时事件 / Timeout Events", len(timeout_events)),
                        ("事件类型数 / Event Types", len(event_type_counts)),
                    ],
                    "chart_data": {
                        "labels": list(event_type_counts.keys()),
                        "values": list(event_type_counts.values()),
                        "chart_title": "事件类型分布 / Event Type Distribution",
                    },
                },
                {
                    "title": "策略执行分布 - Strategy Execution Distribution",
                    "stats": strategy_stats,
                    "chart_data": None,
                },
            ],
            table_data=all_events[:100] if all_events else [],
        )

        if output_path:
            output = Path(output_path)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(html, encoding="utf-8")
            return str(output)

        return html

    def _calculate_escalation_stats(self, escalation_events: list[dict]) -> list[tuple]:
        """Calculate escalation statistics."""
        level_counts = {1: 0, 2: 0, 3: 0}
        response_times = []

        for event in escalation_events:
            details = event.get("details", {})
            lvl = details.get("escalation_level", 1)
            if lvl in level_counts:
                level_counts[lvl] += 1
            if "response_time_seconds" in details:
                response_times.append(details["response_time_seconds"])

        avg_response = sum(response_times) / len(response_times) if response_times else 0

        return [
            ("L1 药师 → 医疗组长", level_counts.get(1, 0)),
            ("L2 医疗组长 → 医务处", level_counts.get(2, 0)),
            ("L3 医务处值班岗", level_counts.get(3, 0)),
            ("平均响应时间(秒)", f"{avg_response:.1f}"),
        ]

    def _get_strategy_distribution(
        self,
        start: Optional[str] = None,
        end: Optional[str] = None,
        dept: Optional[str] = None,
    ) -> list[tuple]:
        """Get strategy execution distribution."""
        events = self.query.query_combined(start=start, end=end)

        strategy_map = {
            "strategy_allow": "放行 / Allow",
            "strategy_suspend": "挂起 / Suspend",
            "strategy_block": "阻断 / Block",
        }

        counts = {k: 0 for k in strategy_map}
        for event in events:
            et = event.get("event_type", "")
            if et in counts:
                if dept is None or event.get("dept") == dept:
                    counts[et] += 1

        return [(strategy_map[k], v) for k, v in counts.items()]

    def _build_report_html(
        self,
        title: str,
        generated_at: str,
        start_filter: Optional[str],
        end_filter: Optional[str],
        dept_filter: Optional[str],
        sections: list[dict],
        table_data: list[dict],
    ) -> str:
        """Build HTML report from template and data."""
        # Try to load Jinja2 template, fall back to inline HTML
        template_path = self.template_dir / "audit_report.html"
        if template_path.exists():
            try:
                from jinja2 import Template
                template_content = template_path.read_text(encoding="utf-8")
                t = Template(template_content)
                return t.render(
                    title=title,
                    generated_at=generated_at,
                    start_filter=start_filter,
                    end_filter=end_filter,
                    dept_filter=dept_filter,
                    sections=sections,
                    table_data=table_data,
                )
            except ImportError:
                pass  # Fall through to inline template

        # Inline HTML template
        chart_js = self._generate_chart_js(sections)
        table_html = self._generate_table_html(table_data)

        stats_html = ""
        for section in sections:
            stats_html += f"<h3>{section['title']}</h3><div class='stats-grid'>"
            for stat_name, stat_value in section["stats"]:
                stats_html += f"""
                <div class='stat-card'>
                    <div class='stat-label'>{stat_name}</div>
                    <div class='stat-value'>{stat_value}</div>
                </div>
                """
            stats_html += "</div>"

            if section.get("chart_data"):
                cd = section["chart_data"]
                chart_id = f"chart_{section['title'][:10].replace(' ', '_')}"
                stats_html += f"""
                <div class='chart-container'>
                    <canvas id='{chart_id}'></canvas>
                </div>
                """

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
               background: #f5f7fa; color: #333; line-height: 1.6; }}
        .container {{ max-width: 1200px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #1a73e8 0%, #0d47a1 100%);
                   color: white; padding: 30px; border-radius: 8px; margin-bottom: 20px; }}
        .header h1 {{ font-size: 24px; margin-bottom: 10px; }}
        .header .meta {{ font-size: 14px; opacity: 0.9; }}
        .filters {{ background: white; padding: 15px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
        .filters span {{ display: inline-block; margin-right: 20px; font-size: 14px; }}
        .section {{ background: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
        .section h3 {{ color: #1a73e8; margin-bottom: 15px; font-size: 16px; border-bottom: 2px solid #e8eaed; padding-bottom: 10px; }}
        .stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-bottom: 20px; }}
        .stat-card {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px; text-align: center; }}
        .stat-card:nth-child(2) {{ background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); }}
        .stat-card:nth-child(3) {{ background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%); }}
        .stat-card:nth-child(4) {{ background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%); }}
        .stat-label {{ font-size: 12px; opacity: 0.9; margin-bottom: 5px; }}
        .stat-value {{ font-size: 28px; font-weight: bold; }}
        .chart-container {{ max-width: 600px; margin: 20px auto; }}
        .table-container {{ overflow-x: auto; }}
        table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
        th {{ background: #1a73e8; color: white; padding: 12px 8px; text-align: left; }}
        td {{ padding: 10px 8px; border-bottom: 1px solid #e8eaed; }}
        tr:hover {{ background: #f8f9fa; }}
        .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{title}</h1>
            <div class="meta">生成时间 / Generated: {generated_at}</div>
        </div>

        <div class="filters">
            <span><strong>筛选条件 / Filters:</strong></span>
            <span>开始时间: {start_filter or "不限"}</span>
            <span>结束时间: {end_filter or "不限"}</span>
            <span>科室: {dept_filter or "全部"}</span>
        </div>

        {"".join(f'<div class="section">{s}</div>' for s in [stats_html])}

        <div class="section">
            <h3>审计明细 / Audit Details (前50条 / Top 50)</h3>
            <div class="table-container">{table_html}</div>
        </div>

        <div class="footer">
            本报告由 CIS 医嘱反压引擎自动生成 / Auto-generated by CIS Order Backpressure Engine<br>
            仅供内部审计使用 / For internal audit only
        </div>
    </div>
    {chart_js}
</body>
</html>"""
        return html

    def _generate_chart_js(self, sections: list[dict]) -> str:
        """Generate JavaScript for charts."""
        # Basic chart.js integration if available
        charts_html = ""
        for i, section in enumerate(sections):
            if section.get("chart_data"):
                cd = section["chart_data"]
                chart_id = f"chart_{i}"
                charts_html += f"""
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<script>
(function() {{
    const ctx = document.getElementById('{chart_id}');
    if (ctx) {{
        new Chart(ctx, {{
            type: 'bar',
            data: {{
                labels: {json.dumps(cd.get('labels', []))},
                datasets: [{{
                    label: '{cd.get('chart_title', '')}',
                    data: {json.dumps(cd.get('values', []))},
                    backgroundColor: ['#1a73e8', '#f093fb', '#4facfe', '#43e97b', '#667eea', '#764ba2'],
                    borderRadius: 4,
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: true,
                plugins: {{ legend: {{ display: false }} }}
            }}
        }});
    }}
}})();
</script>"""
        return charts_html

    def _generate_table_html(self, table_data: list[dict]) -> str:
        """Generate HTML table from data."""
        if not table_data:
            return "<p>无数据 / No data</p>"

        headers = ["时间戳", "事件类型", "操作者", "动作", "结果", "科室", "订单ID"]
        html = "<table><thead><tr>"
        for h in headers:
            html += f"<th>{h}</th>"
        html += "</tr></thead><tbody>"

        for row in table_data:
            html += "<tr>"
            html += f"<td>{row.get('timestamp', '')}</td>"
            html += f"<td>{row.get('event_type', '')}</td>"
            html += f"<td>{row.get('actor', '')}</td>"
            html += f"<td>{row.get('action', '')}</td>"
            html += f"<td>{row.get('result', '')}</td>"
            html += f"<td>{row.get('dept', '')}</td>"
            html += f"<td>{row.get('order_id', '')}</td>"
            html += "</tr>"

        html += "</tbody></table>"
        return html

    def close(self) -> None:
        """Close underlying connections."""
        self.query.close()
        self.exporter.close()