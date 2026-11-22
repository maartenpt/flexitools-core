# Writing a backend

A **backend** (flexipipe says backend, flexocr and flexasr say provider or engine) is the part of a flexi tool that does one task with one existing program or library: for
flexocr an OCR or HTR engine (Tesseract, Kraken, docTR ...), for flexipipe a tagger (spaCy, Stanza, UDPipe ...), for flexasr a speech recogniser. The tool owns the pipeline, the
document, the TEITOK writing and the editors; a backend only does the task. So whatever a backend delivers gets, for free, everything else the tool does.

This page is written for flexocr's backends (the first tool on `flexitools-core`); the parts marked **core** hold for every tool. A backend can live in the tool's own repository
(small ones, the default) or in **its own package and repository** (heavy ones, third-party ones): the tool finds both the same way.

## 1. What a backend declares: `ProviderSpec` (core)

```python
from flexitools_core.backends import ProviderSpec

spec = ProviderSpec(
    name="myengine", tasks=("recognize",),             # the name; the tasks it can do (flexocr: "layout", "recognize")
    kind="ocr",                                        # the tool's own classification (flexocr: ocr | htr | import)
    requires=("myengine",),                            # Python modules that must import
    programs=("myengine-cli",),                        # programs that must be on the PATH
    probe=lambda: "" if env_ok() else "its venv is not set up",   # a further check: "" = usable, else why not
    reads_layout=True,                                 # flexocr: can read the lines of a layout another engine made
    description="One line for `info backends`", url="https://github.com/me/myengine",
    install_instructions="pip install flexocr-myengine",           # shown when it is not installed
    packages=("myengine",), own_env="",                # what `<tool> install myengine` pip-installs (own_env: into an environment of its own)
    model_option="model",                              # the option naming its model, so `--task-backend recognize=myengine:FILE` and preferences can set it
    fetch_model=lambda m, dry_run=False: (True, "..."), # `<tool> install model myengine/ID`: fetch it when asked (never on its own)
    model_instructions="models come from …",           # or: how its models are got, shown by `install model`
)
```

`flexocr info` / `info backends` then says whether it can run here and why not, and a catalog entry (§4) can only be routed to it when it is usable.
**A backend module must import without its heavy dependencies**: `import torch` belongs inside the method that runs, never at the top of the module, or an installation without torch
cannot even list the backend.

## 2. The class (core base, the tool's contract)

```python
from flexocr.providers.base import ProviderSpec, Recognizer      # the contracts are flexocr's (Segmenter.segment, Recognizer.recognize)

class MyEngine(Recognizer):
    spec = ProviderSpec(name="myengine", tasks=("recognize",), programs=("myengine-cli",))

    def version(self):                       # optional: recorded in the file's provenance
        return "1.2"

    def recognize(self, page, doc):          # page: flexocr.doc.Page; self.ctx.options / .language / .workdir / .entry
        ...                                   # fill page.regions[*].lines[*].words (text, bbox, conf) and page.width/height when known

PROVIDER = MyEngine                           # how a module in flexocr/providers/ is found
```

What the tool gives you in `self.ctx`: the catalog `entry` (model, options), the `options` of the run (`--opt recognize.NAME=VALUE`), the `language` (ISO 639-3: translate it to the
engine's own code), and a `workdir` for the engine's own files. flexocr's rules: coordinates are pixels of the page as browsers show it (EXIF orientation applied); `conf` is 0 to 1;
a line is `Line(text=...)` when the engine reads lines only, with words when it also finds words. The simplest backends do not parse anything themselves: they run a program that
writes **ALTO, hOCR or PAGE XML** and hand the file to flexocr's readers (`readers.read(path)`), like the Tesseract and Kraken backends do (`providers/tesseract.py` is 65 lines).

## 3. Registering it

- **In flexocr's repository**: a module in `flexocr/providers/` with a `PROVIDER` attribute. Nothing else.
- **In its own package** (heavy dependencies, a third party, a different licence): in the package's `pyproject.toml`

```toml
[project.entry-points."flexocr.providers"]
myengine = "flexocr_myengine.provider:MyEngine"
```

  After `pip install flexocr-myengine`, `flexocr info` lists it. A package that fails to load is listed with the error, not hidden.

## 4. The catalog: which model does what, for which language

An entry says where a model comes from, its licence, what it covers; the router (core: `catalog`) takes the best entry whose backend is usable. Entries are JSON, in
`~/.flexocr/catalog/*.json` or in flexocr's bundled catalog:

```json
{"models": [{"id": "myengine-lat", "task": "recognize", "provider": "myengine", "source": "https://zenodo.org/records/…", "licence": "CC-BY-4.0",
             "languages": ["lat"], "kinds": ["manuscript"], "priority": 5, "needs": ["model"], "options": {"model": ""},
             "note": "trained on …", "restricted": []}]}
```

`preferred` lists the languages for which the entry is the recommended one (`["*"]`: any; it ranks before `priority`), as flexipipe's `preferred` flag; `speed` and `accuracy` (1 to 5)
are shown by `info models` when measured, not routed on. `needs` lists options that must be given (a model file); `restricted` lists licence restrictions (non-commercial ...), which only apply with `--allow-restricted`; `explicit` keeps an entry
from ever being chosen automatically. *(Not yet: a package shipping its own entries through an entry point; today the user adds the JSON file, or flexocr's catalog lists it.)*

## 5. Models on the disk

`flexocr info models -l LANG` shows for each entry whether the backend is installed, whether its model is downloaded, how big it is, and what the router recommends. A backend that
fetches weights on first use should say where it keeps them (that is what the per-engine probes in `modelinfo` read) so an administrator sees what a trial costs on a server.
Nothing is downloaded unless the model is asked for by name.

## 6. Checking it

```
flexocr info                          # does it show up, is it usable, why not
flexocr info models -l fra --kind manuscript
flexocr try PAGE.jpg --gold PAGE.txt --model myengine-lat --kraken-dir …   # against the other models, with error rates
```

(`flexitools check-plugin` is planned: these checks as one command for a third party.)

## 7. Making a GUI or an OCR application a flexocr backend

People writing OCR/HTR tools do not have to build the rest: the writing of TEITOK XML with word boxes, the forced alignment of an existing transcription onto the page, the review marks
for what a person must look at, the editors in TEITOK, comparison with a base text and the collation of witnesses, and the model comparison all work on whatever a backend delivers.
Three ways in, from least to most work:

1. **It exports ALTO, PAGE or hOCR** (Transkribus, eScriptorium, OCR-D workflows, a library's digitisation, most OCR GUIs): no code. The `import` backend reads the file next to
   the image (`IMAGE-STEM.xml`, `.page.xml`, `.hocr`), so `flexocr run` turns the export into TEITOK XML, or maps an existing transcription onto it.
2. **It has a command line or an API**: a small backend like the Tesseract one: run it, read its ALTO/hOCR output.
3. **It is a Python library**: run it in process, build `Line` and `Word` objects directly (the docTR backend).

A GUI that wants to *be* a flexocr backend can offer (1) as its export and a command (2) that processes a folder; that is all flexocr needs.
