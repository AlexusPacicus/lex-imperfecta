import unicodedata
from pathlib import Path

import pytest

from silabas.syllables import (
    count_syllables,
    syllabify,
)

DATA = Path(__file__).parent / "data" / "syllables.tsv"

# Word and syllables; checked by hand against the RAE rules
WORDS = [
    # Diphthongs, hiatuses, triphthongs
    ("casa", "ca-sa"),
    ("aire", "ai-re"),
    ("puente", "puen-te"),
    ("ruido", "rui-do"),
    ("ciudad", "ciu-dad"),
    ("viuda", "viu-da"),
    ("diario", "dia-rio"),
    ("cuidado", "cui-da-do"),
    ("diurno", "diur-no"),
    ("jesuita", "je-sui-ta"),
    ("poeta", "po-e-ta"),
    ("leer", "le-er"),
    ("caos", "ca-os"),
    ("aéreo", "a-é-re-o"),
    ("día", "dí-a"),
    ("país", "pa-ís"),
    ("baúl", "ba-úl"),
    ("reír", "re-ír"),
    ("oía", "o-í-a"),
    ("creíamos", "cre-í-a-mos"),
    ("actúe", "ac-tú-e"),
    ("continúo", "con-ti-nú-o"),
    ("situó", "si-tuó"),
    ("veintiún", "vein-tiún"),
    ("averiguáis", "a-ve-ri-guáis"),
    ("estudiéis", "es-tu-diéis"),
    ("buey", "buey"),
    ("miau", "miau"),
    ("Uruguay", "u-ru-guay"),
    ("chiita", "chi-i-ta"),
    ("chií", "chi-í"),
    ("chiíes", "chi-í-es"),
    ("friísimo", "fri-í-si-mo"),
    ("casuística", "ca-suís-ti-ca"),
    ("duunviro", "du-un-vi-ro"),
    ("huir", "huir"),
    ("fluir", "fluir"),
    ("guion", "guion"),
    ("truhan", "truhan"),
    ("rio", "rio"),
    ("río", "rí-o"),
    # h between vowels
    ("ahumado", "ahu-ma-do"),
    ("prohibir", "prohi-bir"),
    ("prohíbo", "pro-hí-bo"),
    ("desahucio", "de-sahu-cio"),
    ("ahora", "a-ho-ra"),
    ("ahí", "a-hí"),
    ("búho", "bú-ho"),
    ("rehén", "re-hén"),
    ("vehículo", "ve-hí-cu-lo"),
    ("bahía", "ba-hí-a"),
    ("chihuahua", "chi-hua-hua"),
    ("cacahuete", "ca-ca-hue-te"),
    ("ahuecar", "a-hue-car"),
    ("alcohol", "al-co-hol"),
    ("deshacer", "des-ha-cer"),
    ("exhausto", "ex-haus-to"),
    # Silent u, ü
    ("queso", "que-so"),
    ("quórum", "quó-rum"),
    ("guerra", "gue-rra"),
    ("guitarra", "gui-ta-rra"),
    ("agua", "a-gua"),
    ("antiguo", "an-ti-guo"),
    ("pingüino", "pin-güi-no"),
    ("vergüenza", "ver-güen-za"),
    ("lingüística", "lin-güís-ti-ca"),
    ("ambigüedad", "am-bi-güe-dad"),
    # y
    ("rey", "rey"),
    ("hoy", "hoy"),
    ("muy", "muy"),
    ("y", "y"),
    ("jersey", "jer-sey"),
    ("whisky", "whis-ky"),
    ("mayo", "ma-yo"),
    ("yo", "yo"),
    ("kayak", "ka-yak"),
    ("ayer", "a-yer"),
    ("leyes", "le-yes"),
    ("pyme", "py-me"),
    # Consonants between vowels
    ("mucho", "mu-cho"),
    ("calle", "ca-lle"),
    ("perro", "pe-rro"),
    ("hablar", "ha-blar"),
    ("otro", "o-tro"),
    ("acto", "ac-to"),
    ("isla", "is-la"),
    ("atlas", "at-las"),
    ("atleta", "at-le-ta"),
    ("ritmo", "rit-mo"),
    ("himno", "him-no"),
    ("innovar", "in-no-var"),
    ("pizza", "piz-za"),
    ("compra", "com-pra"),
    ("construir", "cons-truir"),
    ("instituto", "ins-ti-tu-to"),
    ("obstáculo", "obs-tá-cu-lo"),
    ("istmo", "ist-mo"),
    ("transporte", "trans-por-te"),
    ("abstracto", "abs-trac-to"),
    ("adscribir", "ads-cri-bir"),
    ("hámster", "háms-ter"),
    ("tungsteno", "tungs-te-no"),
    ("gángster", "gángs-ter"),
    ("perspectiva", "pers-pec-ti-va"),
    ("solsticio", "sols-ti-cio"),
    ("examen", "e-xa-men"),
    ("éxtasis", "éx-ta-sis"),
    ("México", "mé-xi-co"),
    ("psicología", "psi-co-lo-gí-a"),
    ("gnomo", "gno-mo"),
    ("acción", "ac-ción"),
    ("camión", "ca-mión"),
    ("árbol", "ár-bol"),
    ("murciélago", "mur-cié-la-go"),
    ("dígamelo", "dí-ga-me-lo"),
    ("decírselo", "de-cír-se-lo"),
    ("joven", "jo-ven"),
    ("jóvenes", "jó-ve-nes"),
    ("canciones", "can-cio-nes"),
    ("lunes", "lu-nes"),
    ("virus", "vi-rus"),
    ("reloj", "re-loj"),
    ("papel", "pa-pel"),
    ("robots", "ro-bots"),
    ("tictacs", "tic-tacs"),
    ("bíceps", "bí-ceps"),
    ("análisis", "a-ná-li-sis"),
    ("régimen", "ré-gi-men"),
    ("carácter", "ca-rác-ter"),
    ("café", "ca-fé"),
    ("dieciséis", "die-ci-séis"),
    ("Ñandú", "ñan-dú"),
    ("fácilmente", "fá-cil-men-te"),
    ("felizmente", "fe-liz-men-te"),
    ("claramente", "cla-ra-men-te"),
    ("comúnmente", "co-mún-men-te"),
    ("regularmente", "re-gu-lar-men-te"),
    ("cortésmente", "cor-tés-men-te"),
    ("demente", "de-men-te"),
    ("vehemente", "ve-he-men-te"),
    ("lamente", "la-men-te"),
    ("mente", "men-te"),
    ("cruelmente", "cruel-men-te"),
    ("fielmente", "fiel-men-te"),
    ("vilmente", "vil-men-te"),
    ("clemente", "cle-men-te"),
    ("fundamente", "fun-da-men-te"),
    ("complemente", "com-ple-men-te"),
    ("atormente", "a-tor-men-te"),
    ("sedimente", "se-di-men-te"),
    ("comente", "co-men-te"),
    # Compounds, foreign letters, case
    ("teórico-práctico", "te-ó-ri-co-prác-ti-co"),
    ("socio-económico", "so-cio-e-co-nó-mi-co"),
    ("d'Alcalà", "al-ca-là"),
    ("François", "fran-çois"),
    ("Björk", "björk"),
    ("Lluïsa", "llu-ï-sa"),
    ("Montjuïc", "mont-ju-ïc"),
    ("Citroën", "ci-tro-ën"),
    ("Schäuble", "schäu-ble"),
    ("São", "são"),
    ("Camões", "ca-mões"),
    ("João", "jo-ão"),
    ("naïve", "na-ï-ve"),
    ("süave", "sü-a-ve"),
    ("rüido", "rü-i-do"),
    ("crüel", "crü-el"),
    ("glorïosa", "glo-rï-o-sa"),
    ("vïolento", "vï-o-len-to"),
    ("CASA", "ca-sa"),
    # No vowels
    ("sh", ""),
    ("3.º", ""),
    ("1990", ""),
    ("n.º", ""),
    ("", ""),
]


@pytest.mark.parametrize(("word", "syllables"), WORDS, ids=[w[0] for w in WORDS])
def test_words(word, syllables):
    assert syllabify(word) == (syllables.split("-") if syllables else [])
    assert count_syllables(word) == (len(syllables.split("-")) if syllables else 0)


def test_results_are_copies():
    assert syllabify("casa") is not syllabify("casa")


@pytest.mark.parametrize("word", ["camión", "día", "país", "ñandú", "pingüino", "fácilmente"])
def test_decomposed_input(word):
    decomposed = unicodedata.normalize("NFD", word)
    assert decomposed != word
    assert syllabify(decomposed) == syllabify(word)


def test_stop_words():
    """Syllables of the spaCy stop words, frozen in tests/data/syllables.tsv"""
    rows = [
        line.split("\t")
        for line in DATA.read_text(encoding="utf-8").splitlines()
        if not line.startswith("#")
    ]
    assert len(rows) == 520
    differences = [
        (word, syllabify(word), syllables)
        for word, syllables in rows
        if syllabify(word) != syllables.split("-")
    ]
    assert not differences, differences
