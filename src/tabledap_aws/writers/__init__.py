"""Output format registry.

FILE_TYPES lists every tabledap fileType ERDDAP defines (name -> extension, content type,
status).  `write` dispatches a result table to the right writer.
"""
from __future__ import annotations

import functools
import json
import os

from ..errors import ErddapError, NotFoundError
from ..model import ResultTable
from .base import Output, WriteContext

# name: (extension, kind, description)   kind: data | meta | image | page
FILE_TYPES: dict[str, tuple[str, str, str]] = {
    ".asc": (".asc", "data", "View OPeNDAP-style ISO-8859-1 comma-separated text."),
    ".croissant": (".jsonld", "meta", "View the dataset's Croissant metadata (JSON-LD)."),
    ".csv": (".csv", "data", "Download a ISO-8859-1 comma-separated text table (line 1: names; line 2: units; ISO 8601 times)."),
    ".csvp": (".csv", "data", "Download a ISO-8859-1 .csv file with line 1: name (units). Times are ISO 8601 strings."),
    ".csv0": (".csv", "data", "Download a ISO-8859-1 .csv file without column names or units. Times are ISO 8601 strings."),
    ".das": (".das", "meta", "View the dataset's metadata via an ISO-8859-1 OPeNDAP Dataset Attribute Structure (DAS)."),
    ".dataTable": (".json", "data", "A JSON file formatted for use with the Google Visualization client library (Google Charts)."),
    ".dds": (".dds", "meta", "View the dataset's structure via an ISO-8859-1 OPeNDAP Dataset Descriptor Structure (DDS)."),
    ".dods": (".dods", "data", "OPeNDAP clients use this to download the data in the DODS binary format."),
    ".esriCsv": (".csv", "data", "Download a ISO_8859_1 .csv file for importing into ESRI ArcGIS."),
    ".fgdc": (".xml", "meta", "View the dataset's UTF-8 FGDC .xml metadata."),
    ".geoJson": (".json", "data", "Download longitude,latitude,otherColumns data as a UTF-8 GeoJSON .json file."),
    ".graph": (".html", "page", "View a Make A Graph web page."),
    ".help": (".html", "page", "View a web page with a description of tabledap."),
    ".html": (".html", "page", "View an OPeNDAP-style HTML Data Access Form."),
    ".htmlTable": (".html", "data", "View a UTF-8 .html web page with the data in a table. Times are ISO 8601 strings."),
    ".iso19115": (".xml", "meta", "View the dataset's ISO 19115-2/19139 UTF-8 .xml metadata."),
    ".iso19115_2": (".xml", "meta", "View the dataset's ISO 19115-2/19139 UTF-8 .xml metadata."),
    ".iso19115_3_2016": (".xml", "meta", "View the dataset's ISO 19115-3:2016 UTF-8 .xml metadata."),
    ".iso19139_2007": (".xml", "meta", "View the dataset's ISO 19139:2007 UTF-8 .xml metadata."),
    ".itx": (".itx", "data", "Download an ISO-8859-1 Igor Text File. Each response column becomes a wave."),
    ".json": (".json", "data", "View a table-like UTF-8 JSON file (missing value = 'null'; times are ISO 8601 strings)."),
    ".jsonlCSV1": (".jsonl", "data", "View a UTF-8 JSON Lines CSV file with column names on line 1 (mv = 'null'; times are ISO 8601 strings)."),
    ".jsonlCSV": (".jsonl", "data", "View a UTF-8 JSON Lines CSV file without column names (mv = 'null'; times are ISO 8601 strings)."),
    ".jsonlKVP": (".jsonl", "data", "View a UTF-8 JSON Lines file with Key:Value pairs (missing value = 'null'; times are ISO 8601 strings)."),
    ".kml": (".kml", "image", "View a Google Earth .kml file with the data."),
    ".mat": (".mat", "data", "Download a MATLAB binary file."),
    ".nc": (".nc", "data", "Download a flat, table-like, NetCDF-3 binary file with COARDS/CF/ACDD metadata."),
    ".ncHeader": (".txt", "data", "View the UTF-8 header (the metadata) for the NetCDF-3 .nc file."),
    ".ncCF": (".nc", "data", "Download a NetCDF-3 CF Discrete Sampling Geometries file (Contiguous Ragged Array)."),
    ".ncCFHeader": (".txt", "data", "View the UTF-8 header (the metadata) for the .ncCF file."),
    ".ncCFMA": (".nc", "data", "Download a NetCDF-3 CF Discrete Sampling Geometries file (Multidimensional Array)."),
    ".ncCFMAHeader": (".txt", "data", "View the UTF-8 header (the metadata) for the .ncCFMA file."),
    ".nccsv": (".csv", "data", "Download a NetCDF-3-like 7-bit ASCII NCCSV .csv file with COARDS/CF/ACDD metadata."),
    ".nccsvMetadata": (".csv", "meta", "View the dataset's metadata as the top half of a 7-bit ASCII NCCSV .csv file."),
    ".ncoJson": (".json", "data", "Download a UTF-8 NCO lvl=2 JSON file with COARDS/CF/ACDD metadata."),
    ".odvTxt": (".txt", "data", "Download time,latitude,longitude,otherVariables as an ODV Generic Spreadsheet File (.txt)."),
    ".parquet": (".parquet", "data", "Download an Apache Parquet file."),
    ".parquetWMeta": (".parquet", "data", "Download an Apache Parquet file with the dataset's metadata."),
    ".subset": (".html", "page", "View an HTML form which uses faceted search to simplify picking subsets of the data."),
    ".tsv": (".tsv", "data", "Download a ISO-8859-1 tab-separated text table (line 1: names; line 2: units; ISO 8601 times)."),
    ".tsvp": (".tsv", "data", "Download a ISO-8859-1 .tsv file with line 1: name (units). Times are ISO 8601 strings."),
    ".tsv0": (".tsv", "data", "Download a ISO-8859-1 .tsv file without column names or units. Times are ISO 8601 strings."),
    ".wav": (".wav", "data", "Download a .wav audio file. All columns must be numeric and of the same type."),
    ".xhtml": (".xhtml", "data", "View a UTF-8 XHTML (XML) file with the data in a table. Times are ISO 8601 strings."),
    ".smallPdf": (".pdf", "image", "View a small .pdf image file with a graph or map."),
    ".pdf": (".pdf", "image", "View a standard, medium-sized .pdf image file with a graph or map."),
    ".largePdf": (".pdf", "image", "View a large .pdf image file with a graph or map."),
    ".smallPng": (".png", "image", "View a small .png image file with a graph or map."),
    ".png": (".png", "image", "View a standard, medium-sized .png image file with a graph or map."),
    ".largePng": (".png", "image", "View a large .png image file with a graph or map."),
    ".transparentPng": (".png", "image", "View a .png image file (just the data, without axes, landmask, or legend)."),
}

# Formats defined by ERDDAP that this implementation does not produce yet.
NOT_IMPLEMENTED = {".ncCFMA", ".ncCFMAHeader", ".wav", ".iso19115_3_2016", ".iso19139_2007"}
# Formats answered from metadata alone (no data query is run).
METADATA_ONLY = {".das", ".dds", ".nccsvMetadata", ".fgdc", ".iso19115", ".iso19115_2",
                 ".croissant"}


@functools.lru_cache(maxsize=1)
def erddap_file_type_info() -> dict:
    """ERDDAP's own description and reference URL for each file type (from its source)."""
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "erddap_filetypes.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write(table: ResultTable | None, ctx: WriteContext) -> Output:
    ft = ctx.file_type
    if ft not in FILE_TYPES:
        raise NotFoundError(f"Unsupported fileType={ft}")  # router normally catches this first
    if ft in NOT_IMPLEMENTED:
        raise ErddapError(500, f"fileType={ft} is part of the ERDDAP API but isn't implemented "
                               "by this server yet.")
    from . import binary, dap, images, meta_text, text

    if ft == ".das":
        return dap.write_das(ctx)
    if ft in (".fgdc", ".iso19115", ".iso19115_2", ".croissant"):
        from . import metadata

        writer = {".fgdc": metadata.write_fgdc, ".croissant": metadata.write_croissant}.get(
            ft, metadata.write_iso19115)
        return writer(ctx, ctx.server)
    if ft == ".nccsvMetadata":
        return meta_text.write_nccsv_metadata(ctx)
    table_writers = {
        ".dds": dap.write_dds, ".dods": dap.write_dods, ".asc": text.write_asc,
        ".json": text.write_json, ".htmlTable": text.write_html_table,
        ".xhtml": text.write_html_table, ".itx": text.write_itx, ".esriCsv": text.write_esri_csv,
        ".nccsv": meta_text.write_nccsv, ".geoJson": meta_text.write_geojson,
        ".dataTable": meta_text.write_datatable, ".odvTxt": meta_text.write_odv,
        ".nc": binary.write_nc, ".ncHeader": binary.write_nc, ".ncCF": binary.write_nc,
        ".ncCFHeader": binary.write_nc, ".mat": binary.write_mat,
        ".parquet": binary.write_parquet, ".parquetWMeta": binary.write_parquet,
        ".kml": images.write_kml, ".ncoJson": meta_text.write_nco_json,
    }
    if ft in text._SV:
        return text.write_separated(table, ctx)
    if ft.startswith(".jsonl"):
        return text.write_jsonl(table, ctx)
    if ft in images.SIZES:
        return images.write_image(table, ctx)
    return table_writers[ft](table, ctx)


__all__ = ["FILE_TYPES", "NOT_IMPLEMENTED", "METADATA_ONLY", "Output", "WriteContext", "write"]
