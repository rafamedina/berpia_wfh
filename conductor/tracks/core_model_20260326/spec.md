# Specification: Core Telework Model and Calendar View

## Goal

Implement the foundational data model for telework requests and a corresponding calendar view in the Odoo backend.

## Requirements

- Define `teletrabajo.calendario` model with fields:
  - `employee_id` (Many2one to `hr.employee`)
  - `date` (Date)
  - `state` (Selection: draft, requested, approved, rejected)
- Ensure basic security access for users and managers.
- Implement an interactive calendar view to visualize and request telework days.

## Acceptance Criteria

- [ ] Users can create telework requests via the calendar.
- [ ] Requests are correctly linked to the logged-in employee.
- [ ] Basic calendar view displays different colors based on request state.
