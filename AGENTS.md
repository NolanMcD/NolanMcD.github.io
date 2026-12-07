# Screenplay writing and publishing

## Find or start a screenplay

- Canonical UTF-8 screenplay text lives in `screenplays/unfinished/` and `screenplays/completed/`. Resolve conversational titles to filename slugs and read the source before editing. Git tracks the source, not new generated PDFs.
- To start one, create `screenplays/unfinished/<slug>.screenplay` and `_screenplay_pages/<slug>.md`. Use the same lowercase kebab-case slug. Give the page YAML front matter with `title` and `status: unfinished`; the index and PDF link are automatic. Put only the author's supplied blurb below the front matter. Leave the body blank until they provide one.
- To mark one completed, move its source (and any same-slug image directory) to `screenplays/completed/`, set the page's `status: completed`, and give it a numeric `order`. Its URL does not change.
- For Word files using the screenplay template, run `python tools/import-screenplay.py "path/to/Title.docx" "screenplays/unfinished/<slug>.screenplay"`. Review against Word, particularly speakers, parentheticals, transitions and embedded art. The importer omits title-page contact details and old pagination markers; it does not copy arbitrary Word typography.
- Three detail pages have `edition: legacy` to preserve the PDFs already published. To publish a revised edition when asked, edit the source and remove `edition: legacy` from that detail page. Its original direct PDF URL remains valid.
- The noninteractive **Blood Manatees** PDF is separate from the experiment at `/blood-manatees/`. Leave the original bottom-of-index callout, interactive pages, assets and behavior untouched unless explicitly asked to change the experiment.

## Edit from conversation or dictation

Resolve the screenplay and insertion point from the title, scene heading, or neighboring lines. Read the surrounding beats. Ask only if the target or requested change is genuinely ambiguous. Make the requested edit, not a broader rewrite. Correct clear transcription, spelling and punctuation errors while preserving dialogue, dialect, rhythm, tone, meaning and intentional fragments. Do not invent scenes, dialogue, plot beats or blurbs. Flag uncertain dictation rather than guessing.

Use typed plain-text paragraphs. Keep each paragraph on one source line, or start a hard continuation line with two spaces. Leave a blank line between beats; keep the cue, parentheticals and dialogue together:

```text
title: Working Title
credit: Written by
credit: Nolan McDermott

left: FADE IN:

scene: INT. KITCHEN - NIGHT

action: A kettle whistles.

cue: MARA (O.S.)
paren: (whispering)
dialogue: Did you hear that?

right: CUT TO:
```

`subtitle:` adds a title-page line; `center:` is for title cards; `note:` keeps editorial text out of the PDF. `break` forces a page break; normally let the renderer paginate. `image: filename.png` references a file in the directory beside the source named after its slug. The renderer applies US Letter, 12-point embedded Courier Prime, a 1.5-inch left margin, screenplay indents, page numbering and dialogue continuations. Do not hand-write page numbers or pagination markers.

## Preview and publish

1. Install the renderer if necessary: `python -m pip install -r tools/screenplay-requirements.txt`.
2. After editing, run `python tools/build-screenplays.py --preview <slug>` and review the PDF in `tmp/screenplay-previews/`. Verify the changed scene, surrounding text and formatting. Preview works for legacy sources without replacing the archived editions.
3. For a full preview, run `bundle exec jekyll build --strict_front_matter`, then `python tools/build-screenplays.py --site _site`. Run the latter after Jekyll, which rebuilds the output directory. CI does the same before uploading the GitHub Pages artifact.
4. When asked to **publish**, commit the source and any page changes, integrate them into `main` through the normal Git workflow, and watch the **Check site** deployment. Verify the live detail page and PDF before reporting publication. Draft-only edits do not imply a push. Do not commit generated PDFs. A push to the public repository exposes committed sources, including `note:` entries, even though Jekyll does not serve them.
