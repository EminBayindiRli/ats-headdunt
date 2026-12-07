# Candidate Matching Engine

**Normalises, de-duplicates and ranks candidate profiles against hiring criteria, and explains every score.**

![python](https://img.shields.io/badge/python-3.11-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688) ![tests](https://img.shields.io/badge/tests-61%20passing-brightgreen)

Recruiters get candidate data from many places, in many shapes: `Sr. SWE` vs. `Senior Software Engineer`, `reactjs` vs. `React.js`, the same person exported twice from two systems. This engine turns that mess into one clean, ranked list, and for every candidate it shows **why** they got their score.

```
criteria → [source] → normalise → de-duplicate → score → rank → UI / JSON API
              ↑
   pluggable input (file today, any API tomorrow)
```

## What it does

- **Normalise.** Expands title abbreviations (`Sr. SWE` → `senior software engineer`), canonicalises skills (`reactjs` / `React.js` → `React`, `k8s` → `Kubernetes`), splits locations into city and country, and computes years of experience from job history **without double-counting overlapping positions**.
- **De-duplicate.** Merges multiple records of the same person. With no shared ID it falls back to fuzzy name + company matching, and the richer record wins.
- **Score.** A weighted 0–100 score with a **per-criterion breakdown** whose contributions add up to the total. The UI shows the breakdown as is, so "why did this candidate get 87?" always has an answer.
- **Store nothing.** No database. Results live only in server memory for a TTL, and no personal data is written to disk.

## Example

Searching for a *Senior Backend Engineer* (must have Python, PostgreSQL, Kubernetes; nice to have FastAPI, Redis; 5+ years; Istanbul) over four synthetic records:

```
fetched 4 → 3 after de-duplication (1 merged) → 3 ranked in 19 ms
```

The duplicate record of the top candidate was merged into one profile (its extra `Redis` skill was kept). A partial match looks like this:

| Criterion | Weight | Contribution | Why |
|---|---:|---:|---|
| Position | 25 | 2.50 | `Software Engineer` vs. `Senior Backend Engineer`, 64% similar |
| Must-have skills | 40 | 26.67 | 2 / 3 matched, missing: Kubernetes |
| Nice-to-have skills | 15 | 0.00 | 0 / 2 matched |
| Experience | 12 | 11.60 | 4.9 years, 0.1 years below the range |
| Location | 8 | 0.00 | Izmir, not Istanbul |
| **Total** | **100** | **40.8** | |

Scoring rules worth knowing:

- Fuzzy similarity below 60 counts as unrelated; a skill counts as present at ≥ 85 similarity after canonicalisation.
- Experience outside the range loses points linearly and reaches zero 3 years out.
- Missing experience data gets a **neutral** half score rather than a penalty, and the note says so.
- `strict` mode eliminates candidates missing any must-have skill instead of only penalising them.
- Weights are configurable per search and do not need to sum to 100; the score is normalised.

> The web UI and the score explanations are in Turkish; the table above is translated.

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # Linux/macOS: cp .env.example .env
uvicorn app.main:app --reload
```

- Web UI: <http://127.0.0.1:8000>
- API docs: <http://127.0.0.1:8000/docs>

| Endpoint | Purpose |
|---|---|
| `POST /api/search` | Run a search with `SearchCriteria`, returns ranked candidates with breakdowns |
| `GET /api/searches/{id}` | Fetch a stored result while its TTL is alive |
| `GET /api/source` | Which source is connected and whether it has data |
| `DELETE /api/memory` | Drop every stored result immediately |

## Connecting data

The repository ships **without a data provider**, on purpose: where candidate data comes from is a legal decision (consent, data-protection law, platform terms), not a technical one, so it is left to the organisation using the engine.

**1. Drop a file** (JSON, JSONL or CSV):

```json
[
  {
    "id": "1",
    "fullName": "Jane Doe",
    "positions": [
      { "title": "Senior Java Developer", "companyName": "Company", "startDate": "2017-01-01" }
    ],
    "location": "Istanbul, Türkiye",
    "skills": ["Java", "Spring Boot"]
  }
]
```

**2. Point to it in `.env`:**

```
SOURCE_FILE=data/candidates.json
```

**3. Different field names?** Edit [`config/mapping.yaml`](config/mapping.yaml), no Python changes needed:

```yaml
full_name:
  - fullName
  - firstName + lastName      # concatenation
current_title:
  - positions[0].title        # list index
  - jobTitle
```

Each target field lists candidate paths; the first non-empty one wins.

### Writing a new source

To read from an API instead of a file, implement the `CandidateSource` interface. The engine does not change.

```python
class MySource(CandidateSource):
    @property
    def capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(name="my-source", description="...")

    async def search(self, criteria) -> AsyncIterator[RawCandidate]:
        for row in ...:
            yield RawCandidate(payload=row, source="my-source")
```

Then register it in `_BUILDERS` in [`app/sources/registry.py`](app/sources/registry.py). For HTTP sources, [`app/transport/ratelimit.py`](app/transport/ratelimit.py) is ready to use: token bucket, exponential backoff with jitter, `Retry-After` support and a retry wrapper.

## Tests

```bash
pytest -q        # 61 passed
```

Covered: field mapping, normalisation (dates, experience, canonicalisation), de-duplication, scoring (breakdown adds up to the score, elimination, alias matching), the end-to-end pipeline, the in-memory TTL store and the rate-limiting layer.

## Project structure

| Path | Responsibility |
|---|---|
| `app/sources/base.py` | `CandidateSource` interface, the pluggable entry point |
| `app/sources/file_source.py` | Neutral file input (JSON / JSONL / CSV) |
| `app/sources/mapping.py` | Field mapping driven by `config/mapping.yaml` |
| `app/processing/normalize.py` | Title / skill / location / experience cleaning |
| `app/processing/dedup.py` | De-duplication and record merging |
| `app/matching/scorer.py` | Weighted scoring with explanation breakdown |
| `app/transport/ratelimit.py` | Ready-made infrastructure for HTTP sources |
| `app/store.py` | In-memory TTL result store (never persisted) |
| `app/pipeline.py` | Orchestration |
| `app/api.py` / `app/web.py` | JSON API / HTML UI |

## Design decisions

- **Explainability over a black box.** A recruiter has to defend a shortlist. Every point in the score is traceable to one criterion and one sentence.
- **Privacy by construction.** Not persisting data is simpler and safer than securing a database of personal profiles.
- **Configuration over code.** New data shapes are handled in YAML, so non-developers can connect a new export.

---

Emin Bayındırlı · [codeb.tech](https://codeb.tech)
