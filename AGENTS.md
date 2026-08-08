# Chill Workspace

Repository knowledge starts at `.agent/state/implementation/INDEX.md`.
Subtrees may define stricter `AGENTS.md` files.

## Channel perception mandatory context

Before changing any Channel/plugin ingress, OpenClaw inbound turn handling,
observation, history, queue merging, senses, Cave rendering, mentions, or the
OpenClaw-to-runner bridge, read both:

- `.agent/state/implementation/channel-perception-boundary.md`
- `.agent/state/implementation/inbound-observation.md`

The governing boundary is: Channel plugins stay unchanged for Chill perception
requirements; Chill-owned adapters consume raw events at a shared OpenClaw
core seam; ordered mention semantics stay inline in canonical Markdown.

Do not add Plugin-specific perception patches, unordered message-level mention
flags, or a new cross-Channel content schema without first updating the
decision record and its evidence.
