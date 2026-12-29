"""Parse DistroKid earnings CSV/TSV exports and summarise private stats.

Accepts the current quoted CSV and the older tab-separated bank export.
Rows are fingerprinted so a re-import of the same statement does not duplicate.
"""
import csv
import hashlib
import io
import pathlib
import zipfile
from collections import defaultdict
from decimal import Decimal, InvalidOperation

COLUMN_ALIASES = {
    "date_inserted": ("date inserted", "inserted"),
    "reporting_date": ("reporting date", "report date"),
    "sale_month": ("sale month", "sales month", "month"),
    "store": ("store", "platform", "dsp"),
    "artist": ("artist", "artist name"),
    "title": ("title", "song title", "track"),
    "isrc": ("isrc",),
    "upc": ("upc",),
    "quantity": ("quantity", "qty", "streams", "units"),
    "team_percentage": ("team percentage", "team %"),
    "source_type": ("source type", "song/album", "type"),
    "country": ("country of sale", "country", "country code"),
    "songwriter_withheld": (
        "songwriter royalties withheld (usd)", "songwriter royalties withheld",
        "withheld"),
    "earnings_usd": ("earnings (usd)", "earnings", "earnings usd"),
    "recoup_usd": ("recoup (usd)", "recoup"),
}


def _norm(name):
    return " ".join(str(name or "").replace("\ufeff", "").strip().lower().split())


def _map_headers(headers):
    lookup = {_norm(h): h for h in headers}
    mapped = {}
    for key, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in lookup:
                mapped[key] = lookup[alias]
                break
    return mapped


def _decimal(value):
    text = str(value or "").strip().replace(",", "").replace("$", "")
    if not text:
        return Decimal("0")
    try:
        return Decimal(text)
    except InvalidOperation:
        return Decimal("0")


def _int(value):
    text = str(value or "").strip().replace(",", "")
    if not text:
        return 0
    try:
        return int(Decimal(text))
    except (InvalidOperation, ValueError):
        return 0


def _date(value):
    text = str(value or "").strip()
    return text[:10] if text else None


def row_fingerprint(row):
    parts = [
        row.get("reporting_date") or "",
        row.get("sale_month") or "",
        row.get("store") or "",
        row.get("artist") or "",
        row.get("title") or "",
        row.get("isrc") or "",
        row.get("upc") or "",
        str(row.get("quantity") or 0),
        str(row.get("country") or ""),
        str(row.get("source_type") or ""),
        format(Decimal(str(row.get("earnings_usd") or 0)), "f"),
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def _decode(raw):
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _read_table(text):
    sample = text[:4096]
    dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise ValueError("The DistroKid export has no header row.")
    return reader


def load_export_bytes(raw, filename="export.csv"):
    name = str(filename or "").lower()
    if name.endswith(".zip") or raw[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = [n for n in archive.namelist()
                       if n.lower().endswith((".csv", ".tsv", ".txt"))]
            if not members:
                raise ValueError("The zip file does not contain a CSV or TSV export.")
            raw = archive.read(members[0])
            filename = members[0]
    return parse_export_text(_decode(raw), filename)


def load_export_file(path):
    file = pathlib.Path(path)
    return load_export_bytes(file.read_bytes(), file.name)


def parse_export_text(text, filename="export.csv"):
    reader = _read_table(text)
    mapped = _map_headers(reader.fieldnames)
    if "earnings_usd" not in mapped and "quantity" not in mapped:
        raise ValueError(
            "This file does not look like a DistroKid earnings export. "
            "Expected columns such as Reporting Date, Store, Quantity and Earnings (USD).")
    if "store" not in mapped and "artist" not in mapped:
        raise ValueError("DistroKid export is missing Store and Artist columns.")
    rows = []
    seen = set()
    skipped = 0
    for raw in reader:
        def cell(key):
            header = mapped.get(key)
            return raw.get(header, "") if header else ""
        row = {
            "date_inserted": _date(cell("date_inserted")),
            "reporting_date": _date(cell("reporting_date")),
            "sale_month": str(cell("sale_month") or "").strip(),
            "store": str(cell("store") or "").strip(),
            "artist": str(cell("artist") or "").strip(),
            "title": str(cell("title") or "").strip(),
            "isrc": str(cell("isrc") or "").strip(),
            "upc": str(cell("upc") or "").strip(),
            "quantity": _int(cell("quantity")),
            "team_percentage": str(_decimal(cell("team_percentage"))) if cell("team_percentage") else None,
            "source_type": str(cell("source_type") or "").strip(),
            "country": str(cell("country") or "").strip().upper(),
            "songwriter_withheld": str(_decimal(cell("songwriter_withheld"))),
            "earnings_usd": str(_decimal(cell("earnings_usd"))),
            "recoup_usd": str(_decimal(cell("recoup_usd"))) if str(cell("recoup_usd") or "").strip() else None,
        }
        if not (row["store"] or row["artist"] or row["title"] or row["sale_month"]):
            skipped += 1
            continue
        digest = row_fingerprint(row)
        if digest in seen:
            skipped += 1
            continue
        seen.add(digest)
        row["row_hash"] = digest
        rows.append(row)
    return {
        "filename": pathlib.Path(str(filename)).name,
        "rows": rows,
        "skipped": skipped,
        "columns": sorted(mapped),
    }


def filter_rows(rows, artist=None, release_title=None, start=None, end=None):
    out = []
    artist_key = (artist or "").strip().lower()
    release_key = (release_title or "").strip().lower()
    for row in rows or []:
        if artist_key and artist_key not in str(row.get("artist") or "").lower():
            continue
        if release_key and release_key not in str(row.get("title") or "").lower():
            # Title is the track; release matching is done by the caller via ISRC/UPC when available.
            pass
        month = str(row.get("sale_month") or row.get("reporting_date") or "")[:7]
        if start and month and month < str(start)[:7]:
            continue
        if end and month and month > str(end)[:7]:
            continue
        out.append(row)
    return out


def summarise(rows):
    earnings = Decimal("0")
    quantity = 0
    by_month = defaultdict(lambda: {"quantity": 0, "earnings": Decimal("0")})
    by_store = defaultdict(lambda: {"quantity": 0, "earnings": Decimal("0")})
    by_track = defaultdict(lambda: {"quantity": 0, "earnings": Decimal("0")})
    by_country = defaultdict(lambda: {"quantity": 0, "earnings": Decimal("0")})
    by_artist = defaultdict(lambda: {"quantity": 0, "earnings": Decimal("0")})
    for row in rows or []:
        qty = int(row.get("quantity") or 0)
        earn = Decimal(str(row.get("earnings_usd") or 0))
        earnings += earn
        quantity += qty
        month = str(row.get("sale_month") or row.get("reporting_date") or "unknown")[:7]
        by_month[month]["quantity"] += qty
        by_month[month]["earnings"] += earn
        store = row.get("store") or "Unknown"
        by_store[store]["quantity"] += qty
        by_store[store]["earnings"] += earn
        track = row.get("title") or "Untitled"
        by_track[track]["quantity"] += qty
        by_track[track]["earnings"] += earn
        country = row.get("country") or ""
        if country:
            by_country[country]["quantity"] += qty
            by_country[country]["earnings"] += earn
        artist = row.get("artist") or "Unknown"
        by_artist[artist]["quantity"] += qty
        by_artist[artist]["earnings"] += earn

    def ranked(mapping, limit=8):
        items = sorted(mapping.items(), key=lambda kv: (kv[1]["earnings"], kv[1]["quantity"]), reverse=True)
        return [
            {"name": name, "quantity": data["quantity"], "earnings": float(data["earnings"])}
            for name, data in items[:limit]
        ]

    months = sorted(by_month)
    return {
        "rows": len(rows or []),
        "quantity": quantity,
        "earnings": float(earnings),
        "months": [
            {"name": month, "quantity": by_month[month]["quantity"],
             "earnings": float(by_month[month]["earnings"])}
            for month in months
        ],
        "stores": ranked(by_store),
        "tracks": ranked(by_track),
        "countries": ranked(by_country),
        "artists": ranked(by_artist, 12),
    }


def new_rows_only(parsed_rows, existing_hashes):
    known = set(existing_hashes or [])
    fresh = []
    dupes = 0
    for row in parsed_rows:
        if row["row_hash"] in known:
            dupes += 1
            continue
        known.add(row["row_hash"])
        fresh.append(row)
    return fresh, dupes
