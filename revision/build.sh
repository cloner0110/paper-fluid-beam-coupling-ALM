#!/bin/bash
# Builds the revised manuscript twice, marked-up (changes highlighted in yellow)
# and clean, together with the response to the reviewers. The three PDFs are
# copied next to this script. Auxiliary files stay in the build/ folders.
set -e
cd "$(dirname "$0")"

(
  cd manuscript
  latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build \
          -jobname=RevisedManuscript_highlighted article.tex
  latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build \
          -jobname=RevisedManuscript_clean -usepretex='\def\cleanbuild{}' article.tex
  cp build/RevisedManuscript_highlighted.pdf build/RevisedManuscript_clean.pdf ..
)

if [ -f response/ResponseToReviewers.tex ]; then
(
  cd response
  # -g: always rebuild, because the letter reads its page and section numbers
  # from the manuscript's .aux file
  latexmk -g -pdf -interaction=nonstopmode -halt-on-error -outdir=build ResponseToReviewers.tex
  cp build/ResponseToReviewers.pdf ..
  # Word version of the letter, written from the same .tex files by make_docx.py.
  # The copy next to this script is replaced only while it is still the one written
  # here, so a copy that has been edited in Word is never overwritten.
  if command -v python3 >/dev/null && command -v pdftoppm >/dev/null; then
    python3 make_docx.py
    if [ ! -f ../ResponseToReviewers.docx ] ||
       cmp -s ../ResponseToReviewers.docx build/ResponseToReviewers.copied.docx; then
      cp build/ResponseToReviewers.docx ..
      cp build/ResponseToReviewers.docx build/ResponseToReviewers.copied.docx
    else
      echo "ResponseToReviewers.docx was edited in Word and is kept." \
           "The rebuilt one is response/build/ResponseToReviewers.docx"
    fi
  fi
)
fi
