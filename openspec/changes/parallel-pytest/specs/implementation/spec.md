## ADDED Requirements

### Requirement: ci_check runs the tests in parallel
Each pytest pass that `ci_check` runs SHALL distribute its tests across worker processes, one
per available CPU.

#### Scenario: Pytest passes
- **WHEN** `ci_check` runs its pytest check
- **THEN** every pytest command it runs carries `-n auto`
