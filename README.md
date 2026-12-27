# DataSurvive AI

**Catch data loss before shipping an Android Room migration.**

DataSurvive runs migration SQL against synthetic records in an in-memory SQLite database. It compares the resulting rows with the originals so you can see which records disappeared or changed, even when the SQL ran successfully.

**Version 0.4.0 · Beta** &nbsp; | &nbsp; **Python 3.11+** &nbsp; | &nbsp; **Local dashboard**

![Dashboard showing 211 of 240 synthetic rows preserved across demo migrations](docs/images/dashboard.png)

## Try the demo

From the repository root on Windows, run these commands in PowerShell with Python 3.11 or newer.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\datasurvive.exe demo
.\.venv\Scripts\datasurvive.exe dashboard
```

On macOS or Linux, use the following commands.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
datasurvive demo
datasurvive dashboard
```

Open [the local dashboard](http://127.0.0.1:8765/) and expand a run under **Recent activity**. Stop the server with Ctrl+C when finished.

The demo deliberately includes broken migrations. Run A preserves all 40 records. Run B preserves 30 of 40. Compare their reports to see how missing data appears in the results. Run E demonstrates an execution failure.

## Check a migration

1. In **Projects**, import the supplied [1.json](schemas/1.json), [2.json](schemas/2.json), [1-2.sql](schemas/1-2.sql) and [datasurvive.yml](schemas/datasurvive.yml) together from the schemas folder. The sample renames `note` to `journal`.
2. Choose the migration under **New scan** and start a scan. Change the seed or data profile to explore additional cases.
3. Open **Issue review** to inspect findings. Use **Reports** to export evidence or **Fix Center** to review a candidate SQL change where supported.

<details>
<summary>View the dashboard on a narrow screen</summary>

<img src="docs/images/mobile.png" width="320" alt="Mobile navigation, migration statistics and preservation trend for a separate demo session">

</details>

## Repository guide

| Directory | Contents |
| --- | --- |
| [datasurvive](datasurvive/) | CLI, verification engine, dashboard and bundled examples |
| [schemas](schemas/) | Synthetic Room exports and sample migration |
| [android](android/) | Android Room fixture and instrumentation tests |
| [tests](tests/) | Python regression tests |
| [vscode](vscode/) | Experimental editor extension |
| [.github/workflows](.github/workflows/) | Pull request checks using the local [composite action](action.yml) |

## Development

Inside an activated virtual environment, install the development dependencies and run the suite.

```bash
python -m pip install ".[dev]"
python -m pytest -q
datasurvive test --all-versions --directory schemas --threshold High
```

See [Contributing](CONTRIBUTING.md) for the development workflow. The included pull request workflow uploads generated reports as GitHub Actions artifacts. Review its inputs and artifact access before enabling it for private projects.

## Scope and privacy

- The dashboard runs locally with AI disabled. The demo and core scans require no model API key.
- Synthetic checks cover the supplied SQL, fixture data and configured rules. Validate real Android migrations separately with Room instrumentation tests.
- Use reviewed inputs only. Keep private exports, local history, reports and SQL diffs out of Git. Store private inputs outside the repository.
- Read [Security](SECURITY.md) and [Privacy](PRIVACY.md) before using the tool with your project.

