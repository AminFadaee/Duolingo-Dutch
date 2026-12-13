# Credits and data license

The generated data (`words.json`, `lexicon.json`, `sentences.json`, `levels.json`, `audio.json`) and the audio clips are licensed
under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Several sources below are share-alike, so
anything built from this data must be shared under the same license with attribution.

Each example sentence in `sentences.json` names its `source` and, where the source has one, the `url` of the
sentence or page, the `translation_url` and the `authors`.

## Sources

| Source | Used for | License |
|---|---|---|
| [Duolingo wiki](https://duolingo.fandom.com/wiki/Dutch_(Netherlands)) (Fandom) | word list, English glosses, skill tags | [CC BY-SA](https://www.fandom.com/licensing) |
| [English Wiktionary](https://en.wiktionary.org/), extracted by [kaikki.org](https://kaikki.org/dictionary/Dutch/) | articles, plurals, verb and adjective forms | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [Tatoeba](https://tatoeba.org/) | example sentences and their translations | [CC BY 2.0 FR](https://creativecommons.org/licenses/by/2.0/fr/), some sentences [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| [OPUS](https://opus.nlpl.eu/) wikimedia corpus | example sentences and their translations | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [OPUS](https://opus.nlpl.eu/) GlobalVoices corpus, from [Global Voices](https://globalvoices.org/) | example sentences and their translations | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| [Dutch Wiktionary](https://nl.wiktionary.org/) | Dutch example sentences | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [Dutch Wikipedia](https://nl.wikipedia.org/) | Dutch example sentences | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [NT2Lex](https://cental.uclouvain.be/cefrlex/nt2lex/) (Tack, François, Desmet & Fairon, 2018) | the CEFR level of each word and how often textbook texts use it; the word list of Dutch Beyond Duolingo | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/); see below |
| [wordfreq](https://github.com/rspeer/wordfreq) by Robyn Speer | how common each word is, to order words within a level | data [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |

Some sentences and translations, listed in `sentence_overrides.json` and marked "written for this deck" on the
cards, were written for this deck with the help of Claude, an AI model, where no source had a fitting sentence or a
correct translation. The glosses and other meanings corrected in `word_overrides.json` were also suggested by Claude.
They are released under the same CC BY-SA 4.0 license.

Of NT2Lex, the deck uses only the level of each word and a rank derived from its counts; none of NT2Lex's own data is
included. The authors have been asked for permission to use these levels in a CC BY-SA deck. Please cite: A. Tack,
T. François, P. Desmet and C. Fairon, 2018, *NT2Lex: A CEFR-Graded Lexical Resource for Dutch as a Foreign Language
Linked to Open Dutch WordNet*, BEA 2018.

OPUS asks users of its corpora to cite J. Tiedemann, 2012, *Parallel Data, Tools and Interfaces in OPUS*, LREC
2012.

## Models

| Model | Used for | License |
|---|---|---|
| [Helsinki-NLP/opus-mt-nl-en](https://huggingface.co/Helsinki-NLP/opus-mt-nl-en) | translating Dutch sentences that have no human translation | [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0) |
| [Supertone Supertonic 3](https://huggingface.co/Supertone/supertonic-3) | Dutch speech | Model [OpenRAIL-M](https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE), SDK MIT |

Supertone claims no rights in audio generated with Supertonic, but its license forbids certain uses of the output
(its Attachment A, for example disinformation or impersonation). Those restrictions apply to anyone using the
audio.
