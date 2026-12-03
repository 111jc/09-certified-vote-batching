# Building the two IEEEtran editions

Run from the root with CPython 3.13.13 and Tectonic 0.17.0. The reference build uses its XeTeX and BibTeX engines, IEEEtran 1.8b, the IEEEtran bibliography style, TeX Gyre Termes and Fandol. Tectonic resolves these fonts and packages from its TeX bundle. Generated tables and figure input are also included for immediate compilation.

```sh
python scripts/paper_data.py
python scripts/build_papers.py
```

This writes `paper/en.pdf` and `paper/zh.pdf`. From the `paper/` directory, full TeX Live users can alternatively run `latexmk -xelatex en.tex` and `latexmk -xelatex zh.tex`. Both entry files declare the IEEEtran conference class and include `article-common.tex`. The language switch chooses the prose in each paragraph. The mathematical environments, displayed results, figure data, references and their order are shared.

`references.bib` is the common bibliography. The TeX row macros and the plotted interval endpoints in `generated/` are rebuilt by `scripts/paper_data.py` from archived jobs and cross-checked against the results pipeline. The main offline verifier runs that computation again. A new compiler or TeX bundle may change PDF metadata or line breaking. The archived PDF bytes are covered by the version manifest.
