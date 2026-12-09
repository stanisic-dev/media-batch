# 6. In-window confirmations and toasts instead of native message boxes

- Status: accepted
- Date: 2026-12-09

## Context

`QMessageBox` looks different on every OS, ignores the app theme, and blocks the event loop with a nested loop —
which in a batch tool means progress stops drawing while the question is open.

## Decision

`ConfirmOverlay` dims the window and shows a themed card with two buttons; Esc or a click on the backdrop cancels,
focus is trapped in the card and returns afterwards. `Toast` shows short notices in the corner and fades out.
File and folder pickers stay standard dialogs (with the Qt widget implementation for a consistent look).

## Consequences

- The batch keeps running and drawing while a question is open.
- Both themes apply to every message; the tests can click the buttons directly.
- Any new confirmation must use `ConfirmOverlay.ask()`; the PR template has a checkbox for it.
