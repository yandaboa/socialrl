#!/bin/bash
# LOCAL: regenerate the tables and figures for the Nov 30 2026 runs from sync_comm/results/graph_marl/.
cd "$(dirname "$(readlink -f "$0")")"; R=../results/graph_marl
python3 report.py A $R "team reward, trained at 9/9=A_full_team_s1" "poly, trained at 9/9=A_full_poly_s1" "div (λ=0.5), trained at 9/9=A_full_div_s1" "team reward, trained at 1/9=A_sparse_team_s1" > $R/tables_A.md
python3 report.py B $R "team reward, all exits open=B_full_team_s1" "div (λ=0.5, strategy = family), all exits open=B_full_div_s1" "poly (D = distinct dead ends), all exits open=B_full_poly_term_s1" "poly (D = distinct root branches), all exits open=B_full_poly_branch_s1" > $R/tables_B.md
python3 plot_runs.py $R/A_full_team_s1 $R/A_full_poly_s1 $R/A_full_div_s1 $R/A_sparse_team_s1 --labels "team reward, trained at 9/9 exits|poly, trained at 9/9|div (λ=0.5), trained at 9/9|team reward, trained at 1/9" \
  --title "Experiment A (maze exploration), seed 1: held-out evals during training (64 mazes per split)" --out $R/fig_A.png
python3 plot_runs.py $R/B_full_team_s1 $R/B_full_poly_term_s1 $R/B_full_div_s1 $R/B_full_poly_branch_s1 --exp B --labels "team reward|poly, D = distinct dead ends|div (λ=0.5, strategy = family)|poly, D = distinct root branches" \
  --title "Experiment B (math-gated maze), seed 1: held-out evals during training (48 mazes per split)" --out $R/fig_B.png
for r in A_full_team_s1 A_full_poly_s1 A_full_div_s1 A_sparse_team_s1 B_full_team_s1 B_full_div_s1 B_full_poly_term_s1 B_full_poly_branch_s1; do python3 analyze.py $R/$r > $R/$r/eval_curves.md 2>/dev/null; done
cat $R/tables_A.md $R/tables_B.md
