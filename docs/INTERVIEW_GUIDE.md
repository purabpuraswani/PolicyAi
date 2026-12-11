# PolicyAI technical interview guide

## Documents and extraction

1. **What problem does PolicyAI solve?** It helps a citizen find relevant schemes and locate the original page supporting a result.
2. **What is unstructured input here?** A PDF lays out headings, paragraphs and tables for readers. It rarely supplies named fields that an application can query.
3. **What becomes structured?** Titles, categories, beneficiaries, status, file metadata, page numbers and reviewed policy sections become individually accessible values.
4. **How do you validate a download?** Check the HTTP status and PDF signature, open the bytes, enforce limits, extract readable text and record the SHA-256 digest.
5. **Why keep the original file?** A reviewer can compare extracted language or a table with the exact source used to build the index.
6. **How does PDF parsing work?** PyMuPDF opens the document in memory and extracts text page by page. Page numbering in the interface starts at one.
7. **Why store raw and cleaned pages?** Raw text supports inspection. Normalized whitespace and removal of recurring edge lines reduce noise in the retrieval corpus.
8. **What happens to a scanned PDF?** If the parser finds no readable text, processing records an OCR requirement. No searchable policy is created.
9. **What does chunking accomplish?** A short passage can match an individual question more precisely than a complete government guideline.
10. **Why use overlap?** Up to 40 words carry across adjacent 250-word windows within a section so evidence near a boundary is easier to retrieve.
11. **How are citations kept accurate?** Each chunk stores a document ID and physical PDF page. No chunk spans two pages.
12. **How does structured extraction work?** Regular expressions identify recognized section headings. The parser associates subsequent text with the section and retains a short excerpt with its page number.
13. **What extraction errors can arise?** Tables, running headers, unusual headings and multi-column layouts can yield incomplete or incorrectly grouped text. Administrators can correct fields during review.

## Retrieval and ranking

14. **What does TF-IDF represent?** A term receives more weight when it is important within a passage and less common across the collection.
15. **Why include bigrams?** Pairs such as “skill training” retain phrase information that single words alone lose.
16. **Why remove stop words?** Common English words contribute little to finding the subject of a question.
17. **What is cosine similarity?** It measures the angle between the query and passage vectors. Similar weighted term patterns produce higher scores.
18. **What is fitted, and when?** The vectorizer learns its vocabulary and document frequencies from published chunks. It transforms each new query using those learned values.
19. **Why exclude numerical inputs from query construction?** Ages and incomes are structured constraints. Treating their digits as keywords can retrieve unrelated figures in a PDF.
20. **How do documents become policy recommendations?** Group ranked passages by policy ID, retain up to three per policy, and average their similarity scores.
21. **How does personalization affect ranking?** The profile contributes words to the query. Category agreement and overlap between profile and beneficiary terms supply smaller ranking components.
22. **What happens if occupation is missing?** A missing profile component is excluded, and the remaining available components share the total weight.
23. **Can a high score establish eligibility?** No. Only explicitly configured numerical rules are tested automatically. Other criteria require verification against the source.
24. **How are irrelevant questions handled?** Empty queries or queries without any passage over the configured minimum similarity produce an insufficient-evidence response.
25. **Is this generative RAG?** The app performs retrieval and displays excerpts directly. Generative RAG adds a model that synthesizes an answer from retrieved evidence.
26. **How would you evaluate retrieval?** Label relevant policies and pages for representative questions. Measure top-one policy accuracy, recall at a chosen cutoff and the rate of irrelevant answers. The automated profile tests check five top-ranked policies.
27. **Why keep profile examples?** They make a live demo repeatable and populate editable form inputs. Ranking still runs on the published corpus for every submitted profile.

## Persistence and administration

28. **Why use SQLite?** A local file supplies persistence, transactions and relational joins without an external service.
29. **Why separate policies and documents?** A scholarship can have guidelines and a FAQ. Each source needs its own publication status, metadata and citations.
30. **How does duplicate detection work?** SHA-256 covers the original bytes. A unique database constraint and transactional check prevent a second record for identical bytes.
31. **Can the uploaded filename escape its folder?** The storage path uses a generated UUID filename, and the original name is kept as display metadata.
32. **How is publication enforced?** Retrieval joins chunks to documents and policies and requires published status on both plus successful parsing.
33. **What happens after archiving a policy?** Retrieval excludes the parent and all of its documents. Restoring the parent exposes only documents previously published.
34. **How is stale caching prevented?** Administrative mutations increment a database version in the same transaction. The cached index uses the data directory and version as its cache key.
35. **What survives a restart?** SQLite records, source PDFs and the manifest persist on disk. The search matrix is rebuilt in memory.
36. **What does session state hold?** Current navigation, authentication capability, profile inputs, conversation questions and bookmarks belong to one browser session.
37. **How is administrator access checked?** The login compares password digests and issues a process-local token. Ingestion, review, deletion, archive and rebuild functions check that token.
38. **What do analytics store?** Request timestamps, assistance categories, result counts and processing times. Administrative activity records actions and entity identifiers.
39. **How does batch error isolation work?** Each file has its own ingestion transaction and result row, so a malformed file does not undo successful files.
40. **How do you test publishing dynamically?** Upload a PDF with a distinctive phrase, confirm no retrieval while draft, publish, then query the same phrase. The suite checks this through both the service and Streamlit widgets.
41. **What limits scalability?** Corpus fitting and cosine scoring run locally, and SQLite serializes writes. Larger deployments would need incremental indexing, background ingestion and a multi-user access model.
42. **Which improvement would you prioritize?** Build a larger labeled retrieval benchmark first. Use measured failures to decide whether OCR, better section parsing, synonyms or semantic embeddings would improve citizen outcomes most.

