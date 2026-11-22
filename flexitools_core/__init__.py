"""flexitools-core (import flexitools_core; the command is flexitools): the directory of the tools of the flexi* family, and what they share.

The base is pure Python, standard library only, so every tool can depend on it. What is here holds for any task (asr, ocr, htr, nlp, align ...):
``home`` (a tool's own folder and config), ``launcher`` (the plain command), ``xmlpatch`` (byte-preserving edits of TEITOK files), ``util`` (sizes),
``directory`` (which tools exist and which are installed). Each tool keeps its own task logic.
"""

__version__ = "0.1.0"
