# The 40 pilot items

`pilot_40.csv` is a copy of the "Pilot 40" tab in the labeling spreadsheet: 10 stop, 10 start, 10 hold and 10 new dose, from 40 different reports.

Shared copies of this folder leave out `pilot_40.csv` until permission to share the passages is confirmed.

The reports come from MTSamples, a set of sample medical transcriptions. They were taken from https://github.com/salgadev/medical-nlp (`data/mtsamples.csv`). Only 15 of the 40 are discharge reports and the rest are other clinical notes, so the write-up calls them "clinical notes", not "discharge instructions".

I labeled them, and a clinician hasn't checked the labels yet. `python pilot.py check` lists anything still open.

**License:** the person who uploaded the data to Kaggle tagged it CC0 (free to use). That hasn't been confirmed with mtsamples.com. The MIT license in this repo covers the code, not this data.

The CSV is exported from the spreadsheet with `python pilot.py export <spreadsheet>`.
