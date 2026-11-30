# Deep History — Stickman Direction & Acceptance

This guide adapts selected production principles from [kaomei/stickman-video-director](https://github.com/kaomei/stickman-video-director), especially its B1 Minimal Handdrawn direction and production-QA guidance. The upstream project is MIT licensed; no upstream media assets or runtime scripts are copied here.

## Visual identity

- Use a consistent 2D hand-drawn stick-figure family: slender, stable proportions, fine slightly irregular dark outlines, restrained near-white/paper backgrounds and a faint grid only when it supports the scene.
- Lock character identity within each story. Change pose, gaze, stance, hands, props and expression to communicate the action; do not reuse one worried face or one generic pose for every beat.
- Keep scenes simple and legible. One dominant action or idea per shot, with purposeful negative space and a clear visual payoff.
- Prefer real hand-drawn objects, maps, timelines, artifacts and evidence marks over decorative dashboards or piles of logos.
- Avoid photorealistic cutaways, 3D-looking characters, random style shifts and unexplained changes in line weight or color.

## Renderer implementation

The Deep History Phase 3 pipeline now uses the local `shared.production.stickman` renderer for its visual layer. It creates native-ratio 2D artwork with a consistent slim stick-figure character, purposeful whole-body poses, a story-cued prop/setting, warm paper, fine ink lines and a restrained accent palette. Portrait and landscape compositions are authored separately; the renderer does not stretch one ratio into the other.

The first implementation is deliberately deterministic and local: Pillow draws the scenes and the existing FFmpeg renderer adds camera movement, narration, subtitles and the final H.264/AAC encode. It does not call a paid image or video model, scrape other creators' footage, or present generated illustrations as archival evidence. The keyword-to-action mapping is a starter director, not a substitute for factual research or final human visual review. Future iterations can add the full scene-plan, asset-layer and motion-review stages from the upstream Code Engine workflow.

The upstream project is used as a design reference; no upstream scripts or media assets are vendored. Its MIT attribution is retained below.

## Story and pacing

- Give the opening 30 seconds a dedicated hook pass: a clear question, surprising visual, meaningful action and a reason to continue.
- Plan each shot against the narration. Use a visible action, object interaction, evidence insert or meaningful state change; do not create motion just to fill time.
- Use short in-scene labels sparingly. Keep them distinct from the subtitle layer.
- Allow object close-ups, maps and evidence shots without forcing a character into every frame. Character presence is a guide, not a quota.
- Keep historical claims grounded in sources. Label dramatized reconstructions and illustrative scenes so they cannot be mistaken for documentary footage.

## Delivery contract

- Target 9:16, 1080×1920 for vertical shorts unless the production brief explicitly specifies another format.
- Keep captions readable, correctly timed and inside safe margins. Avoid covering faces, hands, artifacts or important evidence.
- Keep narration, music, sound effects and ambience on deliberate, separately reviewable tracks. Use only audio with documented rights and retain attribution.
- Preserve source provenance for archival media. Use only public-domain or compatible Creative Commons footage; retain creator, license and source URL in the asset record and include required attribution in the description/credits.
- Do not publish automatically. A preview/sample must pass visual and audio review; final delivery remains subject to the existing OpsHub approval gate.

## Acceptance checklist

1. Character proportions, line style and palette remain consistent across all shots.
2. Every shot advances the story or clarifies evidence; no filler motion or unsupported historical claims.
3. The opening hook works with sound on and off.
4. Narration is intelligible and synchronized; music/SFX do not mask speech.
5. Captions are accurate, readable and safely positioned.
6. No black frames, missing assets, placeholder images, frozen frames or accidental aspect-ratio changes.
7. The exported file is actually played back and reviewed; a successful FFmpeg exit code alone is not acceptance.
8. Source and license metadata are retained for every archival asset.
9. Approval is explicit before any public publishing.

## Upstream attribution

Adapted from the B1 Minimal Handdrawn and production-QA guidance in [Stickman Video Director](https://github.com/kaomei/stickman-video-director), Copyright © 2026 Stickman Video Director contributors, MIT License. See the upstream [LICENSE](https://github.com/kaomei/stickman-video-director/blob/main/LICENSE).
