"""Replay one PDF table cell against exact document bytes; never judge authority."""
import argparse
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
import json
from math import isfinite
from pathlib import Path
import sys

import pdfplumber
from pdfplumber.utils.exceptions import PdfminerException

MAX_PDF = 16 * 1024 * 1024
MAX_CITATION = 64 * 1024
MAX_PAGES = 100
MAX_CELLS = 30000
EVIDENCE = "process-table-evidence/v1"
CITATION = "process-table-citation/v1"
SETTINGS = {"vertical_strategy": "lines", "horizontal_strategy": "lines"}
PARSER = {name: version(name) for name in ("pdfplumber", "pdfminer.six")}


class CheckError(Exception):
    """A bounded failure, fit to print without a source path or parser trace."""


def read_file(path, limit):
    if not path.is_file() or path.is_symlink():
        raise CheckError("input must be a regular non-symlink file")
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise CheckError("input exceeds the byte limit")
    return data


def box(coords):
    points = [float(p) for p in coords]
    if any(not isfinite(p) for p in points) or points[0] >= points[2] or points[1] >= points[3]:
        raise CheckError("invalid parser geometry")
    return points


def inspect_bytes(data):
    if not data.startswith(b"%PDF-"):
        raise CheckError("expected PDF bytes")
    output = {"schema": EVIDENCE, "document_sha256": sha256(data).hexdigest(),
              "parser": PARSER, "pages": []}
    count = 0
    try:
        with pdfplumber.open(BytesIO(data)) as pdf:
            if len(pdf.pages) > MAX_PAGES:
                raise CheckError("input exceeds the page limit")
            for page in pdf.pages:
                tables = []
                for table_number, table in enumerate(sorted(page.find_tables(SETTINGS), key=lambda t: (t.bbox[1], t.bbox[0])), 1):
                    rows = []
                    table_rows = table.rows
                    count += sum(len(row.cells) for row in table_rows)
                    if count > MAX_CELLS:
                        raise CheckError("input exceeds the cell limit")
                    for row_number, (row, strings) in enumerate(zip(table_rows, table.extract(), strict=True), 1):
                        cells = []
                        for column, (position, value) in enumerate(zip(row.cells, strings, strict=True), 1):
                            if position is None:
                                status = "missing_or_spanning"
                            elif value is None or not value.strip():
                                status = "blank"
                            else:
                                status = "text"
                            cells.append({"column": column, "bbox": box(position) if position is not None else None,
                                          "text": value, "status": status})
                        rows.append({"row": row_number, "cells": cells})
                    tables.append({"table": table_number, "bbox": box(table.bbox), "rows": rows})
                if not page.chars:
                    status = "no_text_layer"
                elif not tables:
                    status = "no_supported_table"
                else:
                    status = "located"
                output["pages"].append({"page": page.page_number, "status": status, "tables": tables})
                page.close()
    except (PdfminerException, ValueError, TypeError, IndexError, KeyError, RecursionError) as exc:
        raise CheckError("PDF parser could not process this document") from exc
    if not output["pages"]:
        raise CheckError("no pages found")
    return output


def locate(evidence, page, table, row, column):
    address = {"page": page, "table": table, "row": row, "column": column}
    if any(type(n) is not int or n < 1 for n in address.values()):
        raise CheckError("cell addresses are positive integers")
    try:
        page_record = evidence["pages"][page - 1]
        cell = page_record["tables"][table - 1]["rows"][row - 1]["cells"][column - 1]
    except IndexError as exc:
        raise CheckError("cell address not present") from exc
    if page_record["status"] != "located" or cell["status"] != "text":
        raise CheckError("cell has no supported readable text")
    return {"schema": CITATION, "document_sha256": evidence["document_sha256"],
            "parser": evidence["parser"], "address": address,
            "bbox": cell["bbox"], "text": cell["text"]}


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def no_duplicate_keys(items):
    obj = {}
    for key, value in items:
        if key in obj:
            raise CheckError("citation contains duplicate keys")
        obj[key] = value
    return obj


def verify(data, recorded):
    if not isinstance(recorded, dict) or recorded.get("schema") != CITATION:
        raise CheckError("unsupported citation format")
    if recorded.get("document_sha256") != sha256(data).hexdigest():
        raise CheckError("document SHA-256 does not match")
    if recorded.get("parser") != PARSER:
        raise CheckError("parser versions do not match")
    address = recorded.get("address")
    if not isinstance(address, dict) or set(address) != {"page", "table", "row", "column"}:
        raise CheckError("citation address is malformed")
    replay = locate(inspect_bytes(data), **address)
    if canonical(replay) != canonical(recorded):
        raise CheckError("citation differs from replay")
    return {"verified": True, "document_sha256": replay["document_sha256"], "address": address}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_subparsers(dest="command", required=True)
    for mode in ("inspect", "cite", "verify"):
        sub = command.add_parser(mode)
        sub.add_argument("pdf", type=Path)
        if mode == "cite":
            for name in ("page", "table", "row", "column"):
                sub.add_argument("--" + name, type=int, required=True)
        elif mode == "verify":
            sub.add_argument("citation", type=Path)
    args = parser.parse_args(argv)
    try:
        data = read_file(args.pdf, MAX_PDF)
        if args.command == "inspect":
            result = inspect_bytes(data)
        elif args.command == "cite":
            result = locate(inspect_bytes(data), args.page, args.table, args.row, args.column)
        else:
            recorded = json.loads(read_file(args.citation, MAX_CITATION), object_pairs_hook=no_duplicate_keys)
            result = verify(data, recorded)
        print(canonical(result))
    except CheckError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, UnicodeError, ValueError, RecursionError):
        print("could not read the requested input or output", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
