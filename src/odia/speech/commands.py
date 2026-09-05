"""Match Korean aliases and English YOLO names in user instructions."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Self


@dataclass(frozen=True)
class DetectedClass:
    korean_word: str
    index: int
    yolo_class: str


class ObjectCommandParser:
    """Load supported object names and find them in voice or typed text."""

    def __init__(self) -> None:
        self.__dictionary: dict[str, dict[str, object]] = {}
        self.__dictionary_list: list[tuple[str, dict[str, object]]] = []
        self._patterns: list[tuple[str, dict[str, object], re.Pattern[str]]] = []

    @staticmethod
    def _read_dictionary(path: Path) -> dict[str, dict[str, object]]:
        try:
            with path.open("r", encoding="utf-8") as dictionary_file:
                dictionary = json.load(dictionary_file)
        except (OSError, json.JSONDecodeError) as error:
            raise RuntimeError(f"Could not load class dictionary: {path}") from error

        if not isinstance(dictionary, dict):
            raise RuntimeError(f"Class dictionary must be an object: {path}")
        return dictionary

    @staticmethod
    def _validate_entry(alias: str, data: dict[str, object]) -> None:
        class_name = data.get("class_name")
        class_id = data.get("class_id")
        if not isinstance(class_name, str) or not isinstance(class_id, int):
            raise RuntimeError(f"Invalid class dictionary entry: {alias}={data}")

    def _load_class_dictionary(self) -> None:
        dictionary_dir = Path(__file__).resolve().parent
        korean_dictionary = self._read_dictionary(
            dictionary_dir / "korean_class_names.json"
        )
        class_catalog = self._read_dictionary(dictionary_dir / "class_names.json")

        english_dictionary: dict[str, dict[str, object]] = {}
        for data in class_catalog.values():
            if not isinstance(data, dict):
                raise RuntimeError(f"Invalid class dictionary entry: {data}")
            self._validate_entry("English class", data)
            class_name = data["class_name"]
            english_dictionary[str(class_name)] = data

        self.__dictionary = {**english_dictionary, **korean_dictionary}
        for alias, data in self.__dictionary.items():
            if not isinstance(data, dict):
                raise RuntimeError(f"Invalid class dictionary entry: {alias}={data}")
            self._validate_entry(alias, data)

        self.__dictionary_list = sorted(
            self.__dictionary.items(),
            key=lambda item: len(item[0].lower().replace(" ", "").strip()),
            reverse=True,
        )

    def __enter__(self) -> Self:
        self._load_class_dictionary()
        self._patterns = []
        for alias, data in self.__dictionary_list:
            words = r"\s*".join(re.escape(word) for word in alias.lower().split())
            if alias.isascii():
                pattern = rf"(?<![a-z0-9]){words}(?![a-z0-9])"
            else:
                # Accept particles, but not 책 inside 책상 or 말 inside 말고.
                suffix = r"(?:으로|에서|에게|이랑|랑|하고|와|과|을|를|은|는|이|가|도|만|좀|의)?"
                pattern = rf"(?<![가-힣a-z0-9]){words}(?={suffix}(?:$|[^가-힣a-z0-9]))"
            self._patterns.append((alias, data, re.compile(pattern, re.IGNORECASE)))
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        """Close the parser context; dictionaries require no cleanup."""

    def get_supported_yolo_classes(self) -> list[str]:
        """Return unique YOLO class names available to the text parser."""
        if not isinstance(self.__dictionary, dict) or not self.__dictionary:
            raise RuntimeError("클래스 사전이 로드되지 않았습니다")

        return list(
            dict.fromkeys(
                data["class_name"]
                for data in self.__dictionary.values()
                if isinstance(data, dict) and isinstance(data.get("class_name"), str)
            )
        )

    def extract(self, text: str) -> list[DetectedClass]:
        """Return each unique supported object mentioned in the text."""
        if not isinstance(text, str):
            raise RuntimeError("string 이 아닌 데이터")
        if not self.__dictionary:
            raise ValueError("invalid dictionary")
        if re.search(
            r"말고|제외|빼고|(?:찾(?:아\s*주)?|탐지하|보여주)지\s*(?:마|말)|"
            r"안\s*(?:찾|탐지|보여)|\b(?:no|not|except|without|exclude)\b|don['’]?t",
            text,
            re.IGNORECASE,
        ):
            raise ValueError(
                "Exclusion and negative commands are not supported. "
                "Name only the objects to find. 기존 탐지 대상은 유지됩니다."
            )
        positioned_classes: list[tuple[int, DetectedClass]] = []
        occupied: list[tuple[int, int]] = []
        for key, data, pattern in self._patterns:
            class_name = data.get("class_name")
            class_id = data.get("class_id")
            if not isinstance(class_name, str) or not isinstance(class_id, int):
                raise ValueError(f"잘못된 클래스 데이터입니다: {key}={data}")
            for match in pattern.finditer(text):
                start, end = match.span()
                if any(start < right and end > left for left, right in occupied):
                    continue
                occupied.append((start, end))
                positioned_classes.append(
                    (start, DetectedClass(key, class_id, class_name))
                )

        positioned_classes.sort(key=lambda item: item[0])
        unique: dict[str, DetectedClass] = {}
        for _, detected in positioned_classes:
            unique.setdefault(detected.yolo_class, detected)
        return list(unique.values())


if __name__ == "__main__":
    try:
        with ObjectCommandParser() as manager:
            class_list = manager.extract("백팩을 맨 사람")
            print(class_list)
    except Exception as e:
        print(e)
