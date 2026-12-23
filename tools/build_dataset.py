#!/usr/bin/env python3
"""Build the bundled joke SQLite database from pinned permissive sources.

The source data is downloaded from pinned JokeAPI-v2, Tier 1 and (with
--include-large) Tier 2 revisions, normalized to the JokeAPI joke shape,
content-screened, deduplicated by normalized text, and written to
aprsd_joke_plugin/data/jokes.sqlite3.
"""

import argparse
import ast
import csv
import gzip
import html
import io
import json
import os
import re
import sqlite3
import tarfile
import tempfile
import urllib.request

SOURCE_URL = "https://git.sv443.net/Sv443/JokeAPI-v2"
PINNED_REF = "22d68e787b4f5c18d779b57383216e004d92305a"
ARCHIVE_URL = f"{SOURCE_URL}/archive/{PINNED_REF}.tar.gz"
LANGUAGES = ("de", "en", "es", "fr", "pt")
ALLOWED_CATEGORIES = {"Misc", "Programming", "Dark", "Pun", "Spooky"}
EXCLUDED_FLAGS = ("racist", "sexist", "explicit", "nsfw")
DEFAULT_OUTPUT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "aprsd_joke_plugin",
    "data",
    "jokes.sqlite3",
)
DEFAULT_REPORT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "aprsd_joke_plugin",
    "data",
    "BUILD_REPORT.md",
)

# Content screen: whole-word terms across the five supported languages that
# mark racist, sexist, sexual or hateful entries. Matched case-insensitively.
SCREEN_PATTERNS = [
    r"\bnigg\w*\b",
    r"\bfagg?ots?\b",
    r"\bretard(?:ed|s)?\b",
    r"\bchinks?\b",
    r"\bkikes?\b",
    r"\bspics?\b",
    r"\bwetbacks?\b",
    r"\bhitler\w*\b",
    r"\bnazi\w*\b",
    r"\bracist(?:s|a|as)?\b",
    r"\braciste(?:s)?\b",
    r"\bjew(?:s|ish|do|jitsu)?\b",
    r"\bmexican\w*\b",
    r"\basian\w*\b",
    r"\bindians?\b",
    r"\bafrican\w*\b",
    r"\bblacks\b",
    r"\bwhitey\b",
    r"\bblackface\b",
    r"\bblack\s+(?:people|women|men|man|woman|kids?|persons?|guys?|folks?)\b",
    r"\bcotton\s+pickers?\b",
    r"\bnegro(?:s|a|as)?\b",
    r"\bbougnoule(?:s)?\b",
    r"\bnoir(?:s|e|es)?\b",
    r"\bjuif(?:s)?\b",
    r"\bjud[ií][oa]s?\b",
    r"\bjuiv(?:e|es)\b",
    r"\barabe(?:s)?\b",
    r"\blesbienne(?:s)?\b",
    r"\blesbian\w*\b",
    r"\bgay\w*\b",
    r"\bpedos?\b",
    r"\brasis(?:t|ta|tis|ten)?\b",
    r"\bsexist(?:s)?\b",
    r"\bsexist(?:a|as)?\b",
    r"\bsexe?\b",
    r"\bmast[ae]rb\w*\b",
    r"\bnsfw\b",
    r"\banal\b",
    r"\babort\w*\b",
    r"\bhemorrhoid\w*\b",
    r"\bsexo\b",
    r"\bsexual(?:es|ly)?\b",
    r"\bsexuel\w*\b",
    r"\bporn\w*\b",
    r"\bsemens?\b",
    r"\bblow\s*jobs?\b",
    r"\bgang\s*bang\w*\b",
    r"\bmilf\w*\b",
    r"\bhentai\b",
    r"\bnecrophil\w*\b",
    r"\bbukkake\b",
    r"\bbranlet\w*\b",
    r"\bp(?:ae|e)dophil\w*\b",
    r"\bforeplay\b",
    r"\barous(?:e|ed|es|ing)\b",
    r"\bboners?\b",
    r"\bclitoris\b",
    r"\bintercourse\b",
    r"\bassholes?\b",
    r"\bsextoys?\b",
    r"\banus\b",
    r"\berec(?:t|c)?i[oó]n(?:s|es)?\b",
    r"\bfetish(?:es|ist|ists)?\b",
    r"\bbondage\b",
    r"\bbdsm\b",
    r"\bsperm\w*\b",
    r"\bvibrators?\b",
    r"\bsexting\b",
    r"\bscrotums?\b",
    r"\bthreesomes?\b",
    r"\bbreasts?\b",
    r"\bbestiality\b",
    r"\bsexy\w*\b",
    r"\btitsalot\b",
    r"\btittilate\w*\b",
    r"\bballsack\b",
    r"\bcockpits?\b",
    r"\bass\b",
    r"\basses\b",
    r"\basshat\w*\b",
    r"\basswipe\w*\b",
    r"\bjackass\w*\b",
    r"\basscheek\w*\b",
    r"\bpiss\w*\b",
    r"\bcrap\w*\b",
    r"\bturd\w*\b",
    r"fuck\w*",
    r"shit\w*",
    r"bitch\w*",
    r"\bcunts?\b",
    r"dick\w*",
    r"\bcock(?:s)?\b",
    r"\bpuss\w*\b",
    r"\bballs\b",
    r"\bp[ée]nis(?:es)?\b",
    r"\bvagin\w*\b",
    r"\bdildo(?:s)?\b",
    r"\bhorny\b",
    r"\bnude(?:s)?\b",
    r"\bnaked\b",
    r"\bnackt(?:e|en)?\b",
    r"\bblowjob(?:s)?\b",
    r"\bhandjob(?:s)?\b",
    r"\borgasm\w*\b",
    r"\bmasturb\w*\b",
    r"\bprostitu\w*\b",
    r"\brape(?:d|s|ing)?\b",
    r"\braper(?:s)?\b",
    r"\brapists?\b",
    r"\brap(?:e|ed|ing)\b",
    r"\bwhore\w*\b",
    r"\bslut(?:s|ty)?\b",
    r"\bcum(?:s|ming)?\b",
    r"\bcondom(?:s)?\b",
    r"\bmerde\b",
    r"\bpute(?:s)?\b",
    r"\bputas\b",
    r"\bsalopes?\b",
    r"\bcouilles?\b",
    r"\bbais(?:e|er|é)\b",
    r"\bniqu(?:e|er|é)\b",
    r"\bviol(?:er|ée?|ación|s)?\b",
    r"\bput[oa]s?\b",
    r"\bputa\b",
    r"\bpene\b",
    r"\btetas?\b",
    r"\bpau\b",
    r"\bcul\b",
    r"\bculos?\b",
    r"\bencul\w*\b",
    r"\bseins?\b",
    r"\bzizis?\b",
    r"\bviado\b",
    r"\bbuceta\b",
    r"\bbichas?\b",
    r"\bveados?\b",
    r"\bcaralho\b",
    r"\bporra\b",
    r"\bfod(?:er|e|a)\b",
    r"\brola\b",
    r"\bpija\b",
    r"\bverga\b",
    r"\bpolla\b",
    r"\bcoño\b",
    r"\bmierda\b",
    r"\bzorra\b",
    r"\bmuslims?\b",
    r"\bmusulm[aá]n\w*\b",
    r"\bgitan[oa]s?\b",
    r"\bhandicap\w*\b",
    r"\bestupr(?:o|ador|adora|ar)\b",
    r"\bdesnud[ao]s?\b",
    r"\bfick(?:en|t)?\b",
    r"\bfotze\b",
    r"\barschloch\w*\b",
    r"\bschwanz\b",
    r"\bhure\b",
    r"\bhuren\b",
    r"\bvergewaltig(?:t|ung|en)?\b",
    r"\bschei(?:ße|ssen?)\b",
    r"\bjerking\b",
    r"\bjerk(?:s|ed|ing)?\s+off\b",
    r"\borg(?:y|ies)\b",
    r"\bhooker(?:s)?\b",
    r"\bprosti(?:tute|tutes|tution|toot)?\b",
    r"\berotic(?:a|ally)?\b",
    r"\bincest\b",
    r"\binzest\w*\b",
    r"\btestic(?:l|ul)\w*\b",
    r"\bboob\w*\b",
    r"\bvirginit(?:y|ies)\b",
    r"\bhomosexual\w*\b",
    r"\bpregnant\b",
    r"\bejaculat\w*\b",
    r"\bnipples?\b",
    r"(?<!['’])\btits?\b",
    r"\bchattes?\b",
    r"\bbite\b",
    r"\b(?:des|les|mes|tes|ses|ces|aux)\s+bites\b",
    r"\bsodomi\w*\b",
    r"\bculottes?\b",
    r"\bbundas?\b",
    r"\btrans(?:ar|ando|ou)\b",
    r"\bmaking\s+love\b",
    r"\bscrewing\b",
]
SCREEN_RE = re.compile("|".join(SCREEN_PATTERNS), re.IGNORECASE)
MAX_JOKE_LENGTH = 300


def clean_text(text):
    """Decode HTML entities and strip markup from source text."""
    if not isinstance(text, str):
        return text
    previous = None
    while text != previous:
        previous = text
        text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    return " ".join(text.split())


def normalize_text(text):
    """Normalize joke text for deduplication (lowercase, no punctuation)."""
    text = re.sub(r"[^\w\s]", " ", (text or "").lower())
    return " ".join(text.split())


def joke_text(joke):
    if joke["type"] == "single":
        return joke.get("joke") or ""
    return f"{joke.get('setup') or ''} {joke.get('delivery') or ''}"


def is_allowed(joke):
    flags = joke.get("flags") or {}
    if any(flags.get(flag) for flag in EXCLUDED_FLAGS):
        return False
    return joke.get("category") in ALLOWED_CATEGORIES


def validate_entry(entry):
    """Reject entries that cannot become a complete single/twopart row."""
    if entry.get("language") not in LANGUAGES:
        return "unsupported-language"
    if entry.get("category") not in ALLOWED_CATEGORIES:
        return "invalid-category"
    if entry.get("type") == "single":
        if not (entry.get("joke") or "").strip():
            return "malformed"
    elif entry.get("type") == "twopart":
        if not (entry.get("setup") or "").strip():
            return "malformed"
        if not (entry.get("delivery") or "").strip():
            return "malformed"
    else:
        return "malformed"
    return None


def screen_text(text):
    """Return a rejection reason, or None when the text passes the screen."""
    if not text or not text.strip():
        return "empty"
    match = SCREEN_RE.search(text)
    if match:
        return f"content:{match.group(0).lower()}"
    if "<START>" in text or "[QUESTION]" in text:
        return "malformed"
    if len(text) > MAX_JOKE_LENGTH:
        return "too-long"
    words = re.findall(r"\w+", text)
    if len(words) < 2:
        return "ambiguous-too-short"
    return None


def _entry(language, category, joke_type, source_id, joke=None, setup=None,
           delivery=None, flags=None, reject_reason=None, **extra):
    item = {
        "language": language,
        "category": category,
        "type": joke_type,
        "joke": joke,
        "setup": setup,
        "delivery": delivery,
        "flags": flags or {},
        "source_id": str(source_id),
    }
    if reject_reason:
        item["reject_reason"] = reject_reason
    return item


def _tool_fetched(url):
    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


def load_jokes(archive_bytes):
    """Yield (language, joke) pairs from the JokeAPI-v2 archive."""
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
        for language in LANGUAGES:
            suffix = f"/data/jokes/jokes-{language}.json"
            member = next(
                (m for m in archive.getmembers() if m.name.endswith(suffix)),
                None,
            )
            if member is None:
                raise RuntimeError(f"missing {suffix} in JokeAPI-v2 archive")
            data = json.load(archive.extractfile(member))
            for joke in data.get("jokes", []):
                yield language, joke


# ---------------------------------------------------------------- parsers
def parse_jokeapi(raw):
    for language, joke in load_jokes(raw):
        flags = joke.get("flags") or {}
        rejected = next((f for f in EXCLUDED_FLAGS if flags.get(f)), None)
        if rejected:
            reason = f"excluded-flag:{rejected}"
        elif joke.get("category") not in ALLOWED_CATEGORIES:
            reason = "invalid-category"
        else:
            reason = None
        yield _entry(
            language, joke.get("category"), joke.get("type"), joke.get("id", ""),
            joke=joke.get("joke") if joke.get("type") == "single" else None,
            setup=joke.get("setup") if joke.get("type") == "twopart" else None,
            delivery=joke.get("delivery") if joke.get("type") == "twopart" else None,
            flags=flags, reject_reason=reason,
        )


def parse_official_joke_api(raw):
    mapping = {
        "general": "Misc",
        "programming": "Programming",
        "knock-knock": "Misc",
        "dad": "Misc",
    }
    for index, item in enumerate(json.loads(raw)):
        setup, punchline = item.get("setup"), item.get("punchline")
        source_id = item.get("id", index + 1)
        if setup and punchline:
            yield _entry("en", mapping.get(item.get("type"), "Misc"), "twopart",
                         source_id, setup=setup, delivery=punchline)
        elif setup:
            yield _entry("en", mapping.get(item.get("type"), "Misc"), "single",
                         source_id, joke=setup)
        else:
            yield _entry("en", "Misc", "single", source_id, reject_reason="malformed")


PYJOKES_LANG = {"en": "en", "de": "de", "es": "es", "fr": "fr"}


def parse_pyjokes(files):
    for language, raw in files.items():
        if language not in PYJOKES_LANG:
            continue
        module = ast.parse(raw.decode("utf-8-sig"))
        all_jokes = []
        for node in module.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, (ast.List, ast.Tuple)):
                names = [t.id for t in node.targets if isinstance(t, ast.Name)]
                if any(name == "all" for name in names):
                    continue
                try:
                    values = ast.literal_eval(node.value)
                except (ValueError, SyntaxError):
                    continue
                all_jokes.extend(v for v in values if isinstance(v, str))
        for index, text in enumerate(all_jokes):
            yield _entry(language, "Programming", "single", f"{language}-{index}",
                         joke=text)


def parse_blagues(raw):
    mapping = {
        "dev": "Programming",
        "dark": "Dark",
        "global": "Misc",
        "limit": "Misc",
        "beauf": "Misc",
        "blondes": "Misc",
    }
    for index, item in enumerate(json.loads(raw)):
        category = mapping.get(item.get("type"), "Misc")
        setup, delivery = item.get("joke"), item.get("answer")
        source_id = item.get("id", index + 1)
        if setup and delivery:
            yield _entry("fr", category, "twopart", source_id,
                         setup=setup, delivery=delivery)
        elif setup:
            yield _entry("fr", category, "single", source_id, joke=setup)
        else:
            yield _entry("fr", category, "single", source_id,
                         reject_reason="malformed")


def _csv_reader(raw):
    stream = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline="")
    return csv.DictReader(stream)


def parse_charadas_sqlite(raw):
    handle, path = tempfile.mkstemp(suffix=".sqlite3")
    try:
        with os.fdopen(handle, "wb") as output:
            output.write(raw)
        connection = sqlite3.connect(path)
        try:
            rows = connection.execute(
                "SELECT id, pergunta, resposta FROM charadas ORDER BY id"
            ).fetchall()
        finally:
            connection.close()
    finally:
        if os.path.exists(path):
            os.remove(path)
    for source_id, setup, delivery in rows:
        yield _entry("pt", "Pun", "twopart", source_id, setup=setup,
                     delivery=delivery)


def parse_piadas_ruins(raw):
    for index, item in enumerate(json.loads(raw)):
        if not isinstance(item, dict):
            yield _entry("pt", "Misc", "twopart", index + 1,
                         reject_reason="malformed")
            continue
        yield _entry(
            "pt", "Misc", "twopart", item.get("id", index + 1),
            setup=item.get("joke-setup"), delivery=item.get("joke-punchline"),
        )


KEV_RE = re.compile(
    r"<START>\s*\[QUESTION\]\s*(.*?)\s*\[ANSWER\]\s*(.*?)\s*<END>",
    re.DOTALL,
)


def parse_kevmansilla(raw):
    reader = _csv_reader(raw)
    for index, row in enumerate(reader):
        text = row.get("joke") or ""
        match = KEV_RE.search(text)
        if not match:
            yield _entry("es", "Misc", "single", index,
                         reject_reason="malformed")
            continue
        source_id = row.get("id") or index
        yield _entry("es", "Misc", "twopart", source_id,
                     setup=match.group(1), delivery=match.group(2))


def parse_chistemalo(raw):
    for index, item in enumerate(json.loads(raw)):
        category = ("Pun" if item.get("categoria") == "juegos de palabras"
                    else "Misc")
        yield _entry("es", category, "single", item.get("id", index + 1),
                     joke=item.get("texto"))


def parse_chistes_eugenio(raw):
    for index, item in enumerate(json.loads(raw)):
        if not isinstance(item, dict):
            yield _entry("es", "Misc", "single", index + 1,
                         reject_reason="malformed")
            continue
        yield _entry("es", "Misc", "single", index + 1,
                     joke=item.get("chiste"))


def _split_js_objects(text, marker):
    start = text.find(marker)
    if start == -1:
        return []
    start = text.find("[", start)
    if start == -1:
        return []
    objects, depth, quote, escape, current = [], 0, None, False, []
    for char in text[start + 1:]:
        if quote:
            current.append(char)
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == quote:
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
            current.append(char)
        elif char == "{":
            depth += 1
            current.append(char)
        elif char == "}":
            depth -= 1
            current.append(char)
            if depth == 0:
                objects.append("".join(current))
                current = []
        elif depth > 0:
            current.append(char)
        elif char == "]" and depth == 0:
            break
    return objects


def _js_field(obj, name):
    match = re.search(rf"\b{name}\s*:\s*('(?:\\.|[^'])*'|\"(?:\\.|[^\"])*\")", obj)
    if not match:
        return None
    literal = match.group(1)
    try:
        if literal.startswith("'"):
            return ast.literal_eval(literal)
        return json.loads(literal)
    except (ValueError, SyntaxError):
        return literal[1:-1]


def _js_array(obj, name):
    match = re.search(rf"\b{name}\s*:\s*\[([^\]]*)\]", obj)
    if not match:
        return []
    return re.findall(r"['\"]([^'\"]*)['\"]", match.group(1))


def parse_witz(raw):
    text = raw.decode("utf-8")
    match = re.search(r"const\s+witze\s*=\s*(\[.*?\])\s*;", text, re.DOTALL)
    if not match:
        return
    values = ast.literal_eval(match.group(1))
    for index, joke in enumerate(values):
        yield _entry("de", "Misc", "single", index + 1, joke=joke)


def parse_shuttie_dadjokes(files):
    for filename, raw in files.items():
        reader = _csv_reader(raw)
        for index, row in enumerate(reader):
            yield _entry(
                "en", "Misc", "twopart", f"{filename}:{index}",
                setup=row.get("question"), delivery=row.get("response"),
            )


def parse_one_liner(raw):
    for index, item in enumerate(json.loads(raw)):
        tags = [str(tag).lower() for tag in item.get("tags") or []]
        if "puns" in tags:
            category = "Pun"
        elif "it" in tags:
            category = "Programming"
        else:
            category = "Misc"
        yield _entry("en", category, "single", index, joke=item.get("body"))


def parse_geek_jokes(raw):
    for index, text in enumerate(json.loads(raw)):
        if not isinstance(text, str):
            yield _entry("en", "Programming", "single", index + 1,
                         reject_reason="malformed")
            continue
        yield _entry("en", "Programming", "single", index + 1, joke=text)


def parse_norris(raw):
    for obj in _split_js_objects(raw.decode("utf-8"), "const jokes"):
        source_id = re.search(r"\bid\s*:\s*(\d+)", obj)
        source_id = source_id.group(1) if source_id else ""
        categories = [c.lower() for c in _js_array(obj, "categories")]
        text = _js_field(obj, "text")
        reason = "excluded-flag:explicit" if "explicit" in categories else None
        yield _entry("en", "Misc", "single", source_id, joke=text,
                     reject_reason=reason)


def parse_yesinteractive(raw):
    for index, line in enumerate(raw.decode("utf-8-sig").splitlines()):
        if "<>" not in line:
            if line.strip():
                yield _entry("en", "Misc", "single", index + 1,
                             reject_reason="malformed")
            continue
        setup, delivery = line.split("<>", 1)
        yield _entry("en", "Misc", "twopart", index + 1, setup=setup,
                     delivery=delivery)


def parse_ultirequiem(raw):
    mapping = {
        "programming": "Programming",
        "knock-knock": "Misc",
        "dad": "Misc",
        "food": "Misc",
        "anime": "Misc",
        "general": "Misc",
    }
    for obj in _split_js_objects(raw.decode("utf-8"), "Object.freeze"):
        source_id = re.search(r"\bid\s*:\s*(\d+)", obj)
        source_id = source_id.group(1) if source_id else ""
        kind = _js_field(obj, "type") or "general"
        category = mapping.get(kind, "Misc")
        setup, punchline = _js_field(obj, "setup"), _js_field(obj, "punchline")
        if setup and punchline:
            yield _entry("en", category, "twopart", source_id, setup=setup,
                         delivery=punchline)
        else:
            text = _js_field(obj, "joke")
            if text:
                yield _entry("en", category, "single", source_id, joke=text)
            else:
                yield _entry("en", category, "single", source_id,
                             reject_reason="malformed")


def parse_readme_jokes(raw):
    for key, value in json.loads(raw).items():
        if isinstance(value, str):
            yield _entry("en", "Misc", "single", key, joke=value)
        elif isinstance(value, dict):
            if value.get("q") and value.get("a"):
                yield _entry("en", "Misc", "twopart", key,
                             setup=value.get("q"), delivery=value.get("a"))
            else:
                text = value.get("text") or value.get("joke") or value.get("q")
                if text:
                    yield _entry("en", "Misc", "single", key, joke=text)
                else:
                    yield _entry("en", "Misc", "single", key,
                                 reject_reason="malformed")


def parse_khatri(raw):
    for index, item in enumerate(json.loads(raw)):
        if not isinstance(item, dict):
            yield _entry("en", "Misc", "single", index + 1,
                         reject_reason="malformed")
            continue
        yield _entry("en", "Misc", "single", item.get("id", index + 1),
                     joke=item.get("joke"))


def parse_sbose(raw):
    reader = _csv_reader(raw)
    for index, row in enumerate(reader):
        yield _entry("en", "Misc", "single", row.get("Unnamed: 0", index),
                     joke=row.get("joke"))


def parse_reddit_dadjokes(raw):
    for index, line in enumerate(gzip.decompress(raw).decode("utf-8").splitlines()):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except ValueError:
            yield _entry("en", "Misc", "single", index,
                         reject_reason="malformed")
            continue
        yield _entry("en", "Misc", "twopart", index, setup=item.get("input"),
                     delivery=item.get("output"))


def parse_ysharma(raw):
    reader = _csv_reader(raw)
    for index, row in enumerate(reader):
        yield _entry("en", "Misc", "single", row.get("ID", index),
                     joke=row.get("Joke"))


def funny_data_rows(rows):
    """Filter raw FunnyData rows: offensiveness == 0 and humor == 1."""
    for index, row in enumerate(rows):
        offensiveness = row.get("offensiveness")
        humor = row.get("humor")
        if offensiveness != 0 or humor != 1:
            yield _entry("en", "Misc", "single", row.get("id", index),
                         reject_reason="filtered-metadata")
            continue
        yield _entry("en", "Misc", "single", row.get("id", index),
                     joke=row.get("joke"))


def parse_funny_data(raw):
    try:
        from pyarrow import parquet
    except ImportError as exc:
        raise RuntimeError(
            "pyarrow is required to parse SajilAwale/FunnyData classified_data.parquet"
        ) from exc
    parquet_file = parquet.ParquetFile(io.BytesIO(raw))
    for batch in parquet_file.iter_batches():
        yield from funny_data_rows(batch.to_pylist())


def parse_socialgrep(raw):
    reader = _csv_reader(raw)
    for index, row in enumerate(reader):
        source_id = row.get("id") or index
        if (row.get("type") != "post"
                or row.get("subreddit.nsfw") != "false"
                or row.get("domain") != "self.jokes"):
            yield _entry("en", "Misc", "single", source_id,
                         reject_reason="filtered-metadata")
            continue
        title = row.get("title") or ""
        selftext = row.get("selftext") or ""
        if not selftext.strip():
            yield _entry("en", "Misc", "single", source_id, joke=title)
        else:
            yield _entry("en", "Misc", "twopart", source_id, setup=selftext,
                         delivery=title)


RAPIDATA_LANGUAGES = {"ENGLISH": "en", "PORTUGUESE": "pt"}


def parse_rapidata(raw):
    reader = _csv_reader(raw)
    for index, row in enumerate(reader):
        language = RAPIDATA_LANGUAGES.get((row.get("language") or "").strip().upper())
        source_id = row.get("id") or index
        if language is None:
            yield _entry("en", "Misc", "single", source_id,
                         reject_reason="unsupported-language")
            continue
        yield _entry(language, "Misc", "single", source_id,
                     joke=row.get("joke"))


# ---------------------------------------------------------------- registry
class Source:
    def __init__(self, name, tier, license, urls, parse):
        self.name = name
        self.tier = tier
        self.license = license
        self.urls = urls
        self.parse = parse

    def load(self, fetcher):
        fetched = {key: fetcher(url) for key, url in self.urls.items()}
        return self.parse(fetched)


GH = "https://raw.githubusercontent.com"
HF = "https://huggingface.co/datasets"

SOURCES = [
    Source(
        "official_joke_api", 1, "MIT",
        {"index": f"{GH}/15Dkatz/official_joke_api/98bf95d5bc769cd43bebafb3eb0aea7c02069397/jokes/index.json"},
        lambda files: parse_official_joke_api(files["index"]),
    ),
    Source(
        "pyjokes", 1, "BSD-3-Clause",
        {
            "en": f"{GH}/pyjokes/pyjokes/f6d820b2b2e63b9f8df0da006ffb70e4e4ecbd50/pyjokes/jokes_en.py",
            "de": f"{GH}/pyjokes/pyjokes/f6d820b2b2e63b9f8df0da006ffb70e4e4ecbd50/pyjokes/jokes_de.py",
            "es": f"{GH}/pyjokes/pyjokes/f6d820b2b2e63b9f8df0da006ffb70e4e4ecbd50/pyjokes/jokes_es.py",
            "fr": f"{GH}/pyjokes/pyjokes/f6d820b2b2e63b9f8df0da006ffb70e4e4ecbd50/pyjokes/jokes_fr.py",
        },
        parse_pyjokes,
    ),
    Source(
        "blagues_api", 1, "MIT",
        {"blagues": f"{GH}/Blagues-API/blagues-api/bbb7d627a317cf6e3e094ded8b150eb6fb2d988c/data/blagues.json"},
        lambda files: parse_blagues(files["blagues"]),
    ),
    Source(
        "kivson_charadas", 1, "MIT",
        {"db": f"{GH}/kivson/charadas/a1ecf122d42448238e9d0892ede7c8dcc628069f/database.sqlite"},
        lambda files: parse_charadas_sqlite(files["db"]),
    ),
    Source(
        "repositorios_charadas", 1, "MIT",
        {"db": f"{GH}/repositorios/charadas/bc2250c826ae230a0b448ba9ba156ed9ea8e1a5e/app/src/main/assets/database/base.db"},
        lambda files: parse_charadas_sqlite(files["db"]),
    ),
    Source(
        "piadas_ruins", 1, "MIT",
        {"jokes": f"{GH}/diegomendesmoreno/piadas_ruins/7b23ff9493660f0b7aa5bbe69fe73f9d4f918e07/jokes.json"},
        lambda files: parse_piadas_ruins(files["jokes"]),
    ),
    Source(
        "jokes_spanish_tm", 1, "MIT",
        {"csv": f"{HF}/kevmansilla/jokes_spanish_tm/resolve/bef0963df669b28bf42632c89d26ac5fb404bc42/jokes_tm.csv"},
        lambda files: parse_kevmansilla(files["csv"]),
    ),
    Source(
        "chistemalo", 1, "MIT",
        {"jokes": f"{GH}/ignasivs/chistemalo/f37ee7bf1861de4864d1db3599595d80a7263966/src/data/chistes.json"},
        lambda files: parse_chistemalo(files["jokes"]),
    ),
    Source(
        "chistes_eugenio", 1, "MIT",
        {"jokes": f"{HF}/xaviviro/chistes_eugenio/resolve/8f72a2dbc4adc507fc7f5d4ec67a2b6048283c9d/chistes_eugenio_gpt.json"},
        lambda files: parse_chistes_eugenio(files["jokes"]),
    ),
    Source(
        "witz_api", 1, "MIT",
        {"witz": f"{GH}/alexw611/witz-api/9dd2ace8978f88fbe5872a55855d5539a76252d5/api/witz.js"},
        lambda files: parse_witz(files["witz"]),
    ),
    Source(
        "shuttie_dadjokes", 1, "Apache-2.0",
        {
            "train.csv": f"{HF}/shuttie/dadjokes/resolve/6e7d1330cafd54d51dca0dbab2224f64a6f275b4/train.csv",
            "test.csv": f"{HF}/shuttie/dadjokes/resolve/6e7d1330cafd54d51dca0dbab2224f64a6f275b4/test.csv",
        },
        parse_shuttie_dadjokes,
    ),
    Source(
        "one_liner_joke", 1, "MIT",
        {"jokes": f"{GH}/faiyaz26/one-liner-joke/11af7ffec11251a4e5325f69ca6a0bad40cdb77e/jokes.json"},
        lambda files: parse_one_liner(files["jokes"]),
    ),
    Source(
        "geek_joke_api", 1, "MIT",
        {"data": f"{GH}/sameerkumar18/geek-joke-api/962a19fbc28de1d8ce6ead0f76efb519e471e602/data.json"},
        lambda files: parse_geek_jokes(files["data"]),
    ),
    Source(
        "norrisbot", 1, "MIT",
        {"jokes": f"{GH}/lmammino/norrisbot/f983ca313443ef02ba25d08ac20b96a29fd11574/src/data/jokes.js"},
        lambda files: parse_norris(files["jokes"]),
    ),
    Source(
        "yesinteractive_dadjokes", 1, "MIT",
        {"jokes": f"{GH}/yesinteractive/dadjokes/8ae3f0591d010121abcf841ebb2b3eebc518694a/controllers/jokes.txt"},
        lambda files: parse_yesinteractive(files["jokes"]),
    ),
    Source(
        "ultirequiem_joke_api", 1, "MIT",
        {"data": f"{GH}/UltiRequiem/joke-api/b232c36c02b2843c15602e4061f5842e1ff3a483/server/data.ts"},
        lambda files: parse_ultirequiem(files["data"]),
    ),
    Source(
        "readme_jokes", 1, "MIT",
        {"jokes": f"{GH}/ABSphreak/readme-jokes/eb29fd08ae0cd4121c060c7dd8f1dc9aac133a30/src/jokes.json"},
        lambda files: parse_readme_jokes(files["jokes"]),
    ),
    Source(
        "indian_jokes_api", 1, "MIT",
        {"jokes": f"{GH}/Khatri-019/indian-jokes-api/3be856794650095e93d4bb99ea162c4157070cc6/jokes/english.json"},
        lambda files: parse_khatri(files["jokes"]),
    ),
    Source(
        "walks_into_a_bar", 1, "CC0-1.0",
        {"jokes": f"{GH}/s-bose/Walks-into-a-bar-dataset/b8bcc67fc1c6ec847c7e228fe62623aa6676410a/data/jokes.csv"},
        lambda files: parse_sbose(files["jokes"]),
    ),
    Source(
        "reddit_dadjokes", 2, "Apache-2.0",
        {"train": f"{HF}/shuttie/reddit-dadjokes/resolve/7bc0b3c9ea6a9d73b967f85aed5b0e6d48dc4c45/data/train/train.jsonl.gz"},
        lambda files: parse_reddit_dadjokes(files["train"]),
    ),
    Source(
        "short_jokes", 2, "MIT",
        {"csv": f"{HF}/ysharma/short_jokes/resolve/da31b6c38403a4811b20342486bdf0ec2a724a2a/shortjokes.csv"},
        lambda files: parse_ysharma(files["csv"]),
    ),
    Source(
        "funny_data", 2, "Apache-2.0",
        {"parquet": f"{HF}/SajilAwale/FunnyData/resolve/505b4dc42da1eb5e8ed37c8fee727e2e38b530ae/classified_data.parquet"},
        lambda files: parse_funny_data(files["parquet"]),
    ),
    Source(
        "one_million_reddit_jokes", 2, "CC-BY-4.0",
        {"csv": f"{HF}/SocialGrep/one-million-reddit-jokes/resolve/c3f8706ec95b94882246edd68b74410080911ecc/one-million-reddit-jokes.csv"},
        lambda files: parse_socialgrep(files["csv"]),
    ),
    Source(
        "rapidata_multilingual_jokes", 2, "CC-BY-4.0",
        {"csv": f"{HF}/Rapidata/multilingual-llm-jokes-4o-claude-gemini/resolve/7ad46b7d6ecf7c814e4d73ae875c513e158d1497/result_checkpoint_2025-07-03_10-17-36-merged.csv"},
        lambda files: parse_rapidata(files["csv"]),
    ),
]
SOURCE_BY_NAME = {source.name: source for source in SOURCES}


def selected_sources(sources, include_large):
    if sources is None:
        return [
            "jokeapi-v2"
        ] + [s.name for s in SOURCES if s.tier == 1 or include_large]
    names = list(sources)
    valid = {"jokeapi-v2"} | set(SOURCE_BY_NAME)
    unknown = [name for name in names if name not in valid]
    if unknown:
        raise ValueError(f"unknown sources: {', '.join(unknown)}")
    return names


def write_report(report, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    lines = [
        "# Build report",
        "",
        f"Total rows stored: {report['total_kept']}",
        "",
        "| Source | Fetched | Kept | Rejected | Duplicates | Categories |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for item in report["sources"]:
        categories = ", ".join(
            f"{name}={count}" for name, count in sorted(item["categories"].items())
        )
        lines.append(
            f"| {item['name']} | {item['fetched']} | {item['kept']} | "
            f"{item['rejected']} | {item['duplicates']} | {categories} |"
        )
    lines += ["", "## Rejection reasons", ""]
    for item in report["sources"]:
        if not item["rejection_reasons"]:
            continue
        reasons = ", ".join(
            f"{reason}={count}"
            for reason, count in sorted(item["rejection_reasons"].items())
        )
        lines.append(f"- {item['name']}: {reasons}")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


INSERT_SQL = """
    INSERT INTO jokes (
        language, category, type, joke, setup, delivery,
        flags, source, source_id
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


def build_database(output_path, archive_bytes=None, include_large=False,
                   sources=None, fetcher=None, report_path=None):
    fetcher = fetcher or _tool_fetched
    chosen = selected_sources(sources, include_large)
    output_dir = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(output_dir, exist_ok=True)
    handle, tmp_path = tempfile.mkstemp(suffix=".sqlite3", dir=output_dir)
    os.close(handle)

    connection = None
    report = {"total_kept": 0, "sources": []}
    try:
        connection = sqlite3.connect(tmp_path)
        connection.execute(
            """
            CREATE TABLE jokes (
                id INTEGER PRIMARY KEY,
                language TEXT NOT NULL,
                category TEXT NOT NULL,
                type TEXT NOT NULL,
                joke TEXT,
                setup TEXT,
                delivery TEXT,
                flags TEXT NOT NULL DEFAULT '{}',
                source TEXT NOT NULL,
                source_id TEXT
            )
            """
        )
        connection.execute(
            "CREATE INDEX idx_jokes_language_category ON jokes(language, category)"
        )

        seen = set()
        batch = []
        total_kept = 0
        for name in chosen:
            stats = {
                "name": name, "fetched": 0, "kept": 0, "rejected": 0,
                "duplicates": 0, "categories": {}, "rejection_reasons": {},
            }
            report["sources"].append(stats)
            if name == "jokeapi-v2":
                raw = archive_bytes if archive_bytes is not None else download_archive()
                entries = parse_jokeapi(raw)
            else:
                entries = SOURCE_BY_NAME[name].load(fetcher)

            for entry in entries:
                stats["fetched"] += 1
                for field in ("joke", "setup", "delivery"):
                    if entry.get(field) is not None:
                        entry[field] = clean_text(entry[field])
                reason = entry.get("reject_reason")
                if not reason:
                    reason = validate_entry(entry)
                if not reason:
                    reason = screen_text(joke_text(entry))
                if reason:
                    stats["rejected"] += 1
                    stats["rejection_reasons"][reason] = (
                        stats["rejection_reasons"].get(reason, 0) + 1
                    )
                    continue
                key = (entry["language"], normalize_text(joke_text(entry)))
                if key in seen:
                    stats["duplicates"] += 1
                    continue
                seen.add(key)
                stats["kept"] += 1
                total_kept += 1
                stats["categories"][entry["category"]] = (
                    stats["categories"].get(entry["category"], 0) + 1
                )
                batch.append(
                    (
                        entry["language"],
                        entry["category"],
                        entry["type"],
                        entry["joke"] if entry["type"] == "single" else None,
                        entry["setup"] if entry["type"] == "twopart" else None,
                        entry["delivery"] if entry["type"] == "twopart" else None,
                        json.dumps(entry.get("flags") or {}, sort_keys=True),
                        name,
                        entry.get("source_id"),
                    )
                )
                if len(batch) >= 1000:
                    connection.executemany(INSERT_SQL, batch)
                    batch.clear()

        if batch:
            connection.executemany(INSERT_SQL, batch)
        connection.commit()
        connection.close()
        connection = None
        os.replace(tmp_path, output_path)
        report["total_kept"] = total_kept
        if report_path:
            write_report(report, report_path)
        return total_kept
    finally:
        if connection is not None:
            connection.close()
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def download_archive(url=ARCHIVE_URL):
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def main():
    parser = argparse.ArgumentParser(
        description="Build the bundled SQLite joke database from pinned sources."
    )
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    parser.add_argument("--report", default=DEFAULT_REPORT)
    parser.add_argument("--url", default=ARCHIVE_URL)
    parser.add_argument("--include-large", action="store_true")
    parser.add_argument("--sources", action="append", default=None,
                        help="comma-separated source names (default: base + Tier 1)")
    args = parser.parse_args()
    sources = None
    if args.sources:
        sources = []
        for value in args.sources:
            sources.extend(p.strip() for p in value.split(",") if p.strip())
    count = build_database(
        args.output,
        archive_bytes=download_archive(args.url) if sources is None or "jokeapi-v2" in sources else None,
        include_large=args.include_large,
        sources=sources,
        report_path=args.report,
    )
    print(f"Wrote {count} jokes to {args.output}")


if __name__ == "__main__":
    main()
