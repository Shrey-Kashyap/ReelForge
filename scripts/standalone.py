"""Create a file:// demo from a production build. Contains public samples only."""

from pathlib import Path
import re, base64, mimetypes, sys

d = Path("apps/web/dist")
html = (d / "index.html").read_text()
js = next((d / "assets").glob("*.js")).read_text()
css = next((d / "assets").glob("*.css")).read_text()
html = re.sub(r"<script .*?</script>", "", html)
html = re.sub(
    r'<link rel="stylesheet"[^>]+>', lambda m: "<style>" + css + "</style>", html
)
for path in d.iterdir():
    if path.suffix in {".svg", ".jpg", ".mp4", ".wav"}:
        url = (
            "data:"
            + mimetypes.guess_type(path)[0]
            + ";base64,"
            + base64.b64encode(path.read_bytes()).decode()
        )
        js = js.replace("/" + path.name, url)
        html = html.replace("/" + path.name, url)
html = html.replace(
    "</body>",
    '<script type="module">'
    + js.replace("</script", "<\\/script")
    + "</script></body>",
)
Path(sys.argv[1]).write_text(html)
