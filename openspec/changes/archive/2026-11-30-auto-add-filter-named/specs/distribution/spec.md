## MODIFIED Requirements

### Requirement: Project UI actions are printed, not performed
A run SHALL print, as `manual`, enabling the template's built-in workflows the linked Project
lacks or has disabled — naming only those, and for *Auto-add to project* the template's filter
`is:issue,pr is:open` — and, while a linked Project other than the template
has the template's `Area` options or no `Area` field, replacing the options and area views with
the consumer's own, naming `--area` for the template's options; and `init` SHALL issue no
command that changes the visibility or the workflows, nor, without `--area`, the fields or views.

#### Scenario: Manual actions
- **WHEN** a confirmed run without `--area` completes after copying and linking the template Project
- **THEN** its output carries the `project-workflows` and `project-areas` `manual` rows, the workflows row names `Auto-add to project` with the filter `is:issue,pr is:open` and no other workflow, the areas row names `--area`, and no command it issued changes a Project's visibility, workflows, fields or views
