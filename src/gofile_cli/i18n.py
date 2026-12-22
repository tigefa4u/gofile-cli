"""Language selection and message catalogs for the CLI.

Two languages ship in the box: English (the default, and the fallback for
any key a translation is missing) and Indonesian. Catalogs are plain dicts
in ``gofile_cli.locales`` so there is no gettext build step; the tests
assert both catalogs carry the same keys and placeholders, which turns a
half-finished translation into a test failure instead of a crash.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager

from .locales import en, id

DEFAULT_LANGUAGE = "en"
CATALOGS: dict[str, dict[str, str]] = {
    "en": en.MESSAGES,
    "id": id.MESSAGES,
}
SUPPORTED_LANGUAGES = tuple(CATALOGS)

# GOFILE_LANG is ours; the rest is the POSIX locale convention.
LANGUAGE_VARIABLES = ("GOFILE_LANG", "LC_ALL", "LC_MESSAGES", "LANG")

_current = DEFAULT_LANGUAGE


class UnknownLanguage(ValueError):
    """An explicitly requested language is not one of the shipped catalogs."""

    def __init__(self, lang: str) -> None:
        self.lang = lang
        super().__init__(lang)


def _two_letter(value: str | None) -> str | None:
    """Fold a locale tag to its language code: ``id_ID.UTF-8`` -> ``id``.

    Returns None for values that cannot name a language, such as ``C``,
    ``POSIX`` or an empty string.
    """
    if not value:
        return None
    head = value.strip().lower().replace("-", "_").split("_")[0].split(".")[0]
    if len(head) == 2 and head.isalpha():
        return head
    return None


def resolve_language(cli_lang: str | None = None) -> str:
    """Pick the output language.

    Precedence: ``--lang`` (must be supported, otherwise UnknownLanguage),
    then ``$GOFILE_LANG``, then ``$LC_ALL`` / ``$LC_MESSAGES`` / ``$LANG``,
    then English. Unsupported environment values are ignored.
    """
    if cli_lang is not None:
        code = _two_letter(cli_lang)
        if code not in CATALOGS:
            raise UnknownLanguage(cli_lang)
        return code
    for variable in LANGUAGE_VARIABLES:
        code = _two_letter(os.environ.get(variable))
        if code in CATALOGS:
            return code
    return DEFAULT_LANGUAGE


def get_language() -> str:
    """Return the active language code."""
    return _current


def set_language(lang: str) -> None:
    """Activate a language, raising UnknownLanguage for anything unsupported."""
    global _current
    code = _two_letter(lang)
    if code not in CATALOGS:
        raise UnknownLanguage(lang)
    _current = code


@contextmanager
def using_language(lang: str) -> Iterator[None]:
    """Switch language for a block, then restore the previous one."""
    global _current
    previous = _current
    set_language(lang)
    try:
        yield
    finally:
        _current = previous


def t(key: str, /, **params: object) -> str:
    """Translate ``key`` in the active language, formatting ``params``.

    A key is its own catalog id; an unknown key falls back to English, and an
    English key that is itself missing is returned verbatim so a typo in a
    catalog shows up as visible text rather than an exception.
    """
    template = CATALOGS[_current].get(key)
    if template is None:
        template = CATALOGS[DEFAULT_LANGUAGE].get(key, key)
    return template.format(**params) if params else template
