"""Make .xlsx files byte-for-byte reproducible.

openpyxl stamps every save with the current time (in the zip entries and in the
workbook's "modified" property), so the same data would give a different file
on every run. Fixing those timestamps keeps the committed files stable in git.
"""

from __future__ import annotations

import re
import zipfile
from datetime import datetime
from pathlib import Path


def make_reproducible(path: Path, when: datetime) -> None:
    stamp = when.strftime("%Y-%m-%dT%H:%M:%SZ")
    with zipfile.ZipFile(path) as src:
        entries = [(info.filename, src.read(info)) for info in src.infolist()]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as dst:
        for name, data in entries:
            if name == "docProps/core.xml":
                text = data.decode("utf-8")
                text = re.sub(r"(<dcterms:(?:created|modified)[^>]*>)[^<]*(<)", rf"\g<1>{stamp}\g<2>", text)
                data = text.encode("utf-8")
            info = zipfile.ZipInfo(name, date_time=when.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            dst.writestr(info, data)
