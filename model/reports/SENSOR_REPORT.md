# Sensor health check

A statistical check, not a trained classifier: there are no labelled sensor faults in the data.

Largest believable change in one hour (1.5 x the 99th percentile of rows 1-576):
soil 84.8, temperature 7.0 C, humidity 6.7 points.

| Measured on | Readings distrusted |
|---|---|
| Rows 1-576 (used to set the limits) | 0.0% |
| Rows 577-720 (held out, false alarms) | 0.0% |
| Rows 721-16,128 | 94.0% |

Faults injected into the held-out rows:

| Fault | Caught |
|---|---|
| unplugged | 100.0% |
| shorted | 100.0% |
| spike of 200 | 100.0% |
| spike of 60 | 23.9% |
| stuck | 100.0% |

Limits: a fault smaller than the hourly limit, or a slow drift, is not caught. The rows after 720
do not behave like a physical soil probe, but the file does not say why.
