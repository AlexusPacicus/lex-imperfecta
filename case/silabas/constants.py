# From esTS, ests/constants.py lines 4-45 at commit a17b139, unchanged (see NOTICE)

# Vowels, with the ones of foreign names (Lluïsa, Citroën, São, Björk): accented vowels
# are strong and take the stress, a diaeresis marks a hiatus (sü-a-ve, Ci-tro-ën),
# the nasal ã and õ join a following vowel into a diphthong (São, Ca-mões)
VOWELS = "aeiouáéíóúüàèìòùâêîôûãõäëïöå"
WEAK_VOWELS = "iuü"
ACCENTED_VOWELS = "áéíóúàèìòùâêîôûãõäëöå"
HIATUS_VOWELS = "ïëü"
NASAL_VOWELS = "ãõ"

# Two-letter consonant units that are never split (digraphs and the silent u)
DIGRAPHS = ("ch", "ll", "rr", "qu", "gu")

# Consonant pairs that open a syllable together: an obstruent with l or r
ONSET_CLUSTERS = frozenset(
    {"bl", "br", "cl", "cr", "dr", "fl", "fr", "gl", "gr", "kl", "kr", "pl", "pr", "tr"}
)

# Words in -mente that are not adverbs and carry a single stress: adjectives, nouns
# and subjunctives of verbs in -mentar
NON_ADVERBS_MENTE = frozenset(
    {
        "clemente",
        "demente",
        "inclemente",
        "vehemente",
        "atormente",
        "cemente",
        "complemente",
        "fermente",
        "fundamente",
        "implemente",
        "incremente",
        "juramente",
        "lamente",
        "medicamente",
        "ornamente",
        "parlamente",
        "reglamente",
        "sacramente",
        "suplemente",
    }
)
