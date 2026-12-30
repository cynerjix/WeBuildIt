---
name: mobile-performance
description: Use when building or testing anything that affects frame rate, memory or phone usability (maps, models, VFX, UI). Includes the read-only quality audit that testers can run in Studio.
---
# Phone-first performance

Budgets: `vault/design/perf-budget.md`. Check them with `tools/quality_audit.luau`.

## Run the audit (testers, critic, anyone)
1. Read `tools/quality_audit.luau` and pass its FULL contents, unchanged, to the Studio run-code tool
   (testers are only allowed to run this exact file; any edit gets blocked).
2. It returns JSON: `counts`, `over` (budget breaks), `lighting`, `ui.problems` (tiny buttons, small text,
   off-screen UI on a 667x375 phone), `style` (fonts, colors, materials in use), `verdict`.
3. Report every `over` and `ui.problems` line with the owner: map/parts → modeler, particles → vfx,
   UI → ui, lights/post effects → modeler/cinematic. Write results to vault/playtests/<date>.md.

## Phone check in Studio
- If the MCP can switch the device emulator, test a small phone (landscape) and a tablet. If not, the
  audit's UI section is the phone check; also screenshot and look at it as if it were 4 inches wide.
- Touch: every action must work without a keyboard (ContextActionService buttons or on-screen buttons).
- Main buttons within thumb reach (bottom corners), nothing important under the jump button (bottom-right).

## Builders
- Reuse meshes; anchor + weld decoration; CastShadow off on small props; CanTouch/CanQuery off on decoration.
- Pool VFX and projectiles. Keep emitter Rate low and Lifetime short; a burst (`:Emit(n)`) beats a high Rate.
- UI: design at phone size first, Scale sizes + UIAspectRatioConstraint, TextScaled with UITextSizeConstraint.
- StreamingEnabled on; big maps split into areas.
