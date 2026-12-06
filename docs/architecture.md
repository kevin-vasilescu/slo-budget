# Architecture

Data flows: CSV -> validation -> grid/gap filling -> cumulative sums -> window ratios -> burn rates -> fire flags -> episodes -> period status -> checkpoints -> reports.

The evaluation-time convention: interval index i covers [t_i, t_i + interval); its evaluation time is e_i = t_i + interval.
