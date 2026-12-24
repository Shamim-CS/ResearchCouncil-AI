# ResearchCouncil AI · Studio
[Open Studio in Colab](https://colab.research.google.com/github/Shamim-CS/ResearchCouncil-AI/blob/studio-research-v9-1/Studio.ipynb) · [Notebook source](Studio.ipynb) · [Original pilot](ResearchCouncil_AI.ipynb)
## V9.1 tool decisions

Use Standard or Deep, select **Both systems** under custom tools, and enable the judge in Compare Both. For literature, select indexes and provide public search terms. To allow additional generated searches, turn on **Let agents write their own search queries**. Leave this off for a fixed public query. Tools only makes zero Gemini calls.

The controller schedules reviewers and prepares files, profiles, existing chart candidates and the initial search. Reviewers can request a batch of compatible actions, observe the returned data, change their next choice or stop. A choice may be skipped to protect the call and cost allowances. No role has a mandatory sequence of tools. Requests use a shared catalog determined by inputs, permissions and depth. The final author independently chooses visuals. Automatic checks and report rendering are separate from discretionary requests.

| Depth | Catalog ceiling | Requests per role | Decision calls per role |
|---|---:|---:|---:|
| Quick | 6 | 2 | 1 |
| Standard | 12 | 5 | 2 |
| Deep | 18 | 10 | 3 |

Catalog actions include source inspection, passage retrieval, quotation checks, numeric context, study grouping, term comparison, document search, public search and aggregate statistics. Tools use fixed Python functions. Numeric columns use one-based positions. Paired tools use complete rows and first minus second. Only request paired analyses for genuine pairs. Model decisions do not establish scientific validity. Similarity uses local TF-IDF and lexical matching and can miss synonyms. The PDF reader uses ranked overlapping passages and has no OCR.

Open **Live investigation** for requests, brief purposes and observations. **Quality verdict → Contributions** shows accepted and rejected findings, review attempts, evidence IDs and direct citations. A citation indicates use and does not prove correctness. Unavailable tools and unmatched quotes cannot generate verified discoveries. An overall score needs six paired dimensions including correctness and grounding. Direct quotes are matched against the answer, without semantic verification.

In Compare Both the independent reviewer receives the final shared public papers. It cannot extend the search after the Council has finished. Local discretionary results are isolated by side and disclosed to the judge. Council-only access and unequal budgets can confound comparisons. Disable generated queries for a fixed literature sample. Evidence.json records the decision history and tool results. Treat downloaded evidence as sensitive. Controllers limit calls and forecast cost, but actual billing can differ.

## V9.1 verification guide

1. Use **Compare Both**, Standard, **Both systems** and the blind judge for a comparison with equal access to dataset tools. Keep all indexes off for the first test.
2. Paste “In a macro F1 pilot, this raised recent Logical Impact from 0.48 to 0.90 and recent Mitigation from 0.53 to 0.85. On older Logical Impact CVEs, the baseline is ahead (0.87 vs 0.79).” Open Research outputs, then Statistical analysis. Check +0.42, +0.32 and −0.08 in both reports. Open PILOT for source passages. These are reported values. No underlying predictions were verified.
3. Check Contributions for the number of findings per role and select a role for possible section matches. Matches use shared words and can miss paraphrases. Evidence.json includes the original findings, revision history and remaining flags. Logs distinguish unavailable tools, missing inputs, local checks and model calls.
4. Repeat with public search terms and a selected provider. If you allow generated queries, Gemini can generate the first phrase when terms are empty, plus up to two Standard or three Deep follow-ups. A lexical filter removes some unrelated records. Review the cited excerpts manually. Inputs go to Gemini even with indexes disabled in model modes.
5. Inspect audit status separately from the judge score. Incomplete indicates missing sections or interrupted work. Provisional indicates unresolved checks, missing literature or missing independent clearance, including Quick runs. Checks passed means the configured checks found no outstanding issue. It does not certify scientific validity. The judge can still give low ratings. No points are added for agent count.

The local extractor accepts selected English F1 constructions with explicit decimal pairs and an F1 marker on the same page or in the proposal. Ambiguous ranges, tables, other metrics and unusual language may be missed or misinterpreted. Check the source passage and direction. The reported chart is a logged fallback when the statistical section has space and no agent-selected figure. The PDF provides a numerical table even with charts off. Both final reports use 6 pages for Quick, 8 for Standard and 10 for Deep. Long prose and references may be condensed. Use the on-screen report for complete wording.

## Live V3.3 interface · walkthrough

Run Studio.ipynb in a fresh Colab session. For a free functional check, select Tools only, leave indexes empty and press **Try a dataset · no key**. Review the consent text and start. Expect 1 late row out of 6, 1 shared subject and a 50 percentage point recall gap. No Gemini key is needed for this check.

For literature, select arXiv and enter a public keyword query. The Python search controller sends the query, parses Atom, ranks and deduplicates records. The activity view reports each provider as it returns. A failed search does not establish an absence of research. The adversarial reviewer can request a follow-up. A single-agent run can retry when no study excerpt was returned. No simulation records are used as fallback.

For a scored review select Compare Both, Deep, enable the blind judge under Advanced settings and disable follow-up searches. Deep leaves more call capacity for evaluation, particularly with datasets. After completion, open Blind review and vote before inspecting named reviews. Quality verdict shows eight AI ratings, each from 0 to 5. The judge sees randomly ordered answers, proposal and evidence in a separate call to the same model. Its judgment can be biased. A missing or invalid rubric produces no score graph. The audience ballot is local to the session. Open Capabilities to inspect the complete rubric.

### Local dataset tools

Use CSV or the first XLSX sheet. Headers must match the following names. The controller automatically runs compatible checks. The checks use Python without Gemini. A positive hours_from_cutoff value indicates a row recorded after the chosen prediction time. Use one row per observation. For split overlap, include subject_id and split values train or test. For the recall comparison, use split, group, actual and predicted. The last two fields are binary (0 or 1). Use held-out predictions. The denominator for each group is its actual positive test count. The range is the maximum minus minimum recall among eligible groups. Small counts make this estimate unstable.

Council only adds CHECKS to specialist and judge evidence and excludes it from General. Both systems supplies it to both. Off skips custom checks. All modes keep basic aggregate profiling. The Python controller routes the calculations. This is a workflow comparison. It does not establish the causal effect of agent count.

### Interface and events

Studio.ipynb launches bridge.py. The Gradio login opens Live.html through the authenticated studio-live route. The browser posts inputs and selected settings to studio-run. Python streams progress from studio.investigate as newline-delimited JSON. Final reports are returned to the tab. Download before starting another investigation or refreshing. One investigation runs at a time.

Live investigation uses the V3.3 network and guided view. Python controls routing, parallel literature searches and automatic data checks. The application converts recorded actions into handoffs on the canvas. Playback can trail the server. Pause, step and replay affect only the visualization and cannot cancel spending. Turn on the side panel to see requests, results and memory. Code snippets illustrate how calls work. The run uses the Python files in the notebook.

Quality verdict, Blind review, Report and Logs and cost read the current investigation. The eight live rubric ratings use the V3.3 weights. The audience vote is stored only in the current tab. Report includes links to the sources and local PDF exports. Simulation.html remains available separately as the offline demonstration. It is never loaded into the live run.

## First run

Sign in to GitHub through Colab if asked. Alternatively download Studio.ipynb from GitHub and upload to Colab. Use a fresh CPU runtime. Add GEMINI_API_KEY in Secrets and enable notebook access for Gemini reviews. Set the model ID in Settings to one available to your account. Run all, then open the share link with the temporary researcher login. No GPU is needed.

Try **Tools only**, select Crossref and enter public terms such as “peer feedback higher education”. Confirm the sharing notice and start. Open Report for records and Logs and cost for provider status. With a key, enter a proposal and select **Compare Both**. Read the answers in Blind review, then inspect Quality verdict and Report. Use Report to download any reports you want before stopping. If a provider fails, try another provider or retry later. For permission or model errors check the secret, model ID and quota. If pip requests a restart, restart and rerun the notebook.

Local alternative with Python 3.11 or 3.12 in a fresh virtual environment

```sh
python -m pip install -r requirements.txt
python -m unittest -q
python bridge.py
```

Supply GEMINI_API_KEY through your local environment. Keep it out of source files. Run python build_studio.py after any code or simulation edits. The notebook contains all required project files.

## Research depth

| Preset | External papers retained | Gemini calls | Feedback rounds | USD target |
|---|---:|---:|---:|---:|
| Quick | 5 | 7 | 0 | $0.03 |
| Standard (default) | 20 | 25 | 2 | $0.20 |
| Deep | 40 | 45 | 3 | $0.40 |

Limits apply per submission across both sides of Compare Both. Single Agent uses one initial author call plus optional tool decisions, planning and quality checks. Tools only uses none. Search requests are separate from Gemini calls. Indexes can return more candidates than the retention limit. Uploaded PDFs have separate limits. Feedback needs selected indexes, explicit opt-in and a new query. Slots for counterevidence are reserved when enabled, so a run may use fewer papers. Previously admitted papers stay in the packet.

Quick uses Statistics for datasets or Literature otherwise, plus Methods, Challenge and Chair. Compare Both substitutes the independent reviewer for Methods in Quick. Standard reserves calls for Chair and the independent baseline. Chair examines additional search results directly when review capacity is limited. With spare capacity, Challenge or both Novelty and Challenge run again. Deep permits up to three such rounds. Limits are ceilings, not quotas.

Open Logs and cost for token details. Costs use USD per million tokens at $0.30 input and $2.50 output including thinking for gemini-3.5-flash-lite. Supply positive rates for any custom model. Before each call a local estimate uses serialized bytes divided by three plus 600 input tokens and 1,500 assumed output tokens. If this exceeds the remaining target the run stops and exports partial results. Reported totals minus prompt tokens count as output, including thinking once. Missing counts use estimates. The ledger in Evidence.json records each call. This is an estimate, not a billing ceiling. Actual usage can exceed projections, especially for large outputs. Free allowances, caching discounts, provider fees and failed calls are not reconciled. See [Google pricing](https://ai.google.dev/gemini-api/docs/pricing).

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
  H -->|Optional searches| I[Reassess novelty and challenge]
  H --> J[Chair]
  I --> J
  F --> K[Independent general reviewer]
  J --> L[Benchmark]
  K --> L
```

The three routes are deterministic Python functions and branches. They share one evidence packet. They do not run three independent planning models. Review roles share one selected model. Execution is sequential. External indexes may run concurrently. The controller chooses tools except for opt-in follow-up queries proposed by Challenge.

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

In Standard and Deep, Literature and Novelty activate for text, PDFs or selected indexes. Statistics also reviews study design without a table. Challenge and Chair are scheduled in every council. Reassessment depends on available calls. Earlier reviews retain their original context. Check IDs against all retrieved records. No automated dataset discovery, model training or arbitrary code execution is included.

## Code guide and evidence

- evidence.py collects up to five items per index from Crossref, PubMed, OpenAlex, Semantic Scholar and arXiv. SQLite deduplicates titles and DOIs. Character TF-IDF ranks textual overlap. OpenAlex may require OPENALEX_API_KEY.
- council.py defines model prompts, response schemas and context selection. The packet includes up to 40 external records depending on depth and eight PDF excerpts. S1 identifies a retrieved record, D1p2 means document 1 page 2, and DATA contains aggregates.
- studio.py streams progress and displays actual assignments, responses and activity. Expand role cards for their instructions. The How it works tab exposes Python source. Review.txt summarizes the investigation. Evidence.json includes the run log, proposal, evidence, tool statistics and individual responses.
- PDF input supports four unlocked text-based documents up to 12 MB and 80 pages each. Only the first 12,000 cleaned characters per page are indexed. No OCR. CSV or first-sheet XLSX up to 8 MB, 10,000 rows and 100 columns. Checks include missingness, duplicates, numeric medians and exploratory Spearman correlation for the first two numeric columns when applicable. Associations do not establish causation.
- Simulation.html is a separate interactive design demonstration. It uses illustrative readmission findings even when inputs change. Use the built-in example. Avoid entering real data because the simulation may save input state locally. The live interface uses Gradio components, with no scripted metrics.

## Evaluating the comparison

Compare Both uses a separate general call after the council on the final evidence packet. The general call does not see council answers. For a fixed-packet comparison disable follow-up search. Dashboard seconds measure each group including streaming overhead, excluding initial retrieval. Token counts rely on provider reporting. Model calls are not budget matched. No expert scores, dollar costs or verified citation rates are inferred. Returned IDs are checked for existence only. Summary claims may be unsupported. Check original sources.

For an empirical study hold out proposals, freeze packets, rotate run order, add a budget-matched iterative single-agent condition and score blinded responses with an expert rubric. Report paired differences, uncertainty, valid citation support, false objections, elapsed time and usage. No superiority is established here.

## Privacy and reliability

Only use permitted nonsensitive materials. The runtime receives uploads. Gemini receives the task, selected excerpts, aggregate statistics and column names. Indexes receive search terms and any enabled follow-up query. A generated query can disclose input details. Use Tools only without providers for file processing without external research calls. Colab still runs remotely. Shared links are temporary public endpoints with password protection. Anyone with access may spend quota. Do not save notebook outputs containing credentials. Stop may not cancel an already submitted request. Use demo.close() and disconnect/delete the runtime after use. Remove local temporary exports when done.

## Reports and benchmark
Open Report after an investigation. Choose Read PDF for Executive, Scientific or Technical. PDFs in the top bar opens the same reader on every screen. Use the dropdown to change documents, jump to a page, zoom or expand the reader. Download is optional. Review.txt and Evidence.json remain available. Each PDF is created from that run. No additional model request is required. An incomplete run may have fewer results.

- Executive gives the verdict and main score difference on one page.
- Scientific shows up to five pages with ratings, coverage, activity and selected excerpts as available.
- Technical summarizes usage, evidence and run status in up to two pages. Full details remain in Review.txt and Evidence.json.

Benchmark ratios divide council values by single values. Times exclude initial shared retrieval. English terms are matched locally against final summaries, findings and actions. The overlap section is a keyword aid, not a semantic or factual judgment. It cannot establish how many contributions were delivered. No human expert grades are generated.

The judge is enabled by default in the Live interface. Under Compare Both it asks the selected Gemini model to critique two randomly ordered final answers and the evidence. The role labels are withheld during evaluation. Content can still reveal origin. A/B mapping and evaluator usage are recorded separately. Compare Both reserves one generation for the enabled judge before scheduling reviews or feedback. Quick has a smaller panel. Standard and Deep reserve remaining capacity for audit and revision. The dollar target still applies. Deep offers more room. Failed or skipped evaluations are visible in Activity. Cost totals include the evaluation. The two comparison columns exclude it.


## Reading and evaluating a run

Use Read beside an uploaded paper or choose PDFs from any screen. Before sharing permission, the browser can display a selected PDF locally if it supports PDF embedding. The page reader sends the file to the authenticated Python runtime for each uncached page. It uses PyMuPDF and caches up to four rendered pages per document in the tab. It makes no model calls. Browser view is useful for text selection and search. The reader remembers its own page and zoom for each document while the tab remains open. A citation like D1p2 opens the first submitted PDF at page 2. External records link to their publication pages. No third-party PDFs are fetched automatically.

Quality verdict opens on Overview. Select a chart or one of eight tabs to inspect scores, coverage, discoveries, evidence, contributions, answer pairs and efficiency. Overall, criteria and capability profile display model ratings. Requirements, findings, coverage and weaknesses show the judge's annotations on a 0–3 depth scale. Quotes must match text in the corresponding answer. Topic matches are separate keyword signals. Contributions shows actual specialist output and shared citation IDs. These IDs cannot prove which specialist caused a final finding. Final assessment and cost views show the reviewer text and resource tradeoffs. Blind review randomizes audience labels separately from the judge and maps the vote back to the correct system.

Weights are scientific correctness 20%, evidence grounding 15%, novelty analysis 15%, rigor 15%, critical thinking 10%, request fulfillment 10%, actionability 10% and clarity 5%. Both sides use only dimensions with valid ratings for both answers. The weighted mean is multiplied by 20. Missing judge results are never replaced by sample scores. An extra evaluation uses one Gemini request if capacity allows. Its longer response may cost more than the previous five-rating version. Viewer and export actions do not call Gemini.

## V9.1 research outputs

Run Studio.ipynb in a fresh runtime. In Compare Both, use Blind review first if you want to vote before seeing the author labels. Research outputs displays each final answer independently or aligns both by section. The same answers and selected chart values go to the evaluator. In single-system modes only the completed report appears. Tools only produces no model-authored answer.

The General and Chair calls each produce a summary and eight structured sections. Local code builds the source register from their citations. The application checks evidence IDs, selected numeric claims, repeated observations and study excerpt availability. The linked records still need verification. Report and the PDF reader include Single Agent.pdf and Council.pdf when those answers exist. Both use the same page plan and an 18-point current page / total page footer. The existing depth selector controls length.

| Depth | Pages | Layout between the assessment and evidence register |
|---|---:|---|
| Quick | 6 | Four paired sections covering all eight research topics |
| Standard | 8 | Paired literature and novelty, four individual analyses, paired contributions and proposal |
| Deep | 10 | One page per research topic |

The first page includes a decision and summary. The final page lists audit issues and references. For Quick it also includes the reported F1 table when available. Select a linked study ID to open its source. The page layout runs locally without extra model requests. Executive, Scientific and Technical exports retain their previous lengths.
 The screen retains the full text if a long section is shortened for print.

### How figures enter the answer

With custom checks enabled, the eligible specialist sees a list of compatible local tools. It can request up to two in its normal response. The controller runs the selected Python functions, records the request and result in the event stream and passes the computed chart data to the Chair. The Chair chooses up to two, four or five supported figures by depth, associates each with a section and interprets the underlying values. The browser and PDF use those same numbers. An empty selection is valid. No arbitrary model code executes.

Council only keeps these tools on the council side. Under Both systems the independent reviewer can also request tools. Python computes compatible aggregates independently and the agent chooses which to plot and interprets them in that response. Off disables research charts. Presentation charts in Quality verdict are independent. Rendering charts is local. Tool decisions can cost additional calls. Larger structured outputs and aggregates can increase token usage.

- Binary tools require actual and optionally predicted with 0 and 1. The confusion matrix and recall use 1 as positive. With split, only test rows qualify. Without split, all rows qualify.
- Group recall requires group and two to six groups with positives. Groups are numbered in first-positive order. Small samples need caution.
- Timing uses hours_from_cutoff across all splits. Missingness counts all uploaded rows by column position.
- The publication chart uses up to six recent distinct years from retained records at tool execution. It measures the search sample only.

To test, load the built-in dataset, choose Compare Both and Deep, and ask to investigate missed positives, group recall and feature timing. Enable the judge for scored comparisons. Models can decline charts when inappropriate. The activity stream shows actual selections.

### V9.1 audit and interpretation

Quick runs local checks. Standard and Deep request an isolated audit per completed draft when funds permit. A separate call of the configured model receives one anonymous draft and its authorized evidence. Standard allows two revisions per author and Deep allows three, followed by fresh checks as capacity permits. The auditor never receives the other answer. The blind judge rates the resulting pair separately. These roles share a base model and can share biases. An audit cannot certify truth or novelty. Check remaining audit flags, particularly missing studies, inconsistent percentages and unsupported citations. The application checks IDs and withholds invalid references. It cannot establish semantic support automatically.

When authorized, STAT1 computes binary metrics from actual and predicted, with class 1 positive. The majority baseline uses the observed class mix, and the Wilson recall interval assumes independent rows. Group names are masked. Numerical displays are descriptive, not proof of generalization. Literature comparisons require retrieved study excerpts. Use a public query with an index enabled for literature discovery. Metadata alone cannot establish a gap.

Both author calls see compatible chart aggregates under Both systems. A selected chart is drawn locally. Seaborn handles matrices, Matplotlib renders printable plots, Plotly provides interactive bars from the authenticated Python runtime and Graphviz draws proposed workflows. Install the Graphviz dot executable if missing outside Colab. Graphs have data fallbacks. No extra visualization controls are required. Adaptive exports condense long prose and references. Research outputs retains the full text.

Standard and Deep cost more than V8 when the auditor or revisions run. The ledger itemizes audit and revision calls separately from the original generation. The judge has a reserved call when enabled. Budget forecasts can still stop generation. The efficiency view includes each side’s audit, specialist follow-ups and revisions. Shared planning and the judge are reported separately. Never interpret a single comparison as proof of superiority.
