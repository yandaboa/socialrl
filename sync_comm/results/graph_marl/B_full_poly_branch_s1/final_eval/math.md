| level | family | operand ranges | accuracy |
|---|---|---|---|
| train | add | {'lo': 10000, 'hi': 99999} | 0.890 |
| train | mul | {'lo': 21, 'hi': 149} | 0.670 |
| train | mod | {'lo': 11, 'hi': 99, 'mlo': 7, 'mhi': 13} | 0.267 |
| ood | add | {'lo': 100000, 'hi': 999999} | 0.760 |
| ood | mul | {'lo': 150, 'hi': 399} | 0.350 |
| ood | mod | {'lo': 100, 'hi': 299, 'mlo': 14, 'mhi': 23} | 0.037 |
