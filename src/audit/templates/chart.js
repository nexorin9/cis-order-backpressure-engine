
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
