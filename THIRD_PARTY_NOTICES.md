# Sources and third-party notices

This distribution contains study data and the analysis and visualization pipeline. It excludes the experiment engine, external baseline adapters, model checkpoints, third-party platform source trees, and font files.

## Historical experiment implementations

**CCMO.** The experiment used a NumPy adaptation of the fitness calculation in PlatEMO's [CCMO/CalFitness.m](https://github.com/BIMK/PlatEMO/blob/master/PlatEMO/Algorithms/Multi-objective%20optimization/CCMO/CalFitness.m). The variation operator was adapted to integer node assignments. The search used two 80-member populations and an evaluation budget based on distinct complete records. We acknowledge the BIMK Group and [PlatEMO](https://github.com/BIMK/PlatEMO#copyright). The linked upstream file documents provenance. The historical platform revision was not recorded in this distribution.

- Y. Tian, R. Cheng, X. Zhang and Y. Jin. [PlatEMO: A MATLAB Platform for Evolutionary Multi-Objective Optimization](https://doi.org/10.1109/MCI.2017.2742868). *IEEE Computational Intelligence Magazine* 12(4), 73–87, 2017.
- Y. Tian, T. Zhang, J. Xiao, X. Zhang and Y. Jin. [A Coevolutionary Framework for Constrained Multiobjective Optimization Problems](https://doi.org/10.1109/TEVC.2020.3004012). *IEEE Transactions on Evolutionary Computation* 25(1), 102–116, 2021.

**C-TAEA.** The original experiment used [pymoo](https://pymoo.org/) 0.6.1.5 with rounded continuous variation for discrete placement labels. Neither pymoo nor PlatEMO is required to analyze the archived observations.

- J. Blank and K. Deb. [pymoo: Multi-Objective Optimization in Python](https://doi.org/10.1109/ACCESS.2020.2990567). *IEEE Access* 8, 89497–89509, 2020.

## Analysis environment

NumPy and Matplotlib support the statistical and plot-data calculations. The full analysis also uses Pillow, ReportLab and PyMuPDF. Install dependencies separately from the requirements files. Each package remains subject to its own terms. Figures use local system fonts where available and can fall back to DejaVu Serif from Matplotlib.

GitHub Copilot assisted with statistical and visualization scripts and the arrangement of components and connectors in Figure 1. OpenAI Codex assisted with archive preparation, documentation, portability changes and verification scripts.

## Reuse

This file documents provenance. It does not grant rights to third-party implementations. No blanket software or data license is specified for this archive. Please contact the authors about reuse beyond the rights otherwise available to you.
