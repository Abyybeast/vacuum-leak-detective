# Vacuum Leak Detective: one-pager

**Problem.** A vacuum chamber that pumps down too slowly costs tool time, and the cause is not obvious: a real leak, high outgassing, a virtual leak, a degraded pump or a restricted line all make the chamber slow. Engineers tell them apart with experience and a rate-of-rise test.

**What I built.** A physics simulator of a two-stage pump-down (roughing pump + turbo) with the rate-of-rise test, based on the gas-balance equation from O'Hanlon's *A User's Guide to Vacuum Technology*. I used it to generate 10,000 simulated chambers, each with realistic variation and one fault, and trained a classifier to name the fault from noisy gauge curves. Around it: an interactive browser demo in MATLAB style, a parametric FreeCAD model of the chamber whose dimensions drive the simulator, an ISO technical drawing, and Blender renders produced on two machines in parallel.

**Results.**
- A gradient-boosting classifier identifies the fault in 87.7 % of 2,000 unseen test chambers, against 64.1 % for a rule-based baseline.
- The weakest class is real_leak (79.0 % recall), which is often confused with outgassing, the same ambiguity engineers face in a short rate-of-rise test.
- A laptop and an always-on Mac mini split the work: the Mac generates the 10,000-chamber dataset in 8.7 s, and rendering in parallel on both machines was 1.62x faster than the faster machine alone.

**Skills shown.** Vacuum physics (gas loads, conductance, effective pumping speed), numerical ODE solving (SciPy, stiff solvers), feature engineering and scikit-learn classification with honest held-out evaluation, Python packaging and testing (uv, pytest), a JavaScript port checked against Python, parametric CAD and technical drawing (FreeCAD), rendering (Blender Cycles), and a two-machine workflow (git, SSH, Syncthing).

**Limitations.** Simulated data only, one fault per chamber, lumped single-volume model. The next step is validation against logged data from a real tool.

Afif Cahya Kautsar · Physics (UGM) · Semiconductor Vacuum Process Program (Da-Yeh University)
