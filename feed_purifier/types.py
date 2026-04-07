from dataclasses import dataclass
from typing import Literal

Label = Literal["TRASH", "GOLD"]


@dataclass(frozen=True)
class VideoCandidate:
    title: str
    channel: str
    url: str


@dataclass(frozen=True)
class ClassificationResult:
    label: Label
    rationale: str
