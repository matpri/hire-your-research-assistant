"""Getting sources: download or read a document, turn it into plain text, search for papers.

Text files keep page breaks as [[page N]] markers so an excerpt can be traced to its page.
"""
import hashlib
import html
import html.parser
import io
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from .store import HyraError

UA = "Mozilla/5.0 (compatible; research-assistant/1.0)"
LOCAL_TYPES = (".pdf", ".docx", ".txt", ".md", ".html", ".htm", ".csv", ".xlsx")


# ------------------------------------------------------------------ fetching

def http_get(url, timeout=40, accept="*/*"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), (r.headers.get("Content-Type") or "").lower(), r.geturl()


def get_json(url, timeout=40):
    body, _, _ = http_get(url, timeout, "application/json")
    return json.loads(body.decode("utf-8"))


class _Text(html.parser.HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "template"}
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article",
             "table", "ul", "ol", "blockquote", "figcaption", "dt", "dd", "header", "footer"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip, self.title, self._in_title = [], 0, "", False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag in self.BLOCK:
            self.out.append("\n")
        elif tag in ("td", "th"):
            self.out.append(" ")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        elif tag == "title":
            self._in_title = False
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.out.append(data)


def html_to_text(body):
    m = re.search(rb'charset=["\']?([\w-]+)', body[:4000])
    enc = m.group(1).decode("ascii", "ignore") if m else "utf-8"
    try:
        s = body.decode(enc, "replace")
    except LookupError:
        s = body.decode("utf-8", "replace")
    p = _Text()
    p.feed(s)
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(p.out))
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    return text, p.title.strip()


def pdf_to_text(body):
    try:
        import pymupdf
    except ImportError:
        raise HyraError("reading PDFs needs PyMuPDF: pip install pymupdf")
    doc = pymupdf.open(stream=body, filetype="pdf")
    pages = [f"[[page {i + 1}]]\n{p.get_text()}" for i, p in enumerate(doc)]
    title = (doc.metadata or {}).get("title") or ""
    return "\n".join(pages), title, len(pages)


def docx_to_text(body):
    import zipfile
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>|</w:tc>", " ", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def xlsx_to_text(body):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(body), read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        out.append(f"[sheet {ws.title}]")
        for row in ws.iter_rows(values_only=True):
            cells = ["" if c is None else str(c) for c in row]
            if any(cells):
                out.append(" | ".join(cells))
    return "\n".join(out)


def extract(body, ctype="", name=""):
    """bytes -> (text, title, pages). Raises HyraError if no text can be read."""
    n = name.lower().split("?")[0]
    pages, title = None, ""
    if body[:5] == b"%PDF-" or "pdf" in ctype or n.endswith(".pdf"):
        text, title, pages = pdf_to_text(body)
    elif n.endswith(".docx") or "wordprocessingml" in ctype:
        text = docx_to_text(body)
    elif n.endswith(".xlsx") or "spreadsheetml" in ctype:
        text = xlsx_to_text(body)
    elif n.endswith((".txt", ".md", ".csv")) or ctype.startswith(("text/plain", "text/csv", "text/markdown")):
        text = body.decode("utf-8", "replace")
    elif n.endswith(".json") or "json" in ctype:
        text = body.decode("utf-8", "replace")
    else:
        text, title = html_to_text(body)
    if len(re.sub(r"\[\[page \d+\]\]|\s", "", text)) < 200:
        raise HyraError("almost no text could be extracted (scanned PDF, script-only page or blocked request)")
    return text, title, pages


def read_url(url):
    try:
        body, ctype, final = http_get(url)
    except urllib.error.HTTPError as e:
        raise HyraError(f"HTTP {e.code} for {url}")
    except Exception as e:  # network errors, timeouts, bad TLS
        raise HyraError(f"cannot open {url}: {e.__class__.__name__}: {e}")
    text, title, pages = extract(body, ctype, final)
    return {"text": text, "title": title, "pages": pages, "sha256": hashlib.sha256(body).hexdigest(), "final_url": final}


def read_file(path):
    if not os.path.isfile(path):
        raise HyraError(f"file not found: {path}")
    with open(path, "rb") as f:
        body = f.read()
    text, title, pages = extract(body, "", path)
    return {"text": text, "title": title, "pages": pages, "sha256": hashlib.sha256(body).hexdigest()}


def list_folder(folder):
    if not os.path.isdir(folder):
        raise HyraError(f"folder not found: {folder}")
    out = []
    for root, _, files in os.walk(folder):
        for fn in sorted(files):
            if fn.lower().endswith(LOCAL_TYPES) and not fn.startswith("~$"):
                out.append(os.path.join(root, fn))
    return out


# ------------------------------------------------------------------ scholarly search

def _openalex(path, params):
    key = os.environ.get("OPENALEX_API_KEY")
    if key:
        params["api_key"] = key
    return get_json("https://api.openalex.org/" + path + "?" + urllib.parse.urlencode(params))


def _abstract(inv):
    if not inv:
        return ""
    words = sorted((pos, w) for w, ps in inv.items() for pos in ps)
    return " ".join(w for _, w in words)


def _oa_work(w):
    loc = w.get("best_oa_location") or {}
    prim = w.get("primary_location") or {}
    oa = w.get("open_access") or {}
    return {
        "openalex": (w.get("id") or "").rsplit("/", 1)[-1],
        "doi": (w.get("doi") or "").replace("https://doi.org/", "") or None,
        "title": w.get("title") or "",
        "year": w.get("publication_year"),
        "authors": [a["author"]["display_name"] for a in (w.get("authorships") or [])[:12] if a.get("author")],
        "venue": ((prim.get("source") or {}).get("display_name")) or "",
        "type": w.get("type"),
        "cited_by": w.get("cited_by_count"),
        "is_oa": bool(oa.get("is_oa")),
        "oa_pdf": loc.get("pdf_url"),
        "oa_page": loc.get("landing_page_url") or oa.get("oa_url"),
        "abstract": _abstract(w.get("abstract_inverted_index")),
    }


_OA_FIELDS = ("id,doi,title,publication_year,open_access,best_oa_location,primary_location,"
              "cited_by_count,authorships,type,abstract_inverted_index")


def search_openalex(query, from_year=None, to_year=None, limit=15, oa_only=False, sort=None):
    flt = []
    if from_year:
        flt.append(f"from_publication_date:{int(from_year)}-01-01")
    if to_year:
        flt.append(f"to_publication_date:{int(to_year)}-12-31")
    if oa_only:
        flt.append("is_oa:true")
    params = {"search": query, "per-page": min(int(limit), 50), "select": _OA_FIELDS}
    if flt:
        params["filter"] = ",".join(flt)
    if sort == "cited":
        params["sort"] = "cited_by_count:desc"
    return [_oa_work(w) for w in _openalex("works", params).get("results", [])]


def openalex_work(ident):
    """ident: OpenAlex id (W...) or DOI."""
    ident = ident.strip()
    key = ident if re.fullmatch(r"W\d+", ident) else "https://doi.org/" + re.sub(r"^https?://(dx\.)?doi\.org/", "", ident)
    return _oa_work(_openalex("works/" + urllib.parse.quote(key, safe=":/"), {"select": _OA_FIELDS}))


def search_crossref(query, from_year=None, to_year=None, limit=15):
    flt = []
    if from_year:
        flt.append(f"from-pub-date:{int(from_year)}")
    if to_year:
        flt.append(f"until-pub-date:{int(to_year)}")
    params = {"query.bibliographic": query, "rows": min(int(limit), 50),
              "select": "DOI,title,author,issued,container-title,type,is-referenced-by-count"}
    if flt:
        params["filter"] = ",".join(flt)
    items = get_json("https://api.crossref.org/works?" + urllib.parse.urlencode(params))["message"]["items"]
    return [{
        "openalex": None, "doi": it.get("DOI"), "title": (it.get("title") or [""])[0],
        "year": ((it.get("issued") or {}).get("date-parts") or [[None]])[0][0],
        "authors": [" ".join(filter(None, [a.get("given"), a.get("family")])) for a in (it.get("author") or [])[:12]],
        "venue": (it.get("container-title") or [""])[0], "type": it.get("type"),
        "cited_by": it.get("is-referenced-by-count"), "is_oa": None, "oa_pdf": None, "oa_page": None, "abstract": "",
    } for it in items]


def crossref_doi(doi):
    """Registered metadata for a DOI, or None if Crossref does not know it."""
    try:
        m = get_json("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/"))["message"]
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    return {"title": (m.get("title") or [""])[0],
            "year": ((m.get("issued") or {}).get("date-parts") or [[None]])[0][0]}


def doi_resolves(doi):
    """True if doi.org knows the DOI (works for Crossref, DataCite and EU Publications Office DOIs)."""
    try:
        d = get_json("https://doi.org/api/handles/" + urllib.parse.quote(doi, safe="/"))
        return d.get("responseCode") == 1
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return False
        raise
