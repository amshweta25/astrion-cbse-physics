# ASTRION — Interactive 3D Astrophysics Textbook (Blender Project)

**ASTRION** is an educational 3D space-science & physics textbook scene built in **Blender 5.3** based on the ASTRION platform presentation. It transforms abstract astronomy and physics equations into interactive, animated 3D textbook plates.

## Project Files

- [`astrion_physics_textbook.blend`](astrion_physics_textbook.blend) — Complete animated Blender scene with 5 educational chapters, starfield world, EEVEE lighting, cameras, and embedded interactive UI panel.
- [`cbse_physics_simulations.blend`](cbse_physics_simulations.blend) — Source Blender file containing all 8 CBSE Class 6–12 animated physics simulations.
- [`build_cbse_simulations.py`](build_cbse_simulations.py) — Builds and exports the 8 CBSE simulations directly from Blender to `.glb` models in `web/assets/models/`.
- [`web/`](web/index.html) — Interactive CBSE Class 6–12 Physics website (HTML, CSS, JS, Three.js, local JSON curriculum, Planet Creator, quizzes, and Space Assistant).
- [`build_astrion_scene.py`](build_astrion_scene.py) — Reproducible master build script for `astrion_physics_textbook.blend`.
- [`astrion_chapters.py`](astrion_chapters.py) — Geometry, physics animations, shaders, and textbook plaques for Chapters 1–5.
- [`astrion_utils.py`](astrion_utils.py) — Shared procedural materials, 3D vector arrows, beveled textbook cards, and Blender 5.3 helpers.
- [`astrion_panel.py`](astrion_panel.py) — Blender 3D Viewport Sidebar (`N`-Panel → **ASTRION** tab) for chapter switching and live Planet Creator physics calculations.

---

## Textbook Chapters

### Chapter 01 — Solar System & Kepler's Laws (`Cam_01_Solar_System`)
- **Concepts**: Heliocentric orbital motion, Kepler's 3rd Law ($T^2 = \frac{4\pi^2}{GM}a^3$), orbital velocity ($v = \sqrt{GM/r}$), centripetal gravitational force ($F_g \perp v$), axial tilt, and the Habitable Zone ($0.95\text{–}1.37\text{ AU}$).
- **Visuals**: Glowing Sun, 8 tilted planets with polar axis pins, Earth-Moon system with velocity/gravity force vectors, Habitable Zone ring, Asteroid Belt, Saturn & Uranus rings.

### Chapter 02 — Planet Comparison & Gravity Lab (`Cam_02_Gravity_Lab`)
- **Concepts**: Planetary radius comparison ($R/R_\oplus$), surface gravity ($g = GM/R^2$), Weight vs. Mass ($W = mg$), and parabolic free-fall jump height ($h_{\max} = v_0^2 / 2g$).
- **Visuals**: Full 8-planet scale lineup alongside 4 graduated jump-height columns (**Moon**, **Mars**, **Earth**, **Jupiter**) with animated 60 kg test spheres and gravity force vectors.

### Chapter 03 — Solar & Lunar Eclipses (`Cam_03_Eclipses`)
- **Concepts**: Syzygy alignment, **Umbra** (total shadow) vs. **Penumbra** (partial shadow), tangent optical rays, Rayleigh scattering (Blood Moon), and the Moon's $5.1^\circ$ orbital inclination.
- **Visuals**: Dual-tier optical diagram showing Solar Eclipse totality on Earth and Lunar Eclipse Blood Moon immersion inside Earth's Umbra.

### Chapter 04 — Black Holes & Spacetime Curvature (`Cam_04_Black_Hole`)
- **Concepts**: General Relativity spacetime curvature well, Schwarzschild radius ($R_s = 2GM/c^2$), Photon Sphere ($1.5\,R_s$), rotating superheated Accretion Disk, and Relativistic Polar Jets.
- **Visuals**: $60 \times 60$ warped coordinate wireframe funnel, zero-reflection Event Horizon, glowing Einstein halo, animated spiral plasma disk, and polar jets.

### Chapter 05 — Interactive Planet Creator (`Cam_05_Planet_Creator`)
- **Concepts**: Bulk density & radius scaling ($g = \frac{4}{3}\pi G\rho R$), escape velocity ($v_{\text{esc}} = \sqrt{2gR}$), axial tilt, and exoplanet archetypes (Rocky Terrestrial, Lava Super-Earth, Cryogenic Ice World).
- **Visuals**: Gimbal-mounted customizable exoplanet rig + 3 reference exoplanet specimens.

---

## How to Use in Blender

1. Open `astrion_physics_textbook.blend` in Blender.
2. To enable the interactive **ASTRION** sidebar:
   - Open the **Scripting** workspace (or Text Editor), select `astrion_panel.py`, and click **Run Script** (`Alt+P`).
   - In the **3D Viewport**, press `N` and click the **ASTRION** tab.
3. Use the **Textbook Chapters** buttons to jump directly between chapters, press **Play / Pause Simulation** (or `Space`) to watch the 240-frame physics animations, and customize the Chapter 5 exoplanet live!

### Rebuilding from CLI
```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python build_astrion_scene.py
/Applications/Blender.app/Contents/MacOS/Blender --background --python build_cbse_simulations.py
```

---

## CBSE Class 6–12 Interactive Website (`web/`)

Run the local web server and open **http://localhost:4175**:
```bash
cd /Users/shweta/Documents/astrion/web
npm install
python3 -m http.server 4175
```

### CBSE Grade Coverage (NCERT Aligned — 105 Quiz Questions, Solved Numericals & Exam Tips)
- **Class 6** (*Light, Shadows, Motion, Circuits & Magnets*): Umbra/Penumbra shadow & eclipse simulator (`cbse_06_shadows_eclipse.glb`) + 15 CBSE questions.
- **Class 7** (*Motion, Time, Heat, Electromagnets & Mirrors*): Simple Pendulum $T = 2\pi\sqrt{L/g}$, live SHM wave & stopwatch (`cbse_07_pendulum_motion.glb`) + 15 CBSE questions.
- **Class 8** (*Solar System, Force, Pressure, Friction & Sound*): Orbiting 8-planet Solar System + Force/Pressure lab (`cbse_08_solar_system.glb`) + 15 CBSE questions.
- **Class 9** (*Gravitation, Newton's Laws, Work, Energy & Sound*): Mass vs. Weight ($W = mg$) & Jump Height Comparator (`cbse_09_gravity_lab.glb`) + 15 CBSE questions.
- **Class 10** (*Optics, Electricity & Magnetism*): Live Convex Lens Ray Diagram & Glass Prism VIBGYOR dispersion (`cbse_10_optics_lens_prism.glb`) + 15 CBSE questions.
- **Class 11** (*Projectile Motion, Rotational Dynamics & Gravitation*): Projectile trajectory plot ($30^\circ, 45^\circ, 60^\circ$) (`cbse_11_projectile_motion.glb`) + **Interactive Planet Creator** + 15 CBSE questions.
- **Class 12** (*Bohr Atom, Wave Optics, EMI & Black Holes*): Bohr Hydrogen energy transition diagram (`cbse_12_bohr_atom.glb`) & Black Hole Spacetime Well (`cbse_12_black_hole.glb`) + 15 CBSE questions.

### Interactive Features
- **3D Click-to-Inspect**: Click any component inside the Blender 3D simulation to highlight it and read its NCERT physics explanation.
- **CBSE Physics Arcade**: 4 playable physics challenges (*Pendulum Clock Tuner*, *Lunar Probe Jump*, *Projectile Cannon Target*, *Bohr Photon Sniper*) with animated verification and +50 XP rewards.
- **Audio Textbook Tutor**: Click **Read Aloud** to hear chapter summaries hands-free.
- **Quiz Modes**: Switch between **All 15 Questions** and **One-by-One Challenge**, track streaks, and reset quizzes anytime.
