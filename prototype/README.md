# Knæeksperten prototype

Open locally: `python -m http.server 5180 -d prototype`, then go to http://localhost:5180

- Design: the "Varm" mood (sand, terracotta, Fraunces + DM Sans). `?lang=en` opens the English version.
- The 3D story ("Metoden") is a pinned stage. The section is 4 screens tall, scroll progress picks the step, the text swaps in place, and a 1–4 progress line fills as you go (tap a number to jump). On phones it's progress line on top, 3D box in the middle, a short text card at the bottom. A text-over-3D variant was tested and dropped, because it hid the ankle and foot that steps 3–4 are about.
- DA/EN toggle in the header. English text lives in `data-en` attributes in index.html.
- The 3D scene (`body3d.js`) uses real anatomy from BodyParts3D (© DBCLS, CC BY 4.0; credited in the footer), in the "Lys røntgen" look picked from the reference board (`/reference/`).
  - Pipeline: `3d/blender/make_manifest.py` → `build_base.py` → `export_web.py` writes `assets/3d/body.glb` (Draco, ~0.8 MB). `render_studies.py` renders the stills used on the board and as loading/fallback posters (`assets/3d/steps/`).
  - The knee glow and the "magnifying lens" are done live in the shaders (shared uniforms in `body3d.js`). Story steps, cameras and highlights are in the `STEPS` table.
- ⚠️ The anatomy and cause claims in the 3D story (knee ↔ foot/ankle ↔ hip ↔ lower back, the old ankle sprain example) come from Caspar's own text on fysplus.dk, but he must sign off on them.
- The reviews section is deliberately empty placeholders. Use real Google reviews only.
- All booking buttons go to EasyMe: https://ezme.io/c/na/of4I (the free consultation link from the current site).
- "Inde i knæet" (`knee3d.js`): interactive knee close-up. Bones are BodyParts3D; menisci, cruciate and collateral ligaments and tendons are modelled in Blender from measured bone landmarks (`3d/knee/build_knee.py` → `assets/3d/knee.glb`, 47 KB). They're an illustration, not segmented anatomy, so Caspar must check them. A paid medical model can replace them later.
- Logo: the original Knæeksperten mark redrawn as a vector in the warm palette (`tools/make_logo.py` → `assets/logo/`, wordmark in DM Sans outlines). Sheet: `/reference/logo.html`.
