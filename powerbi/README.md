# VietGreen | Power BI project-finance screening

**Evidence is OPEN. Do not approve capital or describe the modeled frontier as a contracted PPA.** Report revision **2026-09-08-r1**, fingerprint `7dc9140a…00e7f8a`. It reads the repository’s current public-input screening, not historical V4/V5.1.3 outputs or a lender underwriting file.

## Open and review (Power BI Desktop on Windows)

1. Keep both model/report folders beside [VietGreen_Project_Finance.pbip](project/VietGreen_Project_Finance.pbip). Use current Power BI Desktop with enhanced PBIR/TMDL support. Open and choose **Refresh**. Embedded, versioned snapshots have no directory parameter, external connection, Service publication or paid custom visuals.
2. **01 Screening and action:** 20 selected out of 54 researched. KPIs reflect 19 technically screened records, 129.853 MW and 148.221 observed GWh. The one Indian technical outlier (2.09 MW / 30.5 GWh) is listed as **TECHNICAL BLOCK** but excluded from economics, capacity/generation KPIs and stress results. In the screening chart, a positive gap means that the higher of modeled sponsor and lender floors exceeds the customer ceiling. None of the 19 eligible records has overlap under this revision; that is a model result, not evidence of actual offer pricing. Avoid allocating capital until transaction evidence is supplied.
3. **02 Project economics and stress:** choose a single project. Cards compare the customer ceiling, binding floor, modeled base minimum DSCR and scenario covenant. The lower register shows both constituent floors and modeled debt capacity (USD m), actions and source ID. Tariffs are VND/kWh; they are not lending terms or normalized portfolio revenue. Compare nine alternatives at the same project, retaining the mode (resized base, fixed contractual principal or no new debt); never add or average coverage ratios. Selecting the blocked project should leave the four cards blank and no scenario rows. Main view does not silently substitute zero.
4. Review the source IDs in [source audit](../public/data/source-audit.json), the [calculation revision](../model/recruiter_revision/README.md), and the linked [project data](../public/data/projects.json). The official-current source SHA and paths are retained by the build for independent QA.

**Desktop acceptance still open.** Before external delivery, confirm native refresh, card/graph/table rendering, selection of an eligible project (exactly nine scenario alternatives), selection of the blocked project (blank cards and no stress rows), readable units and no clipping at Fit to page. Static JSON/field/deterministic source tests are not native M, DAX, or visual-runtime execution.

## Rebuild and audit

Execute at the repo root, Python 3.10+ standard library only:

    python -B powerbi/build.py --check powerbi/project
    python -B powerbi/qa.py --repo .
    python -B powerbi/build.py --write new-vietgreen-powerbi

The build joins controlled site snapshots by project ID and rejects revision drift, missing/duplicate/orphan scenarios, a mismatched gate or financing language, implausible scope and non-preservation of principal where required by the model. It recomputes the frontier check from modeled floors and ceiling, ties screened counts/capacity/generation to the controlled summary, and embeds distinct per-project and per-project×scenario tables. Refresh reads the baked snapshot. Revise the repo input first, verify the model-fingerprint/financial scope, then regenerate and reopen the report.

Styling: Credit Portfolio Monitoring / SME Limit Monitoring design language, native Segoe UI, 1440×900 desktop canvases, navy headings, tinted paper, compact operational cards, explicit amber HOLD treatment. Sources: [Microsoft Power BI Desktop projects](https://learn.microsoft.com/power-bi/developer/projects/projects-overview) and [PBIR format](https://learn.microsoft.com/power-bi/developer/projects/projects-report). No existing site, analysis outputs, workbooks, published report or release changed.

