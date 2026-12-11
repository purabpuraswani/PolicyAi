# PolicyAI
**Intelligent Government Policy Discovery & Recommendation Platform**  
Discover. Understand. Empower.

PolicyAI turns policy PDFs into a local, page-cited knowledge base. Citizens can describe a need, compare ranked schemes, inspect an original PDF, ask a question and bookmark policies for the session. Administrators can ingest several sources at once, edit extracted information and control exactly which documents are published.

## Run the included demo

On Windows 11, open `run.bat` and visit [the Citizen Portal](http://localhost:8501). This workspace includes a populated SQLite database, the six source PDFs, two separate synthetic upload fixtures and a configured virtual environment. The app uses local files at runtime. External source links require internet access.

Choose **Admin Portal** in the workspace selector. The password for this installation is in the project's local `.env` file. Keep this file private. To change it, set `POLICYAI_ADMIN_PASSWORD` and restart the server. You can also configure this key in `.streamlit/secrets.toml`. The app compares password digests in constant time and gives the authenticated session a process-local capability. Every management function checks that capability.

## Fresh Windows installation

1. Install 64-bit Python 3.14 with the Windows Python launcher.
2. Run `setup.bat` from the project directory. It creates `.venv`, installs the pinned dependencies, initializes SQLite, validates and indexes the available seed PDFs, and generates the synthetic fixtures. Allow network access during setup.
3. Copy `.env.example` to `.env` and set a private administrator password. With no password configured, citizen access is available and the admin sign-in page explains setup.
4. Run `run.bat`. The equivalent commands are below.

~~~powershell
.\.venv\Scripts\Activate.ps1
python -m streamlit run app.py
~~~

The scripts also work using `.venv\Scripts\python.exe` directly if PowerShell activation is restricted. The app binds to localhost. Stop it with Ctrl+C in the launch terminal.

## Data and provenance

The initial collection has five schemes and six PDFs. The scholarship FAQ is a supporting source for the scholarship policy. The requested education.gov.in links returned HTTP 404 during setup. The downloaded replacements are the PDFs linked by the National Scholarship Portal. The dataset manifest records original and resolved URLs, failed attempts, document and policy IDs, timestamps, versions, filenames and SHA-256 digests. [Dataset manifest](data/dataset_manifest.json) · [National Scholarship Portal directory](https://scholarships.gov.in/All-Scholarships)

| Scheme | Local source edition |
|---|---|
| PM-USP Central Sector Scholarship | Guidelines applicable from academic year 2022–23 and FAQ 2025–26 |
| PM-KISAN | Operational guidelines revised 21 June 2019 |
| PM Vishwakarma | Implementation guidelines v30.0 |
| PMAY Urban 2.0 | September 2024 guidelines |
| PMKVY 4.0 | Scheme guidelines 4.0 |

The editions may precede subsequent amendments. Each citizen card identifies its source classification and links the original publication. Read the applicable edition and current official requirements before making an application decision.

## Project map

| Location | Responsibility |
|---|---|
| `app.py` | Streamlit entry point, workspace selection, session login, theme |
| `ui/citizen.py` | Discovery, profiles, recommendations, details, guest bookmarks and passage search |
| `ui/admin.py` | Batch upload, review, lifecycle management, index inspection, analytics |
| `core/store.py` | Transactions, authorization, file storage, publication and corpus revision |
| `core/parser.py` | PDF validation, page extraction, normalization, section detection and overlapping chunks |
| `core/search.py` | Cached TF-IDF index, passage scoring, policy grouping and anonymous event counts |
| `scripts/` | Official dataset acquisition and synthetic fixture generation |
| `data/` | SQLite database, manifest, original PDFs and separate demonstration files |

## From PDF to recommendation

The ingestion service checks size and signature, opens the PDF, enforces a page limit, and extracts page text. It rejects encrypted or damaged files and flags documents without readable text for OCR. SHA-256 identifies exact duplicates. A generated filename prevents uploaded names from determining storage paths. New uploads start in the review queue. The trusted seed script uses the same ingestion and publication functions.

The parser keeps both raw and cleaned pages. It removes repeated edge lines, recognizes selected English section headings and splits each page into passages of up to 250 words with up to 40 words of overlap. The review screen shows the original, extracted fields, source metadata and passages. Administrators can add explicitly verified age or income limits with a source page. Numeric profile data is checked against those rules separately from text retrieval.

Search requires **both** the policy and its source document to be published. TF-IDF uses English stop words and word unigrams and bigrams. Cosine similarity ranks the passages. The mean of the three strongest qualifying passages per policy supplies the text score. The final ranking combines 75% text similarity, 15% category agreement and 10% beneficiary/profile word overlap. Missing components are omitted and their weights redistributed. A minimum passage score suppresses weak matches. Questions return direct excerpts with document names and PDF pages. Relevance scores do not estimate approval probability.

Publishing, editing, archiving and deletion change a SQLite revision number. The next search uses the new revision to rebuild the in-memory index. An archived parent hides its published documents, while restoring the parent exposes only sources that were individually published. Save Draft removes the selected document from public retrieval. A supporting source can be reviewed independently.

## Administration and persistence

Upload documents under **Upload Documents** and select either a new or existing policy for each file. Set the source classification to **Synthetic** for the two files in `data/demo_documents`. Check each field and open the original before publishing. Use **Policy Management** to unpublish or archive a policy, restore published sources or delete an individual document after confirmation.

SQLite uses foreign keys, parameterized values, WAL mode and transactions. Back up the entire `data` directory with the server stopped so database rows and PDF files stay together. Bookmarks, conversations and personal inputs live in Streamlit session state. The database records aggregate recommendation events (time, category, result count and processing time). Uploads, publications and other administrative changes create activity records.

## Verification and maintenance

~~~powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python scripts\seed_dataset.py
.\.venv\Scripts\python scripts\generate_demo_pdfs.py
~~~

The test suite checks PDF validity, duplicate handling, authentication, draft isolation, multi-source grouping, archive/restore, deletion, disk persistence, the five profile rankings and Streamlit navigation. The widget-based upload test publishes a synthetic source in an isolated temporary database and retrieves it through citizen chat. The dataset integrity and ranking tests require the official seed collection.

`.env.example` lists configurable size, page, chunk and similarity limits. The offline index is fitted on first use and refreshed on a corpus revision change. Manual rebuild and CSV export are available under **Knowledge Base**.

## Limitations

English lexical retrieval can miss paraphrases or return passages sharing keywords in a different context. Extracted headings can be incomplete, and text order in tables or multi-column layouts can change. Review the cited physical PDF page. Image-only files require external OCR. Rules without an explicitly reviewed numerical constraint require human verification. A new browser session loses guest bookmarks and history. The design targets one trusted local administrator and a small corpus. Multi-user roles, distributed search and automated policy-version reconciliation are outside this MVP.

[Five-minute demonstration](docs/DEMO_SCRIPT.md) · [Technical interview guide](docs/INTERVIEW_GUIDE.md)

