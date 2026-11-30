| level | family | operand ranges | accuracy |
|---|---|---|---|
| train | add | {'lo': 100, 'hi': 999} | 0.965 |
| train | mul | {'lo': 11, 'hi': 99} | 0.610 |
| train | mod | {'lo': 11, 'hi': 99, 'mlo': 7, 'mhi': 13} | 0.090 |
| ood | add | {'lo': 1000, 'hi': 9999} | 0.905 |
| ood | mul | {'lo': 101, 'hi': 299} | 0.365 |
| ood | mod | {'lo': 100, 'hi': 299, 'mlo': 14, 'mhi': 23} | 0.020 |
