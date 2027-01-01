import hashlib
import re
import unicodedata
from dataclasses import dataclass
from functools import cached_property
from importlib.metadata import version
from pathlib import Path

import numpy as np
import soundfile as sf

from duolingo_anki.cards import spoken_text

MODEL = "supertonic-3"
LANGUAGE = "nl"
VOICES = ("F1", "M1")
WORD_SPEED = 0.9
RESPELLINGS = {"been": "beeen"}
RESPELLED = re.compile(rf"\b({'|'.join(RESPELLINGS)})\b", re.IGNORECASE)


def digest(text: str) -> bytes:
    return hashlib.sha256(text.encode()).digest()


def voice_for(dutch: str) -> str:
    return VOICES[digest(dutch)[0] % len(VOICES)]


def respelled(match: re.Match) -> str:
    word = match.group(0)
    spelling = RESPELLINGS[word.lower()]
    return spelling.capitalize() if word[0].isupper() else spelling


def pronounced(text: str) -> str:
    return RESPELLED.sub(respelled, unicodedata.normalize("NFKD", text))


def file_name(text: str, voice: str, speed: float | None = None) -> str:
    key = f"{voice}:{pronounced(text)}" if speed is None else f"{voice}:{speed}:{pronounced(text)}"
    return f"nl-{digest(key).hex()[:16]}.mp3"


@dataclass(frozen=True)
class Clip:
    text: str
    file: str


class Speaker:
    name = f"supertonic {version('supertonic')} ({MODEL})"

    @cached_property
    def engine(self):
        from supertonic import TTS

        return TTS(model=MODEL)

    @cached_property
    def supported(self) -> set[str]:
        return self.engine.model.text_processor.supported_character_set

    def speakable(self, text: str) -> str:
        return "".join(character for character in pronounced(text) if character in self.supported or character.isspace())

    @cached_property
    def styles(self) -> dict:
        return {voice: self.engine.get_voice_style(voice_name=voice) for voice in VOICES}

    def speak(self, text: str, voice: str, directory: Path, speed: float | None = None) -> Clip:
        clip = Clip(text, file_name(text, voice, speed))
        path = directory / clip.file
        if not path.exists():
            np.random.seed(int.from_bytes(digest(text)[:4]))
            options = {} if speed is None else {"speed": speed}
            samples, _ = self.engine.synthesize(
                self.speakable(text), voice_style=self.styles[voice], lang=LANGUAGE, **options
            )
            sf.write(path, np.asarray(samples).reshape(-1), self.engine.sample_rate, format="MP3")
        return clip


def build_audio(entries: list[dict], displayed: dict[str, str], directory: Path, speaker: Speaker) -> list[dict]:
    directory.mkdir(parents=True, exist_ok=True)
    manifest = []
    for entry in entries:
        voice = voice_for(entry["dutch"])
        word = spoken_text(displayed[entry["dutch"]])
        example = entry.get("example")
        manifest.append({
            "dutch": entry["dutch"],
            "voice": voice,
            "word": speaker.speak(word, voice, directory, WORD_SPEED) if word else None,
            "sentence": speaker.speak(example["text"], voice, directory) if example else None,
        })
    used = {clip.file for item in manifest for clip in (item["word"], item["sentence"]) if clip}
    for path in directory.glob("*.mp3"):
        if path.name not in used:
            path.unlink()
    return manifest
