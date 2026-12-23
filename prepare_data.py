"""Downloads open data and writes fr.tsv / es.tsv: word, meaning, sentence, English."""
import bz2
import re
import urllib.request 

LIMIT = 10000
WORDS = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/{0}/{0}_50k.txt"
DICT = "https://dl.fbaipublicfiles.com/arrival/dictionaries/{0}-en.txt"
TATOEBA = "https://downloads.tatoeba.org/exports/per_language/{0}/{1}.tsv.bz2"
TOKEN = re.compile(r"[^\W\d_]+")


def fetch(url):
    print("Downloading", url, flush=True)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return response.read()


def table(lang, name):
    text = bz2.decompress(fetch(TATOEBA.format(lang, name))).decode("utf-8")
    return [line.split("\t") for line in text.split("\n") if line]


def sentence_pairs(lang):
    """Returns [(English, foreign)] from Tatoeba's sentences and translation links."""
    foreign = {row[0]: row[2] for row in table(lang, lang + "_sentences")}
    english = {row[0]: row[2] for row in table("eng", "eng_sentences")}
    return [(english[e], foreign[f]) for f, e in table(lang, lang + "-eng_links")
            if f in foreign and e in english]


def build(code, long_code):
    meanings = {}
    for line in fetch(DICT.format(code)).decode("utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2:
            meanings.setdefault(parts[0], []).append(parts[1])
            
    pairs = sentence_pairs(long_code)
    pairs.sort(key=lambda p: len(p[1]))
    index = {}
    for english, foreign in pairs:
        tokens = set(TOKEN.findall(foreign.lower()))
        if len(foreign.split()) >= 3:
            for token in tokens:
                found = index.setdefault(token, [])
                if len(found) < 20:
                    found.append((foreign, english))
                    
    rows, used = [], set()
    for line in fetch(WORDS.format(code)).decode("utf-8").splitlines():
        word = line.split()[0]
        if len(word) < 2 or word not in meanings or word not in index:
            continue
        options = list(dict.fromkeys(meanings[word]))
        options = [m for m in options if m != word] or options
        sentence, english = next((s for s in index[word] if s[0] not in used), index[word][0])
        used.add(sentence)
        rows.append((word, ", ".join(options[:3]), sentence, english))
        if len(rows) == LIMIT:
            break 
            
    with open(code + ".tsv", "w", encoding="utf-8") as f:
        f.writelines("\t".join(row) + "\n" for row in rows)
    print(f"{code}: {len(rows)} words, {len(used)} different sentences")
    if len(rows) < 1000:
        raise SystemExit("Too little data, check the downloads")
        
        
build("fr", "fra")
build("es", "spa")
