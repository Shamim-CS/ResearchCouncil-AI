# ResearchCouncil AI · Studio
[Open Studio in Colab](https://colab.research.google.com/github/Shamim-CS/ResearchCouncil-AI/blob/studio-research-v10-1/Studio.ipynb) · [Notebook source](Studio.ipynb) · [Original pilot](ResearchCouncil_AI.ipynb)

## V10.1 walkthrough

## First run

Sign in to GitHub through Colab if asked. Alternatively download Studio.ipynb from GitHub and upload to Colab. Use a fresh CPU runtime. Add GEMINI_API_KEY in Secrets and enable notebook access for Gemini reviews. Set the model ID in Settings to one available to your account. Run all, then open the share link with the temporary researcher login. No GPU is needed.

Try **Tools only**, select Crossref and enter public terms such as “peer feedback higher education”. Confirm the sharing notice and start. Open Report for records and Logs and cost for provider status. With a key, enter a proposal and select **Compare All Three**. Read the answers in Blind review, then inspect Quality verdict and Report. Use Report to download any reports you want before stopping. If a provider fails, try another provider or retry later. For permission or model errors check the secret, model ID and quota. If pip requests a restart, restart and rerun the notebook.

Local alternative with Python 3.11 or 3.12 in a fresh virtual environment

```sh
python -m pip install -r requirements.txt
python -m unittest -q
python bridge.py
```

Supply GEMINI_API_KEY through your local environment. Keep it out of source files. Run python build_studio.py after any code or simulation edits. The notebook contains all required project files.

## Live investigation

Choose **Compare All Three** for one continuous investigation. The top strip follows each stage and shows the model calls at the current playback position. Select an available stage to pause and jump to its first event. Play resumes. Pause and replay affect the presentation only. The server continues the current submission. The tool inspector and Guided view remain available. arXiv and dataset checks appear on the canvas when used.

1. **Traditional LLM** receives the task, selected uploaded passages and basic dataset profile, when present. It writes the same eight-section review in one call. It has no public search, selected tools or revision loop.
2. **Single Agent** investigates independently with a private evidence register. Its search, planning, local tools and possible revisions count toward its own budget.
3. **Multi-Agent Council** starts again from the inputs. The full team covers literature, novelty, methodology, statistics, adversarial review and synthesis. Quick uses a smaller team. Input availability may also change the roster. Specialists share findings within this run.
4. **Independent Judge** gets shuffled A/B/C reviews with their own cited evidence excerpts. It receives no run labels, tool logs, costs or timing. The selected Gemini model performs this separate task. Writing style and content can still reveal the methods. The report auditor runs separately within agentic reviews at Standard or Deep when budget allows.
5. **Quality verdict** opens at the end of playback if you are still on the live screen. For an independent audience vote, open Blind review before the end. Read A/B/C, vote locally and reveal the mapping. The vote does not change the judge.

Individual modes run only the selected architecture. Tools only uses zero model calls. The older two-way Python API and original pilot are retained for compatibility. Use the Studio notebook for this interface.

## Comparison budgets

| Depth | Papers per agentic run | Traditional | Single | Council | Judge | Max calls | USD target | Pages per review |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Quick | 5 | 1 | 3 | 5 | 1 | 10 | 0.18 | Adaptive |
| Standard | 20 | 1 | 7 | 15 | 2 | 25 | 0.25 | Adaptive |
| Deep | 40 | 1 | 12 | 30 | 2 | 45 | 0.50 | Adaptive |

These are ceilings. Calls include query generation, tool decisions, authoring, audits and revisions. Billing is estimated using the selected per-million input and output prices including thinking tokens. Forecasts can differ from actual usage. The judge has reserved call slots and a cost allowance. Disabled or unaffordable scoring leaves reports readable. Standalone Single Agent and Council retain caps of 7, 25 and 45 calls with targets of $0.09, $0.20 and $0.40 respectively. Standalone Traditional uses one call with a Quick target of $0.05. Long outputs and custom model prices can exceed forecasts or cause a budget stop.

## Inputs and tool permissions

| Inputs | Try this | Routing |
|---|---|---|
| Idea | Can early quizzes predict course withdrawal? | Review claims and feasibility |
| Papers | Two related education PDFs | Compare extracted passages |
| Data | A CSV of weekly attendance | Audit columns and suggest questions |
| Idea and papers | Is our proposed method already described? | Compare the proposal with supplied excerpts |
| Idea and data | Are the predictors available at week four? | Assess feature timing and quality |
| Papers and data | Could we evaluate this published method? | Compare documented needs with available columns |
| All three | Is our design distinct and feasible? | Integrate claims, excerpts and data audit |

A public query is separate from the proposal to prevent automatic publication of proposal text. Enter public terms or explicitly enable agent queries in Advanced settings for model runs. Generated searches may disclose details of the input. For sensitive work disable all indexes. Tools only always requires manual terms when using an index. Tools only requires a file or public search. No file is necessary for text-only Gemini review. Without search, novelty is uncertain.

Use Standard or Deep, select **Both systems** under custom tools, and enable the judge in Compare All Three. For literature, select indexes and provide public search terms. To allow additional generated searches, turn on **Let agents write their own search queries**. Leave this off for a fixed public query. Tools only makes zero Gemini calls.

The controller schedules reviewers and prepares files, profiles, existing chart candidates and the initial search. Reviewers can request a batch of compatible actions, observe the returned data, change their next choice or stop. A choice may be skipped to protect the call and cost allowances. No role has a mandatory sequence of tools. Requests use a shared catalog determined by inputs, permissions and depth. The final author independently chooses visuals. Automatic checks and report rendering are separate from discretionary requests.

| Depth | Catalog ceiling | Requests per role | Decision calls per role |
|---|---:|---:|---:|
| Quick | 6 | 2 | 1 |
| Standard | 12 | 5 | 2 |
| Deep | 18 | 10 | 3 |

Catalog actions include source inspection, passage retrieval, quotation checks, numeric context, study grouping, term comparison, document search, public search and aggregate statistics. Tools use fixed Python functions. Numeric columns use one-based positions. Paired tools use complete rows and first minus second. Only request paired analyses for genuine pairs. Model decisions do not establish scientific validity. Similarity uses local TF-IDF and lexical matching and can miss synonyms. The PDF reader uses ranked overlapping passages and has no OCR.

Both systems means Single Agent and Council. Council only limits discretionary tools and custom checks to the Council. Off disables those actions. Index choices are separate. Without public search or uploaded studies an external novelty claim remains unverified. An initial public query can return different records between runs. For tighter control, upload identical documents and disable public search.

## Reading the verdict

The eight tabs cover the overview, capabilities, section coverage, discoveries, evidence, contributions, answer comparison and efficiency. Section coverage counts linked IDs and identifies gaps. Discoveries use literal excerpts matched to the reports. Neither test establishes scientific correctness. A withheld claim indicates failed source validation.

The judge scores correctness (20%), grounding (20%), novelty (15%), rigor (15%), critical scrutiny (10%), coverage (10%), practicality (5%) and clarity (5%). Each score ranges from 0 to 10. A value of -1 means unassessable. The first pass randomizes answer order. A second pass rotates it. For each criterion the mean uses all usable passes, requiring assessable scores for all three answers throughout. Totals are weighted and normalized to 100 over common criteria. At least six must qualify, including correctness and grounding. Equal top totals tie. Missing coverage yields an inconclusive verdict. The judge can be wrong. Report gaps and score changes across passes should inform human review. Model calls, tools and prompts differ, so this is a system comparison, not a controlled estimate of the effect of agent count.

## Publication requirements

The same minimum applies to each full report in every depth. The prompt targets 5,400–6,000 words. Studio counts the summary, section observations and actions. References, matrix cells, headings, charts and captions are excluded. The model output allowance is 24,576 tokens. An allowance cannot guarantee length. Short or structurally incomplete reports remain readable as incomplete drafts, with validation issues. Standard and Deep agentic reviews can request corrections within the available budget. The direct baseline stays at one response. Quick has no revision round.

- The literature matrix includes up to five distinct supported records, with method, data, limitations and comparison. A supplied PDF counts once across pages. Metadata-only records are excluded. Verify uploaded document identity and relevance manually.
- The novelty matrix connects each proposed claim to a comparator, unresolved gap and falsification test. Missing comparator IDs are marked unverified.
- The experimental design covers question, sampling, eligibility, variables, comparisons, validation, analysis, uncertainty, robustness, ethics and stopping criteria. Each row requires an operational specification and rationale.
- Recommendations are ordered by scientific importance. Each requires an action, justification and verification criterion.

Long sections flow across pages and table headers repeat. Page numbers are stamped after layout. A complete structure is not proof of scientific validity. Check claims against the originals and review missing fields before publication.

## Outputs and verification

Open Research outputs for one review or Compare for aligned sections. Each report includes a summary, literature, novelty, data, methods, statistics, weaknesses, contributions, improved proposal and source notes. The viewer supports original PDFs and generated reports. Download before closing. Local PDF rendering adds no Gemini calls. Read Executive for one page, Scientific for three pages and Technical for up to two pages of usage. Full text and evidence remain in Review.txt and Evidence.json. In the combined register, 2-S1 refers to the Single Agent's first record and 3-S1 to the Council's. Each standalone PDF uses its local IDs.

Try a text proposal at Standard with indexes disabled. Expect one direct call and no fabricated study scores. Repeat with public terms and selected indexes. Check the timeline for independent searches. Try the fictional dataset and switch back to Compare All Three for a model run. Verify that charts only use available evidence. Turn off the judge to check the unscored path. Offline tests use simulated model responses and do not establish live model quality.

The implementation starts in bridge.py. trio_review.py schedules isolated runs, validates ratings and prepares downloads. studio.py executes each investigation. council.py defines the Gemini request schema, reporting.py draws final reports and Live.html handles playback. Rebuild with python build_studio.py.

## Privacy and reliability

Only use permitted nonsensitive materials. The runtime receives uploads. Gemini receives the task, selected excerpts, aggregate statistics and column names. Indexes receive search terms and any enabled follow-up query. A generated query can disclose input details. Use Tools only without providers for file processing without external research calls. Colab still runs remotely. Shared links are temporary public endpoints with password protection. Anyone with access may spend quota. Do not save notebook outputs containing credentials. Stop may not cancel an already submitted request. Use demo.close() and disconnect/delete the runtime after use. Remove local temporary exports when done.
