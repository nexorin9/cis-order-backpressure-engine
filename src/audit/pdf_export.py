"""PDF export stub for audit reports using wkhtmltopdf or playwright."""
from pathlib import Path
from typing import Optional
import subprocess


class PDFExporter:
    """PDF export for HTML audit reports.

    Supports two backends:
    - wkhtmltopdf (default, requires external installation)
    - playwright (optional, requires pip install playwright && playwright install)

    Both are optional dependencies; if neither is available,
    export will raise NotImplementedError with instructions.
    """

    def __init__(self, backend: str = "wkhtmltopdf"):
        self.backend = backend.lower()

    def export(
        self,
        html_path: str,
        output_path: str,
        options: Optional[dict] = None,
    ) -> str:
        """Export HTML to PDF.

        Args:
            html_path: Path to source HTML file
            output_path: Path to output PDF file
            options: Backend-specific options (page_size, orientation, etc.)

        Returns:
            Path to generated PDF file

        Raises:
            NotImplementedError: If backend not available
            RuntimeError: If PDF generation fails
        """
        html_file = Path(html_path)
        if not html_file.exists():
            raise FileNotFoundError(f"HTML file not found: {html_path}")

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        if self.backend == "wkhtmltopdf":
            return self._export_wkhtmltopdf(html_file, output_file, options or {})
        elif self.backend == "playwright":
            return self._export_playwright(html_file, output_file, options or {})
        else:
            raise ValueError(f"Unknown backend: {self.backend}")

    def _export_wkhtmltopdf(
        self,
        html_path: Path,
        output_path: Path,
        options: dict,
    ) -> str:
        """Export using wkhtmltopdf."""
        cmd = ["wkhtmltopdf"]

        # Default options
        page_size = options.get("page_size", "A4")
        orientation = options.get("orientation", "portrait")
        cmd.extend(["--page-size", page_size])
        cmd.extend(["--orientation", orientation])

        # Allow custom header/footer
        if options.get("disable_smart_shrinking"):
            cmd.append("--disable-smart-shrinking")

        # Output path
        cmd.append(str(html_path))
        cmd.append(str(output_path))

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=options.get("timeout", 60),
            )
            if result.returncode != 0:
                raise RuntimeError(
                    f"wkhtmltopdf failed: {result.stderr}"
                )
            return str(output_path)
        except FileNotFoundError:
            raise NotImplementedError(
                "wkhtmltopdf not found. Please install from https://wkhtmltopdf.org/downloads.html "
                "or use '--backend playwright' for alternative export."
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError("PDF export timed out after 60 seconds")

    def _export_playwright(
        self,
        html_path: Path,
        output_path: Path,
        options: dict,
    ) -> str:
        """Export using playwright."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise NotImplementedError(
                "playwright not installed. Run: pip install playwright && playwright install chromium"
            )

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                page = browser.new_page()
                page.goto(f"file:///{html_path.as_posix()}")
                page.pdf(
                    path=str(output_path),
                    format=options.get("page_size", "A4"),
                    landscape=options.get("orientation", "portrait") == "landscape",
                )
                browser.close()
            return str(output_path)
        except Exception as e:
            raise RuntimeError(f"playwright PDF export failed: {e}")

    def is_available(self) -> bool:
        """Check if PDF export is available."""
        if self.backend == "wkhtmltopdf":
            try:
                subprocess.run(
                    ["wkhtmltopdf", "--version"],
                    capture_output=True,
                    timeout=5,
                )
                return True
            except (FileNotFoundError, subprocess.TimeoutExpired):
                return False
        elif self.backend == "playwright":
            try:
                from playwright.sync_api import sync_playwright
                return True
            except ImportError:
                return False
        return False


def export_html_to_pdf(
    html_path: str,
    output_path: str,
    backend: str = "wkhtmltopdf",
    options: Optional[dict] = None,
) -> str:
    """Convenience function to export HTML to PDF.

    Args:
        html_path: Path to source HTML file
        output_path: Path to output PDF file
        backend: Export backend ("wkhtmltopdf" or "playwright")
        options: Backend-specific options

    Returns:
        Path to generated PDF file
    """
    exporter = PDFExporter(backend=backend)
    return exporter.export(html_path, output_path, options)