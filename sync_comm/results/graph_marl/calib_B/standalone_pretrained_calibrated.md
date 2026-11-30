| level | family | operand ranges | accuracy |
|---|---|---|---|
| train | add | {'lo': 10000, 'hi': 99999} | 0.757 |
| train | mul | {'lo': 21, 'hi': 149} | 0.523 |
| train | mod | {'lo': 11, 'hi': 99, 'mlo': 7, 'mhi': 13} | 0.107 |
| ood | add | {'lo': 100000, 'hi': 999999} | 0.620 |
| ood | mul | {'lo': 150, 'hi': 399} | 0.267 |
| ood | mod | {'lo': 100, 'hi': 299, 'mlo': 14, 'mhi': 23} | 0.007 |
