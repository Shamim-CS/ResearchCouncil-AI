# ResearchCouncil AI
[Open Studio in Colab](https://colab.research.google.com/github/Shamim-CS/ResearchCouncil-AI/blob/studio-research-v10/Studio.ipynb) · [Studio guide](STUDIO.md)

## Studio V10

**Compare All Three** runs Traditional LLM, Single Agent and Multi-Agent Council in sequence on the original Live investigation canvas. Select a stage to pause and revisit its activity. Resume to continue. The optional independent judge evaluates shuffled reports before Quality verdict opens.

The direct response uses one model call. Each agentic run has a separate search, tool history and evidence store. Choose **Both systems** for comparable tool permissions. A higher score on one task does not establish that one architecture is generally better.

## Studio final reports

Run **Studio.ipynb** in a fresh Colab runtime. Enable notebook access to the **GEMINI_API_KEY** secret for model reviews. Choose **Compare All Three** to generate **Traditional LLM.pdf**, **Single Agent.pdf** and **Council.pdf** together. Each uses the same layout and large 18-point page numbers showing the current page and total.

| Research depth | Pages per final report |
|---|---:|
| Quick | 6 |
| Standard | 8 |
| Deep | 10 |

Open **Research outputs** to read the PDFs in the viewer or download them. Each starts with an assessment, covers eight research topics with next steps and available charts, and ends with evidence and audit notes. Long sections may be condensed for print. The complete text remains in Research outputs. PDF layout adds no model calls. The separate Executive, Scientific and Technical summaries use one, three and up to two pages in comparison mode.

Select public indexes and supply search terms for literature discovery. See the [Studio guide](STUDIO.md) for permissions, depth budgets and limitations. Tools only skips model-authored reports.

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
