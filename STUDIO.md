# ResearchCouncil AI · Studio
[Open Studio in Colab](https://colab.research.google.com/github/Shamim-CS/ResearchCouncil-AI/blob/main/Studio.ipynb) · [Notebook source](Studio.ipynb) · [Original pilot](ResearchCouncil_AI.ipynb)

## First run

Sign in to GitHub through Colab if asked. Alternatively download Studio.ipynb from GitHub and upload to Colab. Use a fresh CPU runtime. Add GEMINI_API_KEY in Secrets and enable notebook access for Gemini reviews. Set the model ID in Settings to one available to your account. Run all, then open the share link with the temporary researcher login. No GPU is needed.

Try **Tools only**, select Crossref and enter public terms such as “peer feedback higher education”. Confirm the sharing notice and start. Open Evidence for bibliographic records and Activity for provider status. With a key, enter a proposal and select **Compare Both**. Inspect each role in Reviews, then read the Benchmark alongside the evidence. Use Report to download both files before stopping. If a provider fails, try another provider or retry later. For permission or model errors check the secret, model ID and quota. If pip requests a restart, restart and rerun the notebook.

Local alternative with Python 3.11 or 3.12 in a fresh virtual environment

```sh
python -m pip install -r requirements.txt
python -m unittest -q
python studio.py
```

Supply GEMINI_API_KEY through your local environment. Keep it out of source files. Run python build_studio.py after any code or simulation edits. The notebook contains all required project files.

## How work flows

```mermaid
flowchart TD
  A[Inputs] --> B[Python controller]
  B --> C[Idea and search terms]
  B --> D[PDF excerpts]
  B --> E[Data checks]
  C --> F[Evidence packet]
  D --> F
  E --> F
  F --> G[Specialist reviews]
  G --> H[Challenge]
  H -->|One optional search| I[Reassess novelty and challenge]
  H --> J[Chair]
  I --> J
  F --> K[Independent general reviewer]
  J --> L[Benchmark]
  K --> L
```

The three routes are deterministic Python functions and branches. They share one evidence packet. They do not run three independent planning models. Review roles share one selected model. Execution is sequential. External indexes may run concurrently. The controller chooses tools except for one optional follow-up query proposed by Challenge.

| Inputs | Try this | Routing |
|---|---|---|
| Idea | Can early quizzes predict course withdrawal? | Review claims and feasibility |
| Papers | Two related education PDFs | Compare extracted passages |
| Data | A CSV of weekly attendance | Audit columns and suggest questions |
| Idea and papers | Is our proposed method already described? | Compare the proposal with supplied excerpts |
| Idea and data | Are the predictors available at week four? | Assess feature timing and quality |
| Papers and data | Could we evaluate this published method? | Compare documented needs with available columns |
| All three | Is our design distinct and feasible? | Integrate claims, excerpts and data audit |

A public query is separate from the proposal to prevent automatic publication of proposal text. Selecting an index requires a public query. Tools only requires a file or public search. No file is necessary for text-only Gemini review. Without search, novelty is uncertain.

## Agents and tool boundaries

| Role | Inputs beyond the shared packet | Output |
|---|---|---|
| Literature | No prior reviews | Closest studies and coverage limitations |
| Novelty | Available prior reviews | Overlap and untested contributions |
| Methods | No prior reviews | Baselines, controls and design risks |
| Statistics | No prior reviews | Interpretation of computed aggregates |
| Challenge | Prior specialists | Counterarguments and optional query |
| Chair | Earlier reviews including any reassessment | Decision and pilot plan |
| General | No committee answers | Independent single-prompt reference |

Literature and Novelty activate for text, PDFs or selected indexes. Statistics requires data. Methods, Challenge and Chair run in every council. A follow-up reranks the packet and repeats Novelty and Challenge once. Earlier reviews retain their original context. Check IDs against all retrieved records. No automated dataset discovery, model training or arbitrary code execution is included.

## Code guide and evidence

- evidence.py collects up to five items per index from Crossref, PubMed, OpenAlex, Semantic Scholar and arXiv. SQLite deduplicates titles and DOIs. Character TF-IDF ranks textual overlap. OpenAlex may require OPENALEX_API_KEY.
- council.py defines model prompts, response schemas and context selection. The packet includes up to ten external records and eight PDF excerpts. S1 identifies a retrieved record, D1p2 means document 1 page 2, and DATA contains aggregates.
- studio.py streams progress and displays actual assignments, responses and activity. Expand role cards for their instructions. The How it works tab exposes Python source. Review.txt summarizes the investigation. Evidence.json includes the run log, proposal, evidence, tool statistics and individual responses.
- PDF input supports four unlocked text-based documents up to 12 MB and 80 pages each. Only the first 2,200 cleaned characters per page are indexed. No OCR. CSV or first-sheet XLSX up to 8 MB, 10,000 rows and 100 columns. Checks include missingness, duplicates, numeric medians and exploratory Spearman correlation for the first two numeric columns when applicable. Associations do not establish causation.
- Simulation.html is a separate interactive design demonstration. It uses fictional dropout findings even when inputs change. Use the built-in example. Avoid entering real data because the simulation may save input state locally. The live interface uses Gradio components, with no scripted metrics.

## Evaluating the comparison

Compare Both uses a separate general call after the council on the final evidence packet. The general call does not see council answers. For a fixed-packet comparison disable follow-up search. Dashboard seconds measure each group including streaming overhead, excluding initial retrieval. Token counts rely on provider reporting. Model calls are not budget matched. No expert scores, dollar costs or verified citation rates are inferred. Returned IDs are checked for existence only. Summary claims may be unsupported. Check original sources.

For an empirical study hold out proposals, freeze packets, rotate run order, add a budget-matched iterative single-agent condition and score blinded responses with an expert rubric. Report paired differences, uncertainty, valid citation support, false objections, elapsed time and usage. No superiority is established here.

## Privacy and reliability

Only use permitted nonsensitive materials. The runtime receives uploads. Gemini receives the task, selected excerpts, aggregate statistics and column names. Indexes receive search terms and any enabled follow-up query. A generated query can disclose input details. Use Tools only without providers for file processing without external research calls. Colab still runs remotely. Shared links are temporary public endpoints with password protection. Anyone with access may spend quota. Do not save notebook outputs containing credentials. Stop may not cancel an already submitted request. Use demo.close() and disconnect/delete the runtime after use. Remove local temporary exports when done.
