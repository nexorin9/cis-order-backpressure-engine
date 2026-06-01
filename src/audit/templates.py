"""Audit report Jinja2 templates for HTML generation."""
from pathlib import Path
from typing import Optional

# Template directory relative to this file
TEMPLATE_DIR = Path(__file__).parent / "templates"
TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)

# Default template content (written when templates directory is empty)
DEFAULT_AUDIT_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }}</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
               background: #f5f7fa; color: #333; line-height: 1.6; }
        .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
        .header { background: linear-gradient(135deg, #1a73e8 0%, #0d47a1 100%);
                   color: white; padding: 30px; border-radius: 8px; margin-bottom: 20px; }
        .header h1 { font-size: 24px; margin-bottom: 10px; }
        .header .meta { font-size: 14px; opacity: 0.9; }
        .filters { background: white; padding: 15px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
        .filters span { display: inline-block; margin-right: 20px; font-size: 14px; }
        .section { background: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
        .section h3 { color: #1a73e8; margin-bottom: 15px; font-size: 16px; border-bottom: 2px solid #e8eaed; padding-bottom: 10px; }
        .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-bottom: 20px; }
        .stat-card { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px; text-align: center; }
        .stat-card:nth-child(2) { background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); }
        .stat-card:nth-child(3) { background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%); }
        .stat-card:nth-child(4) { background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%); }
        .stat-label { font-size: 12px; opacity: 0.9; margin-bottom: 5px; }
        .stat-value { font-size: 28px; font-weight: bold; }
        .chart-container { max-width: 600px; margin: 20px auto; }
        .table-container { overflow-x: auto; }
        table { width: 100%; border-collapse: collapse; font-size: 14px; }
        th { background: #1a73e8; color: white; padding: 12px 8px; text-align: left; }
        td { padding: 10px 8px; border-bottom: 1px solid #e8eaed; }
        tr:hover { background: #f8f9fa; }
        .footer { text-align: center; padding: 20px; color: #666; font-size: 12px; }
    </style>
    {% block extra_head %}{% endblock %}
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{{ title }}</h1>
            <div class="meta">生成时间 / Generated: {{ generated_at }}</div>
        </div>

        <div class="filters">
            <span><strong>筛选条件 / Filters:</strong></span>
            <span>开始时间: {{ start_filter or "不限" }}</span>
            <span>结束时间: {{ end_filter or "不限" }}</span>
            <span>科室: {{ dept_filter or "全部" }}</span>
        </div>

        {% for section in sections %}
        <div class="section">
            <h3>{{ section.title }}</h3>
            <div class="stats-grid">
                {% for stat_name, stat_value in section.stats %}
                <div class="stat-card">
                    <div class="stat-label">{{ stat_name }}</div>
                    <div class="stat-value">{{ stat_value }}</div>
                </div>
                {% endfor %}
            </div>
            {% if section.chart_data %}
            <div class="chart-container">
                <canvas id="chart_{{ loop.index }}"></canvas>
            </div>
            {% endif %}
        </div>
        {% endfor %}

        <div class="section">
            <h3>审计明细 / Audit Details (前{{ table_data|length }}条)</h3>
            <div class="table-container">
                {% if table_data %}
                <table>
                    <thead>
                        <tr>
                            <th>时间戳</th>
                            <th>事件类型</th>
                            <th>操作者</th>
                            <th>动作</th>
                            <th>结果</th>
                            <th>科室</th>
                            <th>订单ID</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for row in table_data %}
                        <tr>
                            <td>{{ row.timestamp }}</td>
                            <td>{{ row.event_type }}</td>
                            <td>{{ row.actor }}</td>
                            <td>{{ row.action }}</td>
                            <td>{{ row.result }}</td>
                            <td>{{ row.dept }}</td>
                            <td>{{ row.order_id }}</td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
                {% else %}
                <p>无数据 / No data</p>
                {% endif %}
            </div>
        </div>

        <div class="footer">
            本报告由 CIS 医嘱反压引擎自动生成 / Auto-generated by CIS Order Backpressure Engine<br>
            仅供内部审计使用 / For internal audit only
        </div>
    </div>

    {% block extra_js %}{% endblock %}
</body>
</html>"""

DEFAULT_CHART_JS = """
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<script>
document.querySelectorAll('.chart-container canvas').forEach((ctx, i) => {
    const section = document.querySelectorAll('.section')[i + 1];
    const chartData = section ? section.dataset.chartData : null;
    if (ctx && chartData) {
        try {
            const config = JSON.parse(chartData);
            new Chart(ctx, config);
        } catch (e) {
            console.warn('Chart config parse error:', e);
        }
    }
});
</script>
"""


def init_templates() -> None:
    """Initialize template files if they don't exist."""
    audit_template_path = TEMPLATE_DIR / "audit_report.html"
    if not audit_template_path.exists():
        audit_template_path.write_text(DEFAULT_AUDIT_TEMPLATE, encoding="utf-8")

    chart_js_path = TEMPLATE_DIR / "chart.js"
    if not chart_js_path.exists():
        chart_js_path.write_text(DEFAULT_CHART_JS, encoding="utf-8")


def get_template(name: str) -> Optional[str]:
    """Get template content by name."""
    path = TEMPLATE_DIR / name
    if path.exists():
        return path.read_text(encoding="utf-8")
    return None


def ensure_templates() -> None:
    """Ensure all required templates exist."""
    init_templates()