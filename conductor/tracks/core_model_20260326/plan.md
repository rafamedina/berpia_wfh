# Implementation Plan: Core Telework Model and Calendar View

## Phase 1: Model Definition & Security

- [~] Task: Define the `teletrabajo.calendario` model.
  - [ ] Add `employee_id`, `date`, and `state` fields.
  - [ ] Implement basic Odoo constraints and defaults.
- [ ] Task: Configure basic security access.
  - [ ] Update `ir.model.access.csv` to allow users to read/write their own records and managers to oversee all.
- [ ] Task: Conductor - User Manual Verification 'Phase 1: Model Definition & Security' (Protocol in workflow.md)

## Phase 2: Calendar View & Actions

- [ ] Task: Implement the Calendar View.
  - [ ] Define the `<calendar>` record in XML.
  - [ ] Ensure integration with the backend menu.
- [ ] Task: Add basic request actions.
  - [ ] Implement Python methods for submitting and approving requests.
- [ ] Task: Conductor - User Manual Verification 'Phase 2: Calendar View & Actions' (Protocol in workflow.md)
