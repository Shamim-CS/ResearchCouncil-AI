# ResearchCouncil AI
[Open Studio in Colab](https://colab.research.google.com/github/Shamim-CS/ResearchCouncil-AI/blob/studio-research-v9-1/Studio.ipynb) · [Studio guide](STUDIO.md)

## Original pilot
[Open in Colab](https://colab.research.google.com/github/Shamim-CS/ResearchCouncil-AI/blob/main/ResearchCouncil_AI.ipynb)


Run ResearchCouncil_AI.ipynb in a fresh CPU Colab session. Upload the notebook directly or use the GitHub notebook picker. Add GEMINI_API_KEY under Colab Secrets and enable notebook access. Run all and open the password-protected Gradio link. Never save the temporary password in notebook outputs. Stop the runtime after use.

Local option with Python 3.11 or 3.12: install requirements.txt in a fresh virtual environment, set GEMINI_API_KEY outside source control and run python app.py. Run python -m unittest -v for offline tests.

## Workshop
Choose a sample question. Start in Tools only to inspect records without Gemini. Compare gives the single Gemini prompt and committee the same final evidence packet. Read the challenge and chair responses, check their IDs under Evidence, and download the report. A counterquery may retrieve different evidence on the second round. This comparison does not control for inference cost.

## Scope
The controller retrieves up to five results per provider per query. Provider errors appear in Activity. Optional OPENALEX_API_KEY is read from the environment. SQLite deduplicates each session in memory. Character TF-IDF ranks titles and abstract excerpts by lexical similarity. Up to ten external records and eight PDF page excerpts enter a review. Scanned pages require prior OCR. Metadata cannot verify claims. Missing supporting IDs on individual findings are marked, and unknown IDs cause a finding to be dropped. Summaries and claim support still need manual verification.

Literature, novelty, methods, statistics, challenge and chair are six structured Gemini prompts sharing evidence. Challenge may request one extra query when explicitly enabled. Compare uses seven calls normally and up to nine with a follow-up. The baseline never sees committee answers. Token totals are from the API when reported. No claims of improved performance.

For CSV and XLSX the statistics tool computes exact duplicates, null counts, medians and an exploratory Spearman correlation for the first two numeric fields. Only use permitted nonsensitive data. Review mode sends column names and aggregate summaries, proposal text and excerpts to Google. Public indexes receive search queries, including the optional model-generated query. Tools only still runs selected external searches. Deselect all indexes for strictly local document and table tools. Gradio share uses an external tunnel. Anyone with login access can consume your API quota. Delete local temporary downloads and shut down the runtime after a session.
