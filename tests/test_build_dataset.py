"""Tests for the multi-source dataset builder."""

import gzip
import importlib.util
import json
import os
import sqlite3


def _load_build_dataset():
    path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "tools",
        "build_dataset.py",
    )
    spec = importlib.util.spec_from_file_location("build_dataset_multi", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build_dataset = _load_build_dataset()


def _fresh(entries):
    return {key: f"${key}" for key in entries}


def _sqlite_bytes(rows):
    import tempfile

    handle, path = tempfile.mkstemp(suffix=".sqlite3")
    os.close(handle)
    connection = sqlite3.connect(path)
    try:
        connection.execute(
            "CREATE TABLE charadas (id INTEGER PRIMARY KEY, pergunta TEXT, resposta TEXT)"
        )
        connection.executemany("INSERT INTO charadas VALUES (?, ?, ?)", rows)
        connection.commit()
    finally:
        connection.close()
    with open(path, "rb") as handle:
        data = handle.read()
    os.remove(path)
    return data


def test_screen_rejects_flagged_and_keeps_clean_entries():
    assert build_dataset.screen_text("A perfectly clean joke about cats.") is None
    assert build_dataset.screen_text(
        "Por que a professora entrou na sala usando óculos?"
    ) is None
    for clean in (
        "What is the cure for a gluten allergy? The anti-dough.",
        "What did the roadkill say to the pedestrian? Carrion.",
        "The trophy sat on a pedestal at the ceremony.",
        "What happened when Moses went to Mount Olive? Popeye punched him.",
        "What's the name of a man who rolls around in leaves? Russell.",
        "A jar of Gerber baby food fell off the shelf.",
    ):
        assert build_dataset.screen_text(clean) is None, clean
    for flagged in (
        "Espèce de pédé.",
        "Le curé est arrivé au village.",
        "Deine Möse ist ein Geheimnis.",
        "Un russe est entré dans le bar.",
    ):
        assert build_dataset.screen_text(flagged).startswith("content:"), flagged
    assert build_dataset.screen_text("This is a racist slur joke.") == "content:racist"
    assert build_dataset.screen_text("A sexual joke").startswith("content:")
    assert build_dataset.screen_text("I was jerking off peacefully.").startswith("content:")
    assert build_dataset.screen_text("I had a terrible orgy the other day.").startswith("content:")
    assert build_dataset.screen_text("What do you call a hooker's fart?").startswith("content:")
    assert build_dataset.screen_text("Why doesn't Barbie ever get pregnant?").startswith("content:")
    assert build_dataset.screen_text(
        "Quel est le point commun entre une étoile et le clitoris ?"
    ).startswith("content:")
    assert build_dataset.screen_text("Le 69, c'est le nez dans l'anus.").startswith("content:")
    assert build_dataset.screen_text("I entered the local erection contest today.").startswith("content:")
    assert build_dataset.screen_text("My girlfriend has a really weird fetish.").startswith("content:")
    assert build_dataset.screen_text("I found our bondage gear in the closet.").startswith("content:")
    assert build_dataset.screen_text("I got lost at the last BDSM party.").startswith("content:")
    assert build_dataset.screen_text("A man forgot his appointment at the sperm bank.").startswith("content:")
    assert build_dataset.screen_text("I'm looking for pornographic dolphin content.").startswith("content:")
    assert build_dataset.screen_text("Asked my dad to turn on the sexy lamp.").startswith("content:")
    assert build_dataset.screen_text(
        "The wife masturbated with the remote control today."
    ).startswith("content:")
    assert build_dataset.screen_text("What demographic is always hard at work? Male Pornstars").startswith("content:")
    assert build_dataset.screen_text("What do you call a child born in a whorehouse?").startswith("content:")
    assert build_dataset.screen_text("Every mother fucker is going to be out that day.").startswith("content:")
    assert build_dataset.screen_text("Quand moustique se poser sur testicules.").startswith("content:")
    assert build_dataset.screen_text(
        "Comment appelle-t-on six prostituées Allemandes?"
    ).startswith("content:")
    assert build_dataset.screen_text(
        "Il faut toujours laver des sextoys après usage !"
    ).startswith("content:")
    assert build_dataset.screen_text(
        "¿Cuál es el problema con los matrimonios homosexuales?"
    ).startswith("content:")
    assert build_dataset.screen_text(
        "O que a prostituta falou para o palhaço?"
    ).startswith("content:")
    assert build_dataset.screen_text(
        "They're developing a pill for premature ejaculation."
    ).startswith("content:")
    assert build_dataset.screen_text("Saw a girl with 12 nipples today.").startswith("content:")
    assert build_dataset.screen_text("They think they can get tits for tatts.").startswith("content:")
    assert build_dataset.screen_text(
        "Après, il y a des poils et ça s'appelle une chatte."
    ).startswith("content:")
    assert build_dataset.screen_text("Ma bite, je l'ai appelée la vie.").startswith("content:")
    assert build_dataset.screen_text("La femme encaisse des bites.").startswith("content:")
    assert build_dataset.screen_text(
        "Quelle est la différence entre un ascenseur et un vagin?"
    ).startswith("content:")
    assert build_dataset.screen_text(
        "Pourquoi j'ai appelé mon pénis Bidou?"
    ).startswith("content:")
    assert build_dataset.screen_text(
        "Quelle est la différence entre la sodomie et les choux-fleurs?"
    ).startswith("content:")
    assert build_dataset.screen_text(
        "Il faut regarder sous la culotte."
    ).startswith("content:")
    assert build_dataset.screen_text(
        "¿En qué se parecen un solo de batería y un orgasmo?"
    ).startswith("content:")
    assert build_dataset.screen_text("Tira a bunda de cima de mim.").startswith("content:")
    assert build_dataset.screen_text(
        "Quais são os quatro maiores desejos do homem? Transar com todas."
    ).startswith("content:")
    assert build_dataset.screen_text(
        "What is the definition of making love?"
    ).startswith("content:")
    assert build_dataset.screen_text(
        "Something a woman does while a guy is screwing her."
    ).startswith("content:")
    assert build_dataset.screen_text(
        "I had my vibrator ready to go to treat myself."
    ).startswith("content:")
    assert build_dataset.screen_text(
        "My friend dadjoked me while sexting."
    ).startswith("content:")
    assert build_dataset.screen_text(
        "Why was the scrotum sent to a mental hospital?"
    ).startswith("content:")
    assert build_dataset.screen_text(
        "I told my wife we could still have a threesome."
    ).startswith("content:")
    assert build_dataset.screen_text(
        "Which animal has the biggest breasts?"
    ).startswith("content:")
    assert build_dataset.screen_text(
        "Her parents told her bestiality is forbidden."
    ).startswith("content:")
    assert build_dataset.screen_text(
        "Quelle est la tarte préférée des putes?"
    ).startswith("content:")
    assert build_dataset.screen_text(
        "Tiens, ça sent le sperme ?"
    ).startswith("content:")
    assert build_dataset.screen_text(
        "Tu connais le cri du spermatozoïde?"
    ).startswith("content:")
    for flagged in (
        "He left a deposit of semen on the counter.",
        "She offered a free blow job after lunch.",
        "The gangbang story was too long for the party.",
        "A MILF joke from the next door neighbor.",
        "My anime hentai collection is upstairs.",
        "The necrophilia documentary aired last night.",
        "The bukkake scene was cut from the film.",
        "Une branlette dans le train, vraiment ?",
        "Un paedophile et un rapist entrent dans un bar.",
        "El pene del presidente era la noticia.",
        "Foreplay is just a fancy word for warm-up.",
        "She was aroused by the smell of fresh bread.",
        "He woke up with a boner at the worst time.",
        "Qu'est-ce qu'un Noir avec un bâton dans l'cul?",
        "Regarde les seins de la statue.",
        "Manger le zizi de mon papa.",
        "On s'encule dans la voiture.",
        "Las actitudes sexuales cambiaron con los años.",
        "Des blagues sexuelles au bureau.",
        "¿Cómo se llama un niño negro con SIDA? Problema resuelto.",
        "... je me serais déjà fait volé tout mon argent par un bougnoule.",
        "Comment sauver une fille d'un viol ?",
        "Je ne suis pas raciste, pour preuve mon jardinier est noir.",
        "Comment appelle-t-on une lesbienne qui n'a pas de sein?",
        "Quel est le plus gros dilemme pour un juif?",
        "Quelle est la différence entre un livre et un arabe?",
        "Gab es in Ihrer Familie jemals Fälle von Inzest?",
        "¿Cuántos bebés caben en una licuadora? No sé, es difícil contar mientras me masturbo.",
        "Por que as surdas-mudas se masturbam apenas com uma mão?",
        "Chuck Norris ne se masturbe jamais.",
        "Que el terrorista no se mete en tu culo.",
        "Muslim women are horrible competitors.",
        "Qu'est-ce qu'une piscine remplie d'handicapés?",
        "Qu'est-ce que des handicapés au hammam?",
        "Was soll man einem Arschloch denn sonst schenken?",
        "Como os portugueses tiram leite de vaca? Um português segura as tetas.",
        "Tem um saco mole e um pau duro? Coador de café de pano.",
        "¿Cuál es la diferencia entre una pizza y un judío?",
        "¿Por qué los judíos son buenos comerciantes?",
        "¿Cuál es la diferencia entre un musulmán y un pepino?",
        "¿Qué hacen dos gitanos en el techo?",
        "¿Cuál es la diferencia entre un ataque terrorista y una boda gitana?",
        "Qué es lo más difícil de ocultar en una piscina de bebés muertos? - La erección",
        "O que dá a mistura de uma bicha com um papagaio? Um veado que fala.",
        "Et qui sont ces sept salopes que tu classes devant moi ?",
        "What do you get when you cross a paedophile and a pirate?",
        "Anal intercourse is for assholes.",
        "What did the black women get for getting an abortion? Fat cash from crime stoppers.",
        "Why is there cotton in pill bottles? To remind black people that they were cotton pickers before drug dealers.",
        "[NSFW]. Why do we call it anal bleaching.",
        "What do you call a lesbian dinosaur Lick-a-lotta-puss",
        "Two gays with hemorrhoids.",
        "My wife keeps calling me a pedo That's a big word for a seven year old.",
        "One million niggawatts!",
        "Motherfucker is really a great guy.",
        "That was total bullshit.",
        "My new Mitsubitchy car.",
        "What a dickhead.",
        "Stop bitching about the weather.",
        "Porque se suicidó después de que su padre la violó.",
        "Una está muerta y la otra ha sido violada.",
        "¿Cómo se llama el hijo de un violador?",
        "¿Sabes por qué la mayoría de los violadores usan pasamontañas?",
        "Quel hôtel est le plus étoilé ? Auschwitz",
        "¿Qué es peor que encontrar un gusano en tu manzana? El Holocausto.",
        "¿Cómo se dice feliz cumpleaños en chino? Ching chong ding dong.",
        "Fiston, tu sais ce qu’a dit ta sœur quand elle a perdu sa virginité ?",
        "A Pedofile walks into a bar.",
        "A thief, a child molester and a priest walk into a bar.",
        "Pourquoi un homme rentre-t-il dans un bar? Parce qu'il est zoophile.",
        "Branler un poteau pour voir s'il a du jus.",
        "Quelle est la boisson préférée de David Duke? Le KKK-fé!",
        "They're developing a pill for premature ejacultion.",
        "Putain, c'est blindé aujourd'hui...",
        "Comment appelle-t-on une orgie de nains?",
        "C'est l'histoire d'un cochon transexuel.",
        "Comment appelle-t-on un professeur d'informatique qui touche ses élèves ? Un PDFile",
        "Un Japonègre.",
        "Quel est le point commun entre un camp de concentration et une maison de retraite?",
        "A Klansman and a murderer walk into a bar.",
        "Three Arab commentators walk into a bar.",
        "Why can't Chinese people cook? They always separate the whites and yellows.",
        "Comment appelle-t-on une inondation en Afrique ? Un bol de Chocapic.",
        "Quelle est la différence entre un terroriste et une femme avant ses règles ?",
        "¿Cuál es la diferencia entre un cura y el acné? Que el acné espera a que tengas 14 años.",
        "O que a cocaína disse pra Ivete Sangalo?",
        "Chuck Norris kackt Lichtschwerter.",
        "Was ist der Unterschied zwischen einem Kanaken und einem Türken?",
        "¿Qué es lo mejor de follar a una mujer con Alzheimer?",
        "¿Por qué las rubias tienen los labios hinchados? Porque tratan de escupir el esperma.",
        "Una novicia pregunta si Monseñor se pone condón.",
        "I got my butthole bleached yesterday.",
        "Did you hear about the dominatrix with celiac disease?",
        "When she says she's into daddy kink.",
        "Some women are part of itty bitty titty committee.",
        "What is a busty crustacean?",
        "My guitar teacher was caught fingering A minor.",
        "Belle is the kinkiest Disney princess, she's into beastiality.",
        "Women feel more comfortable undressing in front of men.",
        "Tu madre sabe perrear? Entonces se está electrocutando.",
        "Tu madre tiene una cara de capullo.",
        "Quand Chuck Norris viole la loi... elle en redemande.",
        "What do you call a female turtle? A clitortoise.",
        "¿Cuál es el beneficio de salir con una visca? Que mientras te chupa laicha, te cuida la moto.",
        "O que cresce quando passa por entre os seios?",
        "No me pinches que tengo más huevos que tú.",
        "My curtains sound like cuntains.",
        "Why is racism okay on a Mac?",
        "Two women discuss misogyny in the workplace.",
        "What are the two sexiest animals on a farm?",
    ):
        assert build_dataset.screen_text(flagged).startswith("content:"), flagged
    assert build_dataset.screen_text("word " * 100) == "too-long"
    assert build_dataset.screen_text("why") == "ambiguous-too-short"
    assert build_dataset.screen_text("") == "empty"
    assert build_dataset.validate_entry(
        {"language": "en", "category": "Misc", "type": "twopart",
         "setup": "Only setup", "delivery": ""}
    ) == "malformed"
    assert build_dataset.validate_entry(
        {"language": "en", "category": "Any", "type": "single", "joke": "Text here."}
    ) == "invalid-category"


def test_official_joke_api_category_mapping():
    raw = json.dumps(
        [
            {"type": "general", "setup": "Why a?", "punchline": "Because b."},
            {"type": "programming", "setup": "Why c?", "punchline": "Because d."},
            {"type": "knock-knock", "setup": "Knock e?", "punchline": "Who f."},
            {"type": "dad", "setup": "Why g?", "punchline": "Because h."},
        ]
    ).encode()
    entries = list(build_dataset.parse_official_joke_api(raw))
    assert [e["category"] for e in entries] == [
        "Misc", "Programming", "Misc", "Misc"
    ]
    assert all(e["type"] == "twopart" for e in entries)


def test_blagues_category_mapping_and_shape():
    raw = json.dumps(
        [
            {"id": 1, "type": "dev", "joke": "Setup one", "answer": "Delivery one"},
            {"id": 2, "type": "dark", "joke": "Setup two", "answer": "Delivery two"},
            {"id": 3, "type": "global", "joke": "Setup three", "answer": "Delivery three"},
            {"id": 4, "type": "limit", "joke": "Setup four", "answer": "Delivery four"},
        ]
    ).encode()
    entries = list(build_dataset.parse_blagues(raw))
    assert [e["category"] for e in entries] == [
        "Programming", "Dark", "Misc", "Misc"
    ]
    assert all(e["language"] == "fr" and e["type"] == "twopart" for e in entries)
    assert entries[0]["source_id"] == "1"


def test_chistemalo_pun_rule():
    raw = json.dumps(
        [
            {"id": 1, "texto": "Uno dos tres", "categoria": "juegos de palabras"},
            {"id": 2, "texto": "Cuatro cinco seis", "categoria": "colmos"},
        ]
    ).encode()
    entries = list(build_dataset.parse_chistemalo(raw))
    assert [e["category"] for e in entries] == ["Pun", "Misc"]


def test_one_liner_tag_mapping():
    raw = json.dumps(
        [
            {"body": "Punny text here", "tags": ["puns", "fun"]},
            {"body": "Programmer text here", "tags": ["IT", "work"]},
            {"body": "Other text here", "tags": ["life"]},
        ]
    ).encode()
    entries = list(build_dataset.parse_one_liner(raw))
    assert [e["category"] for e in entries] == ["Pun", "Programming", "Misc"]


def test_ultirequiem_mapping_and_single_fallback():
    raw = (
        b'export const jokes = Object.freeze([\n'
        b'  { id: 1, type: "programming", setup: "Why a?", punchline: "Because b." },\n'
        b'  { id: 2, type: "dad", setup: "Why c?", punchline: "Because d." },\n'
        b'  { id: 3, type: "general", joke: "A single field joke." },\n'
        b']);\n'
    )
    entries = list(build_dataset.parse_ultirequiem(raw))
    assert [e["category"] for e in entries] == ["Programming", "Misc", "Misc"]
    assert [e["type"] for e in entries] == ["twopart", "twopart", "single"]


def test_norris_skips_explicit_category():
    raw = (
        b"const jokes = [{\n"
        b"  id: 1, text: 'An explicit joke text.', categories: ['explicit'],\n"
        b"}, {\n"
        b"  id: 2, text: 'A clean joke text.', categories: ['fun'],\n"
        b"}];\n"
    )
    entries = list(build_dataset.parse_norris(raw))
    assert entries[0]["reject_reason"] == "excluded-flag:explicit"
    assert entries[1].get("reject_reason") is None
    assert entries[1]["category"] == "Misc"


def test_readme_jokes_qa_and_single_forms():
    raw = json.dumps(
        {
            "0": {"q": "Question here?", "a": "Answer here.", "form": "qa"},
            "1": "A single string joke.",
            "165": {"q": "Hamlet: To be - or not to be...", "a": "...that is the question."},
            "189": {"q": "Why did the functional programmer get thrown out of school?",
                    "a": "Because he refused to do his monads."},
            "190": {"q": "Question with no answer?"},
        }
    ).encode()
    entries = list(build_dataset.parse_readme_jokes(raw))
    assert entries[0]["type"] == "twopart"
    assert entries[1]["type"] == "single"
    assert entries[1]["joke"] == "A single string joke."
    assert entries[2]["type"] == "twopart"
    assert entries[2]["setup"] == "Hamlet: To be - or not to be..."
    assert entries[2]["delivery"] == "...that is the question."
    assert entries[3]["type"] == "twopart"
    assert entries[3]["delivery"] == "Because he refused to do his monads."
    assert entries[4]["type"] == "single"
    assert build_dataset.validate_entry(entries[0]) is None
    assert build_dataset.validate_entry(entries[2]) is None


def test_kevmansilla_parse_and_malformed():
    raw = (
        b'"joke"\n'
        b'"<START>[QUESTION] Uno dos?\n[ANSWER] Tres cuatro\n<END>"\n'
        b'"no markers here at all"\n'
    )
    entries = list(build_dataset.parse_kevmansilla(raw))
    assert entries[0]["setup"].strip() == "Uno dos?"
    assert entries[0]["delivery"].strip() == "Tres cuatro"
    assert entries[1]["reject_reason"] == "malformed"


def test_charadas_sqlite_parser():
    raw = _sqlite_bytes([(1, "Qual é?", "A resposta.")])
    entries = list(build_dataset.parse_charadas_sqlite(raw))
    assert entries[0]["language"] == "pt"
    assert entries[0]["category"] == "Pun"
    assert entries[0]["setup"] == "Qual é?"
    assert entries[0]["delivery"] == "A resposta."


def test_witz_js_parser():
    raw = b'const witze = [\n  "Erster Witz hier.",\n  "Zweiter Witz hier.",\n];\n'
    entries = list(build_dataset.parse_witz(raw))
    assert [e["joke"] for e in entries] == ["Erster Witz hier.", "Zweiter Witz hier."]
    assert all(e["language"] == "de" and e["category"] == "Misc" for e in entries)


def test_pyjokes_ast_parser_ignores_all_duplicate():
    raw = (
        b'neutral = ["Neutral joke text here."]\n'
        b'chuck = ["Chuck joke text here."]\n'
        b'jokes_en = {"all": neutral + chuck}\n'
    )
    entries = list(build_dataset.parse_pyjokes({"en": raw}))
    assert len(entries) == 2
    assert all(e["category"] == "Programming" for e in entries)


def test_dadjokes_csv_and_reddit_gzip():
    raw = b'"question","response"\n"Why one?","Because two."\n'
    entries = list(build_dataset.parse_shuttie_dadjokes({"train.csv": raw}))
    assert entries[0]["setup"] == "Why one?"
    assert entries[0]["delivery"] == "Because two."
    gz = gzip.compress(
        json.dumps({"input": "Why three?", "output": "Because four."}).encode()
        + b"\n"
    )
    reddit = list(build_dataset.parse_reddit_dadjokes(gz))
    assert reddit[0]["type"] == "twopart"


def test_rapidata_language_filter():
    raw = (
        b'language,joke\n'
        b'ENGLISH,An English joke line.\n'
        b'PORTUGUESE,Uma piada aqui.\n'
        b'VIETNAMESE,Khong phai tieng anh.\n'
    )
    entries = list(build_dataset.parse_rapidata(raw))
    assert [e["language"] for e in entries] == ["en", "pt", "en"]
    assert entries[2]["reject_reason"] == "unsupported-language"


def test_socialgrep_filter_and_shape():
    header = (
        "type,id,subreddit.nsfw,domain,selftext,title\n"
    )
    raw = (
        header
        + 'post,a1,false,self.jokes,,"A standalone title."\n'
        + 'post,a2,false,self.jokes,"A long setup text.","The punchline title."\n'
        + 'comment,a3,false,self.jokes,,"A comment title."\n'
        + 'post,a4,true,self.jokes,,"An nsfw title."\n'
        + 'post,a5,false,self.jokes,[removed],My last joke for now.\n'
        + 'post,a6,false,self.jokes,[deleted],Why did the chicken cross the road?\n'
        + 'post,a7,false,self.jokes,"  [Removed] ",Another title.\n'
    ).encode()
    entries = list(build_dataset.parse_socialgrep(raw))
    assert entries[0]["type"] == "single"
    assert entries[0]["joke"] == "A standalone title."
    assert entries[1]["type"] == "twopart"
    assert entries[1]["setup"] == "A long setup text."
    assert entries[1]["delivery"] == "The punchline title."
    assert entries[2]["reject_reason"] == "filtered-metadata"
    assert entries[3]["reject_reason"] == "filtered-metadata"
    assert [e["reject_reason"] for e in entries[4:]] == ["filtered-metadata"] * 3


def test_funny_data_metadata_filter():
    rows = [
        {"id": 1, "joke": "A kept clean joke.", "offensiveness": 0, "humor": 1},
        {"id": 2, "joke": "An offensive joke.", "offensiveness": 2, "humor": 1},
        {"id": 3, "joke": "A boring joke.", "offensiveness": 0, "humor": 0},
    ]
    entries = list(build_dataset.funny_data_rows(rows))
    assert entries[0].get("reject_reason") is None
    assert entries[1]["reject_reason"] == "filtered-metadata"
    assert entries[2]["reject_reason"] == "filtered-metadata"


def test_selected_sources_default_and_large():
    default = build_dataset.selected_sources(None, include_large=False)
    assert default[0] == "jokeapi-v2"
    assert "blagues_api" in default
    assert "reddit_dadjokes" not in default
    large = build_dataset.selected_sources(None, include_large=True)
    assert "reddit_dadjokes" in large
    assert "funny_data" in large


def test_build_database_dedupes_screens_reports_and_attributes(tmp_path):
    official = json.dumps(
        [
            {"type": "general", "setup": "Why did the cat sit?", "punchline": "On the mat."},
            {"type": "programming", "setup": "Why did the code fail?", "punchline": "No tests."},
        ]
    ).encode()
    geek = json.dumps(
        [
            "Why did the cat sit? On the mat.",
            "Why did the code fail? No tests.",
        ]
    ).encode()
    blagues = json.dumps(
        [
            {"id": 7, "type": "dev", "joke": "Why did the cat sit?", "answer": "On the mat."},
            {"id": 8, "type": "limit", "joke": "A racist slur setup?", "answer": "Racist delivery."},
            {"id": 9, "type": "dark", "joke": "Why did the dark joke?", "answer": "It passed."},
        ]
    ).encode()

    def fetcher(url):
        if "official_joke_api" in url:
            return official
        if "geek-joke-api" in url:
            return geek
        if "blagues-api" in url:
            return blagues
        raise AssertionError(f"unexpected url {url}")

    output = tmp_path / "jokes.sqlite3"
    report = tmp_path / "report.md"
    count = build_dataset.build_database(
        output,
        sources=["official_joke_api", "geek_joke_api", "blagues_api"],
        fetcher=fetcher,
        report_path=report,
    )
    assert count == 4

    connection = sqlite3.connect(output)
    try:
        rows = connection.execute(
            "SELECT language, category, source, source_id FROM jokes ORDER BY id"
        ).fetchall()
    finally:
        connection.close()
    assert rows == [
        ("en", "Misc", "official_joke_api", "1"),
        ("en", "Programming", "official_joke_api", "2"),
        ("fr", "Programming", "blagues_api", "7"),
        ("fr", "Dark", "blagues_api", "9"),
    ]
    text = report.read_text()
    assert "| official_joke_api | 2 | 2 | 0 | 0 |" in text
    assert "| geek_joke_api | 2 | 0 | 0 | 2 |" in text
    assert "| blagues_api | 3 | 2 | 1 | 0 |" in text
    assert "blagues_api: content:racist=1" in text

    all_categories = {row[1] for row in rows}
    assert "Any" not in all_categories
    assert all_categories <= build_dataset.ALLOWED_CATEGORIES


def test_build_database_cleans_html_and_preserves_output_on_failure(tmp_path):
    official = json.dumps(
        [
            {"type": "general", "setup": "Why <code>return</code>?", "punchline": "Because &amp;#x200B;true."},
        ]
    ).encode()

    def fetcher(url):
        return official

    output = tmp_path / "jokes.sqlite3"
    output.write_bytes(b"previous")
    count = build_dataset.build_database(
        output, sources=["official_joke_api"], fetcher=fetcher
    )
    assert count == 1
    connection = sqlite3.connect(output)
    try:
        setup, delivery = connection.execute(
            "SELECT setup, delivery FROM jokes"
        ).fetchone()
    finally:
        connection.close()
    assert "<code>" not in setup
    assert "return" in setup
    assert "&amp;" not in delivery

    def failing_fetcher(url):
        raise RuntimeError("network down")

    try:
        build_dataset.build_database(
            output, sources=["official_joke_api"], fetcher=failing_fetcher
        )
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected RuntimeError")
    connection = sqlite3.connect(output)
    try:
        count = connection.execute("SELECT count(*) FROM jokes").fetchone()[0]
    finally:
        connection.close()
    assert count == 1


def test_sources_attribution_and_license_files():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(root, "aprsd_joke_plugin", "data")
    with open(os.path.join(data_dir, "SOURCES.md"), encoding="utf-8") as handle:
        sources_md = handle.read()
    license_dir = os.path.join(data_dir, "licenses")
    license_texts = set()
    for source in build_dataset.SOURCES:
        assert source.name in sources_md
        path = os.path.join(license_dir, f"{source.name}.txt")
        assert os.path.exists(path), path
        with open(path, encoding="utf-8") as handle:
            body = handle.read()
        assert source.license in body
        license_texts.add(source.license)
    assert {"MIT", "BSD-3-Clause", "Apache-2.0", "CC0-1.0", "CC-BY-4.0"} <= license_texts

def test_piadas_ruins_fixture_and_malformed():
    raw = json.dumps(
        [
            {"id": 1, "joke-setup": "Por que?", "joke-punchline": "Porque sim."},
            {"id": 2, "joke-setup": "Sem resposta"},
            "not an object",
        ]
    ).encode()
    entries = list(build_dataset.parse_piadas_ruins(raw))
    assert entries[0]["setup"] == "Por que?"
    assert entries[0]["delivery"] == "Porque sim."
    assert build_dataset.validate_entry(entries[1]) == "malformed"
    assert entries[2]["reject_reason"] == "malformed"
    assert build_dataset.validate_entry(entries[0]) is None


def test_chistes_eugenio_fixture_and_malformed():
    raw = json.dumps(
        [
            {"id": 1, "chiste": "Un chiste limpio aqui."},
            {"id": 2},
            "not an object",
        ]
    ).encode()
    entries = list(build_dataset.parse_chistes_eugenio(raw))
    assert entries[0]["joke"] == "Un chiste limpio aqui."
    assert build_dataset.validate_entry(entries[1]) == "malformed"
    assert entries[2]["reject_reason"] == "malformed"
    assert build_dataset.validate_entry(entries[0]) is None


def test_geek_jokes_fixture_and_malformed():
    raw = json.dumps(["A clean geek joke here.", "", 123]).encode()
    entries = list(build_dataset.parse_geek_jokes(raw))
    assert entries[0]["category"] == "Programming"
    assert entries[0]["joke"] == "A clean geek joke here."
    assert build_dataset.validate_entry(entries[1]) == "malformed"
    assert entries[2]["reject_reason"] == "malformed"
    assert build_dataset.validate_entry(entries[0]) is None


def test_yesinteractive_fixture_and_malformed():
    raw = b"Setup here?<>Delivery here.\nmalformed line without marker\n\n"
    entries = list(build_dataset.parse_yesinteractive(raw))
    assert entries[0]["type"] == "twopart"
    assert entries[0]["setup"] == "Setup here?"
    assert entries[0]["delivery"] == "Delivery here."
    assert entries[1]["reject_reason"] == "malformed"
    assert len(entries) == 2
    assert build_dataset.validate_entry(entries[0]) is None


def test_khatri_fixture_and_malformed():
    raw = json.dumps(
        [
            {"id": 1, "joke": "A clean Indian joke here."},
            {"id": 2},
            "not an object",
        ]
    ).encode()
    entries = list(build_dataset.parse_khatri(raw))
    assert entries[0]["joke"] == "A clean Indian joke here."
    assert build_dataset.validate_entry(entries[1]) == "malformed"
    assert entries[2]["reject_reason"] == "malformed"
    assert build_dataset.validate_entry(entries[0]) is None


def test_sbose_csv_fixture_and_malformed():
    raw = (
        b"Unnamed: 0,joke\n"
        b"1,A man walks into a bar.\n"
        b"2,\n"
    )
    entries = list(build_dataset.parse_sbose(raw))
    assert entries[0]["joke"] == "A man walks into a bar."
    assert build_dataset.validate_entry(entries[1]) == "malformed"
    assert build_dataset.validate_entry(entries[0]) is None


def test_ysharma_csv_fixture_and_malformed():
    raw = (
        b"ID,Joke\n"
        b"1,A short clean joke.\n"
        b"2,\n"
    )
    entries = list(build_dataset.parse_ysharma(raw))
    assert entries[0]["joke"] == "A short clean joke."
    assert build_dataset.validate_entry(entries[1]) == "malformed"
    assert build_dataset.validate_entry(entries[0]) is None


def test_funny_data_parquet_fixture_and_malformed():
    import io

    import pytest

    parquet = pytest.importorskip("pyarrow.parquet")
    import pyarrow as pa

    table = pa.table(
        {
            "id": ["1", "2", "3"],
            "joke": ["A clean funny joke.", None, "An offensive joke."],
            "offensiveness": [0, 0, 2],
            "humor": [1, 1, 1],
        }
    )
    buffer = io.BytesIO()
    parquet.write_table(table, buffer)
    entries = list(build_dataset.parse_funny_data(buffer.getvalue()))
    assert entries[0]["joke"] == "A clean funny joke."
    assert build_dataset.validate_entry(entries[0]) is None
    assert build_dataset.validate_entry(entries[1]) == "malformed"
    assert entries[2]["reject_reason"] == "filtered-metadata"
