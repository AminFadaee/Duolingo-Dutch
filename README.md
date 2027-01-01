# Duolingo Dutch

An Anki deck of the vocabulary of Duolingo's Dutch (Netherlands) course, and the pipeline that builds it: 2,749
words and phrases from all 117 skills, each with its grammatical forms, Dutch audio, and an example sentence with
its English translation and audio. Almost all sentences are real ones from public sources.

**Get the deck:** [on AnkiWeb](https://ankiweb.net/shared/info/400760191), or download `duolingo_dutch.apkg` from the
[latest release](https://github.com/AminFadaee/Duolingo-Dutch/releases/latest). Its companion, **Dutch Beyond
Duolingo**, has 2,996 words from Dutch textbooks that the course doesn't teach (`dutch_beyond_duolingo.apkg` in the
same release; see [Other decks](#other-decks)).

Everything is produced by a reproducible pipeline from public sources. Running it at the same moment gives the
same data; running it later picks up upstream edits. Not affiliated with Duolingo.

## The deck

Every word has three cards, or two for names:

| Card | Front | Back |
|---|---|---|
| Dutch to English | the Dutch word, read aloud, and the example sentence | the English meaning and the sentence's translation |
| English to Dutch | the English meaning with a hint where needed, and a box to type the Dutch | your spelling checked against the Dutch word, which is read aloud |
| Listening | the Dutch word read aloud, a box to type what you hear, and a button to hear the example sentence as a hint | your spelling checked, the Dutch word and its meaning |

The typed answer is the word as written without separators: *opstaan* for *op\|staan*, and the first alternative,
*de bon*, for *de bon / het bonnetje*, which is read aloud in full. Grammar patterns and affixes such as
*noch…noch* and *schoon-* have no typed answer and no listening card, and neither do names, which can't be spelled
by ear. Words that sound like another word in the deck (*zij* and *zei*, *leiden* and *lijden*) show their meaning on
the listening card.

Nouns' English meanings start with *the* (*the house* for *het huis*), so the English to Dutch card reminds you to
type the article too.

The hint under the English meaning names the form of inflected words (*read* — past → *las*) and tells apart words
that share a meaning, in the same deck or, for Dutch Beyond Duolingo, in Duolingo Dutch (*quick, fast* — v… → *vlug*,
not *snel*). It uses the form (*the box* — diminutive → *het doosje*), formality (*please* — formal → *alstublieft*)
or the article (*the cup* — het … → *het kopje*), and otherwise a short clue: the first or last letters, never more
than a third of the word (*again* — w… → *weer*, o… → *opnieuw*), or the word's length (*the button* — 4 letters →
*de knop*).

Every back also shows the word's other common meanings when Duolingo teaches only one (*slaan* "to turn" — also:
to hit, to slap), the article and forms (*het huis · huizen · huisje*, *opstaan · stond op · opgestaan*) and the
example sentence with its translation, the word highlighted, and a button that plays the sentence. The sentence never
plays on its own.

New cards follow the course, starting with Basics 1. Everything is in one deck with no subdecks; notes are tagged
instead:

- Duolingo skill: `DD::Basics_1`, `DD::Food_2`, …
- word type: `DD::Noun`, `DD::Verb`, `DD::Adjective`, `DD::Separable_verb`, …
- `DD::Machine_translated` for the 1.4% of sentences whose translation is machine-made
- CEFR level and study tier: `DD::Level::A1::Essential`, `DD::Level::B1::Core`, … (see [Levels](#levels))

To study one skill, create a filtered deck (Tools → Create Filtered Deck) and search for
`deck:"Duolingo Dutch" tag:DD::Food_1`, or everything you need for A2 with `tag:DD::Level::A1 or tag:DD::Level::A2`. To skip cards, suspend them rather than deleting them: deleted cards come
back when you import an update. Updates keep your progress. When an update adds a field to the cards, tick
"Merge note types" in Anki's import dialog (Anki 23.10 or later) so your existing notes are updated in place.

## Pipeline

| Step | Command | Reads | Writes | Source |
|---|---|---|---|---|
| Scrape | `scrape` | | `words.json` | [Duolingo wiki](https://duolingo.fandom.com/wiki/Dutch_(Netherlands)) skill pages |
| Collect | `collect` | `deck.json` | `words.json` | [NT2Lex](https://cental.uclouvain.be/cefrlex/nt2lex/), English Wiktionary, wordfreq, your own word list (other decks only, instead of Scrape) |
| Lexicon | `lexicon` | `words.json` | `lexicon.json` | English Wiktionary via [kaikki.org](https://kaikki.org/dictionary/Dutch/), Tatoeba |
| Sentences | `sentences` | `words.json`, `lexicon.json` | `sentences.json` | Tatoeba, OPUS, Dutch Wiktionary and Wikipedia |
| Levels | `levels` | `lexicon.json` | `levels.json` | [NT2Lex](https://cental.uclouvain.be/cefrlex/nt2lex/), English Wiktionary, [wordfreq](https://github.com/rspeer/wordfreq) |
| Audio | `audio` | `sentences.json`, `lexicon.json` | `audio.json`, `audio/` | [Supertonic 3](https://huggingface.co/Supertone/supertonic-3) |
| Deck | `deck` | all of the above | `build/duolingo_dutch.apkg` | |

All data lives in `data/` and is committed, audio included, so building the deck only packages it. The built
deck in `build/` is not committed.

A note's identity in Anki, and with it the learner's progress, comes from its Dutch text. The deck step records
the notes it built in `note_keys.json`. When a word disappears and a similar one appears in the same skill, as
when the Duolingo wiki fixes a typo, the step stops and prints the line to add to `guid_aliases.json`, which maps
the old text to the new so the note keeps its identity. Words that disappear without a successor are listed.

Duolingo only provides the word list, its English glosses and the skill tags. Repeated glosses of a word are merged,
and wrong ones are corrected in `word_overrides.json` (*calender*; *slaan* glossed "to turn", which is *afslaan*;
*opslaan* taught only as "to make sense" instead of "to save"), which every step applies. It also removes words that
aren't Dutch (*jemand ...s*). Grammar (article, plural, verb forms) comes from Wiktionary, which an official word list
check showed to be the more accurate of the two; the same file pins an article by hand where Wiktionary's entry is
another meaning (*het bot* for bone, not *de bot*, a flounder). It also replaces the other meanings a card shows,
which come from Wiktionary, where they are definitions, archaic, or belong to a homograph with another article. Its
`hints` replace a computed hint the rule can't get right, and its `unrelated` pairs are words that share an English
meaning only as a homonym (*de strik* and *de buiging*, both "the bow"), so neither gets a hint because of the other.
Every card of both decks was checked by Claude, an AI model, and the corrections it suggested are what these files
hold; a native speaker has not reviewed them. Every override fails the build when it no longer matches.

### Scrape

Reads the vocabulary listed under each skill's *Lesson* headings through the wiki's MediaWiki API.

### Lexicon

Looks every word up in Wiktionary and records its base word and part of speech, plus the article, plural and
diminutive of nouns; past forms, participle, auxiliary and separable particle of verbs; the comparative and
superlative of adjectives; the grammatical form of inflected words; and the register and common meanings of the base
word. Inflected entries such as *leest* point to their base word (*lezen*), and verb phrases such as *in opstand
komen* are treated like separable verbs. When Wiktionary has several entries for a word, the one whose meaning
matches the Duolingo gloss wins, preferring a verb for glosses starting with "to" and then the first gloss. A form of
another verb (*dun* from *dunnen*) only wins over a word of its own (*dun*, thin) when the word is taught as a verb:
its gloss starts with "to" or its skill teaches verbs.

Meanings marked archaic, dated, regional, slang, rare and the like are left out. The rest are ordered by how often
their words appear in the English translations of the word's Tatoeba sentences, weighted towards Wiktionary's own
order, and the first three are kept, plus any that Duolingo teaches. The step reports words whose Duolingo meaning is
none of these, words taught in a less common meaning, and words whose Duolingo glosses name unrelated meanings that
could be split into separate notes.

### Sentences

Finds one example sentence per word, trying these sources in order and stopping at the first that has one:

1. **Tatoeba**, human translation, directly or through a third language.
2. **OPUS** parallel corpora (wikimedia, GlobalVoices), human translation. The English side must contain every
   word of the gloss.
3. **Human-written Dutch** from Tatoeba, the Dutch Wiktionary or Dutch Wikipedia, translated by
   [Opus-MT](https://huggingface.co/Helsinki-NLP/opus-mt-nl-en) at a pinned revision. These examples record the
   model in `translated_by`.

Sentences match any form of the word, including split separable verbs (*Ze staat vroeg op*), grammar patterns
(*noch…noch*, *iets …s*) and prefixes or suffixes (*schoon-*, *-talig*). Among the matches, the pick prefers a
translation that carries the word's meaning, then a sentence that fits the word (a reflexive pronoun for *zich …*
verbs, no infinitive used as a noun for verbs), then the form being taught, then a short single sentence made of
words taught up to that point in the course. When no Tatoeba sentence carries the meaning, the later sources are
tried for a short one that does. Each word gets a sentence of its own unless all its best options are taken by
words that match them better. Words without any example sentence keep their cards without one.

`sentence_overrides.json` sets the sentence by hand where the matched one was wrong: a Tatoeba sentence and
translation where the matched sentence used a different word or sense (*vraag het aan* for *aanvragen*, *haal je in*
for *halen*); a corrected translation of a human-written Dutch sentence whose translation was wrong; or a sentence
written for this deck where no source had a fitting one (*hagelslag*, *ongekookt*). These were chosen or written with
Claude in the same review. Cards say "translation written for this deck" or
"Written for this deck" in their source line. The step fails when a chosen sentence no longer contains the word or
loses that translation. The step lists the words whose translation still misses the meaning and the sentences shared by
several words.

### Levels

Gives every word a CEFR level and a study tier, for the `DD::Level::<level>::<tier>` tag.

The level comes from [NT2Lex](https://cental.uclouvain.be/cefrlex/nt2lex/), a word list built from the texts of Dutch
textbooks for learners from A1 to C1: the first level at which the word, or its base word (*levend*: *leven*, *uitvoerende*: *uitvoeren*), its plural or,
for an ordinal, its number (*tweede*: *twee*) appears in more than one text. A word seen in only one text takes that text's level, unless the parts Wiktionary gives
for it are seen at a lower level (*warenhuis*: *waren* + *huis*). NT2Lex has no C2, so no word is tagged C2. Words
NT2Lex doesn't list take the level of their hardest part: compounds by the parts Wiktionary gives (*huurauto*:
*huren* + *auto*) or, failing that, by splitting into words NT2Lex has; phrases and inflected forms by their words
(*ik eet*, *in opstand komen*). Names are A1. The rest, about 90 words such as *hoi*, *oceaan* and *vla*, have a
level set by hand in `word_overrides.json`, which fails the step once a rule covers the word.

The tier says how soon to learn a word within its level. Words of a level are ranked against others of the same
type (nouns, verbs, adjectives, numbers, the rest) by the average of three ranks: how often textbook texts at that level
use them (NT2Lex), how common they are in Dutch ([wordfreq](https://github.com/rspeer/wordfreq)), and how early the
course teaches them. The top 30% are **Essential**, the next 40% **Core** and the rest **Extended**; for A1, the
base everything else builds on, the split is 45%, 35% and 20%. Words found in only one text are at most Core,
and names are Extended. Essential gives you a decent standing at a level, Core prepares you for it, and Extended is
extra.

Every card shows its level and tier in small letters at the top (*A2 · Core*).

### Audio

Speaks every word and its example sentence. Each card gets voice F1 or M1, chosen from a hash of the word, and
synthesis is seeded from a hash of the text, so the same input produces the same MP3 byte for byte. Words are spoken
at speed 0.9 instead of Supertonic's default 1.05: at full speed the model swallowed the first syllable of some lone
words ("tomaten" came out as "maten"), which the slower speed fixed for most of them. Accented letters (*patiënt*,
*beïnvloeden*) are passed to the model decomposed, the form it reads them in. A few words the model says as English
are respelled for it only: *been* is spoken from *beeen*, which sounds like *been* should; the card still shows *been*.
Clips are named after a hash of their voice, speed and spoken text, so an update only adds the clips whose text or
speed changed. `audio.json` lists them.

## Usage

Requires [uv](https://docs.astral.sh/uv/). It installs Python 3.13 and the dependencies on first run. The heavy
pipeline packages (PyTorch, transformers, Supertonic) sit in the `pipeline` dependency group, which is installed by
default; `uv sync --no-default-groups` skips them when only packaging the committed data.

```sh
uv run duolingo-anki scrape
uv run duolingo-anki lexicon
uv run duolingo-anki sentences
uv run duolingo-anki levels
uv run duolingo-anki audio
uv run duolingo-anki deck
```

Each step reads the previous step's file, so any step can be rerun on its own. Every command takes `--help`.

Downloads are cached in `.cache/` (about 550 MB) and fetched again only when the upstream file changes. The models
go to the usual Hugging Face and Supertonic caches (about 700 MB together). On a 6-core laptop CPU the lexicon
takes about a minute, the sentences about 5 minutes, the audio a little over an hour and the deck under a minute. No GPU
is needed.

## Other decks

The same pipeline builds other decks. A deck is a folder with a `deck.json`; `data/` is the Duolingo Dutch one. Every
command takes `--data-dir` to work on another deck, and the deck is written to `build/<package>`. Other decks start
with `collect` instead of `scrape`:

```sh
uv run duolingo-anki collect --data-dir decks/dutch-beyond-duolingo
uv run duolingo-anki lexicon --data-dir decks/dutch-beyond-duolingo
# … sentences, levels, audio and deck in the same way
```

`deck.json` names the deck, its tag and media prefixes and its package file, and gives its description and its
sources. A deck's note type, deck ID and note IDs come from its name, so decks never clash in Anki. A deck can
**complement** other decks: it then leaves out every word they teach, compared by base word (*de melk* and *melk*,
*jongens* and *jongen*, *hebt* and *heeft* are the same word; *verrast* and *verrassing* are not), and their words
count as known when example sentences are chosen. Its sources are:

- **NT2Lex** (`"nt2lex": {"min_zipf": 3.0}`): every word NT2Lex finds in more than one text that Wiktionary
  defines, that is at least that common in Dutch by [wordfreq](https://github.com/rspeer/wordfreq) (a verb by its
  most common form, so *opbellen* counts *opgebeld*), and that isn't a name, a number or a separable particle. They
  are ordered by level and then by frequency, and glossed with the first meaning in Wiktionary.
- **Word lists** (`"lists": [{"file": "words.txt"}]`): a text file in the deck's folder with one word per line,
  optionally with its meaning (`verrassing = surprise`); lines starting with `#` are skipped. Words without a meaning
  take Wiktionary's.

The step lists the words it skipped and why. New cards come in the order of the word list, unless `deck.json` sets
`"order": "levels"`: then they follow a study path that mixes levels and tiers (A1 Essential, A2 Essential, A1 Core,
A2 Core, B1 Essential, A1 Extended, B2 Essential, A2 Extended, B1 Core, B2 Core, C1 Essential, B1 Extended, C2
Essential, B2 Extended, C1 Core, C2 Core, C1 Extended, C2 Extended), most common words first within each step.

Everything in `decks/` except the configuration of Dutch Beyond Duolingo
is ignored by git, so a personal deck stays on your computer:

```json
{
  "name": "My Dutch",
  "tag_prefix": "MD",
  "media_prefix": "md",
  "package": "my_dutch.apkg",
  "complements": ["data", "decks/dutch-beyond-duolingo"],
  "sources": {"lists": [{"file": "words.txt"}]},
  "description": ["My own Dutch words."]
}
```

**Dutch Beyond Duolingo** (`decks/dutch-beyond-duolingo/`) complements this deck with 2,996 words from NT2Lex,
mostly A2 to B2, that Duolingo's course doesn't teach. It follows the study path. Its data is committed like this
deck's and it is released alongside it.

## Releasing

Releases are built by GitHub Actions from the committed data, so no pipeline step runs in CI.

```sh
uv run duolingo-anki scrape
uv run duolingo-anki lexicon
uv run duolingo-anki sentences
uv run duolingo-anki levels
uv run duolingo-anki audio
uv run duolingo-anki deck
for step in collect lexicon sentences levels audio deck; do uv run duolingo-anki $step --data-dir decks/dutch-beyond-duolingo; done
git add data decks/dutch-beyond-duolingo
git commit -m "Update data"
git push
git tag v$(date +%Y.%m.%d)
git push origin v$(date +%Y.%m.%d)
```

Versions are dates, so the version says how fresh the data is. Pushing the tag builds `duolingo_dutch.apkg` and
`dutch_beyond_duolingo.apkg` and publishes them as a release under that tag. The AnkiWeb copies are updated
separately by sharing the decks again from Anki.

## Development

```sh
uv run pytest
```

## License

The code is under the [MIT license](LICENSE). The generated data and audio are under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), as required by the sources they are built from;
see [CREDITS.md](CREDITS.md).
