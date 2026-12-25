# Resume-Builder → Bedrock Migration Brief

## Assignment

You are taking over as the developer responsible for migrating **Resume-Builder** into this newly created **bedrock-test-app** repository.

Treat this as a real application migration, not a demo or a superficial file-copy exercise. Your goal is to produce a working, maintainable application that preserves the useful behaviour of the reference application while using Bedrock as its application foundation.

The repositories are:

- **Target application:** `JonKirkpatrick/bedrock-test-app` (this repository)
- **Template / infrastructure source:** `JonKirkpatrick/bedrock`
- **Reference application:** `JonKirkpatrick/Resume-Builder`

The reference repository is the original project that inspired Bedrock. It contains established application behaviour and design decisions worth preserving. The purpose of this exercise is to determine how naturally that application fits on the template, and to expose any genuine gaps in Bedrock.

## Most important constraint: do not casually change Bedrock

**Do not modify the `JonKirkpatrick/bedrock` repository as part of this task.**

Work in this target repository. Treat Bedrock as a published template and use its existing capabilities as intended. Do not make changes to the template merely to make this migration more convenient, and do not copy application-specific functionality into the framework.

If you encounter friction:

1. First determine whether the issue is a misunderstanding, an application integration problem, a missing application-level implementation, or a genuine limitation in Bedrock.
2. Look for a reasonable solution within the application before proposing a template change.
3. If a Bedrock change appears genuinely warranted, document the problem and the smallest plausible improvement in this repository. Do not implement that change in Bedrock.
4. Keep the application moving where possible. Record a blocker clearly if it truly prevents progress.

The owner will review the findings separately and decide whether Bedrock should change. This repository is an intentionally disposable migration/test project, so you have latitude to experiment, refactor, and recover within this repository. That latitude does **not** extend to the Bedrock source repository.

## First steps

Before making substantial changes:

1. Read the target repository's `AGENTS.md` and follow its instructions.
2. Read the Bedrock `README.md`, `ARCHITECTURE.md`, and relevant documentation under `docs/`. Inspect the actual implementation when documentation is insufficient.
3. Inspect the reference application's source, tests, README, configuration, and project history where useful. Understand its features and runtime assumptions before deciding how to port them.
4. Inspect the initialized state of this repository. If the Bedrock template's one-time initializer has not yet been run, review `bedrock-init.toml`, verify the intended application identity for this project, and use the documented initialization process. Do not blindly rerun an initializer or bypass its safeguards.
5. Establish a baseline: record the starting commit, inspect the working tree, and run the relevant existing checks before changing code.

Do not assume that a file or feature exists merely because it is mentioned in older documentation. Verify the current repositories.

## Migration goals

Port the Resume-Builder application into the Bedrock structure while preserving its meaningful functionality. At minimum, investigate and account for the reference application's:

- Resume bucket and profile data model and YAML loading/validation.
- Job-description matching and selection behaviour.
- Gap reporting and match-score inspection, where present.
- Manual selection, ordering, and preset workflows.
- JSON import/export and bucket-fingerprint safeguards.
- Resume preview and PDF generation through the LaTeX toolchain.
- Saving generated LaTeX and JSON artifacts.
- Frontend interactions, styling, and browser workflow.
- Existing tests and important edge cases.

This is a migration, not an invitation to redesign the product without cause. Preserve user-visible behaviour and useful existing design choices unless a change is necessary for compatibility, correctness, security, or maintainability. Where behaviour is intentionally changed, explain why in the migration record.

### Respect Bedrock's application boundaries

Bedrock should own recurring desktop-application infrastructure. The application should own its domain logic, API routes, interface, data model, and application-specific dependencies.

Use Bedrock's intended mechanisms for:

- Application identity and initialization.
- FastAPI application integration and routes.
- Frontend resource packaging and serving.
- Desktop launch and local server lifecycle.
- Operational configuration and per-user writable paths.
- Packaging and distribution workflows.

Do not duplicate Bedrock infrastructure inside the application. Conversely, do not force resume-domain logic into Bedrock just because it is reusable in this one application.

Keep the browser-based development workflow working if it is supported by the current Bedrock architecture, as well as the native desktop workflow.

### Private migration data (explicitly authorized)

The owner has intentionally copied the real, private YAML assets required for this migration into **`private_migration_artifacts/`** in this repository. This is deliberate: the migrated application must be exercised against the owner's actual Resume-Builder data so its behaviour can be compared meaningfully with the original application.

You are authorized to read and use these assets locally for migration, integration, and end-to-end testing. Do not treat their presence as an accidental leak, remove them, replace them with fictional data, or make the application silently fall back to sample data instead. Preserve the directory and its intended availability throughout this exercise.

The repository is private and temporary, but the contents remain confidential:

- Do not copy YAML contents, personal details, contact information, employment history, or other private values into Markdown documentation, commit messages, issue text, test output snapshots, screenshots, logs, or final summaries.
- Documentation should refer to asset filenames and describe schemas/behaviour without reproducing personal values.
- Do not create additional tracked copies of the private assets elsewhere in the repository. Keep generated outputs and temporary exports out of version control.
- Inspect `.gitignore` and the current Git index. The owner has already adjusted and pushed the repository state to accommodate these assets; do not undo that arrangement or accidentally change their tracking status. Ensure newly generated sensitive files remain ignored.
- Do not transfer these assets to the public Bedrock template repository, external services, or any other repository.
- Never include credentials, tokens, or unrelated machine-specific configuration in the migration.

Where automated tests need stable, shareable fixtures, use synthetic data. Use the private assets for local end-to-end validation, and report only non-sensitive outcomes (for example, that the real-data workflow completed successfully).

## Required engineering practices

- Work incrementally; prefer coherent, reviewable changes over one enormous rewrite.
- Keep application code, tests, documentation, and configuration aligned.
- Reuse and adapt reference tests where practical, adding tests for integration behaviour and any changed assumptions.
- Run formatting, linting, type/static checks (if configured), and the complete relevant test suite.
- Exercise the browser launch and native desktop launch.
- Test application shutdown and immediate relaunch.
- Validate PDF generation with the real LaTeX toolchain when available; distinguish mocked tests from a real end-to-end PDF build.
- Validate packaging using the current Bedrock packaging workflow, including a clean-install or installed-artifact smoke test where feasible.
- Do not claim a platform, packaging target, or end-to-end path is verified unless you actually exercised it. Record the OS, Python version, commands, and outcomes.
- If an environment limitation prevents a check, record exactly what was and was not verified.

Do not conceal failures. A useful failure report is a success for this exercise if it identifies a real weakness and gives enough evidence to reproduce it.

## Required documentation and reporting

The quality of the engineering record is a first-class deliverable. Write clear, polished Markdown that another developer could use to understand the work without reading the entire conversation or reconstructing events from commits.

Create and maintain the following documents in this repository:

### 1. `docs/MIGRATION_PLAN.md`

Create this before the main implementation. It should capture:

- The reference application's verified feature inventory.
- The relevant Bedrock architecture and integration points.
- The proposed migration approach and target structure.
- Data/privacy considerations.
- A staged implementation and validation plan.
- Initial risks, assumptions, and open questions.

Update it when the plan materially changes. Do not turn it into a diary.

### 2. `docs/MIGRATION_LOG.md`

Maintain a chronological, concise but substantive engineering log. Record meaningful stages, not every trivial edit. For each stage include:

- Date (local date is sufficient).
- Objective and work completed.
- Important implementation decisions and their rationale.
- Friction encountered, how it was resolved, and whether it exposed an application issue or a possible Bedrock limitation.
- Tests/checks run and their actual outcomes.
- Relevant commit hashes when available.

Record successes too. In particular, identify cases where Bedrock provided a capability cleanly and saved implementation effort. Those are important evidence that the template is working as intended.

### 3. `docs/BEDROCK_GAP_ANALYSIS.md`

This is the key evaluation document for the template owner. Maintain a structured register of every meaningful point of friction that might indicate a Bedrock shortcoming, as well as notable strengths.

For each potential gap, record:

- A short title and unique identifier (for example, `BG-001`).
- Status: observed, investigated, workaround available, proposed, resolved in application, or not a Bedrock issue.
- The concrete use case and expected behaviour.
- What actually happened, with relevant files/APIs/commands and reproducible evidence.
- Why the issue is or is not attributable to Bedrock rather than application code, external dependencies, or environment.
- The workaround used, if any, and its cost or complexity.
- The smallest reasonable Bedrock improvement, if one is justified.
- Impact and priority, without exaggeration.

Also maintain a **Bedrock strengths** section. Record successful integrations and infrastructure that required little or no application-specific adaptation. Include evidence and explain what work Bedrock avoided.

Be intellectually honest. Do not manufacture gaps to make the exercise look useful, and do not label every integration task a template deficiency. A clean integration is valuable evidence. A workaround is not automatically proof of a Bedrock defect.

### 4. `docs/VALIDATION_REPORT.md`

Record final validation in a concise, reproducible form:

- Environment details (OS, architecture where relevant, Python version, toolchain versions).
- Exact commands and results.
- Automated test results.
- Browser and native desktop smoke-test results.
- PDF generation results, distinguishing mocks from real builds.
- Packaging and clean-install results.
- Known limitations, unverified areas, and outstanding defects.

### Documentation quality

Use clear headings, informative tables where they help, concise technical prose, and links to relevant source files/commits. Distinguish observed facts from hypotheses and recommendations. Keep documents current as work progresses; do not leave all reporting until the end. Avoid vague claims such as "works perfectly" or "fully tested."

## Suggested execution sequence

You may adjust the sequence when repository evidence warrants it, but document material deviations.

1. **Reconnaissance:** inspect both projects, record baseline state, inventory features and dependencies.
2. **Initialize and establish the Bedrock application:** complete the intended template initialization and verify the untouched scaffold works.
3. **Plan and map:** write the migration plan and map reference components to Bedrock integration points.
4. **Port domain/backend:** move and adapt application logic and API routes while preserving behaviour.
5. **Port frontend and resources:** integrate the interface and static assets using Bedrock's resource conventions.
6. **Port data/configuration safely:** establish example data, local data configuration, generated-output paths, and ignore rules.
7. **Tests and behaviour parity:** adapt/add tests and resolve regressions.
8. **Desktop and PDF integration:** verify browser/native workflows, shutdown, LaTeX generation, and file handling.
9. **Packaging:** use Bedrock's current packaging workflow and perform the strongest clean-install checks the environment supports.
10. **Review and report:** inspect the final diff, remove accidental personal/generated material, update all documents, and provide a final summary with remaining issues.

## Scope and decision-making

You are authorized to make the changes needed in **bedrock-test-app** to complete the migration, including restructuring, refactoring, adding dependencies, and modifying project configuration.

You are not authorized by this assignment to:

- Push changes to `JonKirkpatrick/bedrock`.
- Modify Bedrock through a submodule, vendored copy, or other indirect route.
- Quietly weaken Bedrock's tests or checks to make the migration pass.
- Hide a compatibility problem by disabling a feature or test without documenting and justifying it.
- Claim success for checks that were not run.

If a proposed Bedrock improvement is important, document it here with a minimal example and a recommendation. Keep the target application implementation as clean as reasonably possible without making speculative framework changes.

Use sensible engineering judgment and keep moving. Do not stop to ask the owner about routine implementation choices. Escalate only when a decision is genuinely blocking, risks exposing private data, or would cause an irreversible change outside this disposable target repository.

## Completion criteria

The task is complete when:

- Resume-Builder's core functionality has been migrated and is usable in the Bedrock application.
- The target application follows Bedrock's intended architecture rather than carrying a parallel copy of its infrastructure.
- Relevant tests and checks pass, or failures and environmental limitations are clearly documented.
- Browser/native desktop behaviour and packaging have been exercised to the extent the environment permits.
- The four required Markdown documents are present, accurate, and useful.
- The Bedrock gap analysis distinguishes actual template shortcomings from ordinary application integration work and records meaningful successes.
- The authorized assets in `private_migration_artifacts/` remain intact and usable in this private test repository; no private values have been duplicated into documentation, logs, screenshots, or unrelated tracked files, and no assets have been transferred to the public Bedrock repository.
- A final report summarizes what was migrated, what was verified, what friction was encountered, and what Bedrock changes (if any) should be considered separately.

**The objective is not to prove Bedrock is perfect. The objective is to discover, through a genuine application migration, what Bedrock makes easy, what it makes difficult, and what it should become.**
